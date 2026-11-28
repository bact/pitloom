# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Heuristic scanner for AI model files and their usage in Python codebase.

This module is the surface-agnostic policy: which files are model candidates,
how their format is decided, and how ``.py`` files are matched against the
discovered models. Producers (e.g. the project-directory one) turn their own
files into :class:`ModelCandidate` and :class:`UsageSource` objects; this
module imports no producer.

Invariant: one confirmed model file (its header agrees with a model format)
gives exactly one entry, whatever its read outcome. A read that fails (a
parse error, a bound, a missing library, a gate) keeps a format-only
entry and one catalogued line saying why (``model-unreadable``,
``library-missing``, ``over-cap``; a gate's ``reader-unsafe``, of a wheel,
a Git URL's clone or a wheel downloaded from a PyPI URL, is one ``INFO:`` per
scan); it is never dropped, so the entry set does not depend on the order of
the files, the budget or the installed libraries. A file that is not a
confirmed model gives no entry (:class:`~pitloom.extract.ai_model.NotAModel`).

See also: :mod:`pitloom.extract.scanner_project`,
:mod:`pitloom.extract.scanner_wheel` and :mod:`pitloom.extract._scanner_messages`.
"""

from __future__ import annotations

import functools
import logging
import operator
import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath
from typing import IO, TypeVar

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    model_cap,
    model_file_suffixes,
)
from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.core.lfs_pointer import LfsPointer
from pitloom.core.model_usage import merge_usages
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.provenance import provenance_source
from pitloom.extract._hf_sidecar import (
    SELF_DESCRIBING_FORMATS,
    SidecarCache,
    fill_from_sidecars,
)
from pitloom.extract._reader_log import capture_reader_logs
from pitloom.extract._reader_relay import named_stably, relay
from pitloom.extract._scanner_messages import (
    say_not_a_model,
    say_unread,
    scrub,
)
from pitloom.extract._usage_attach import attach_from_source, usage_models
from pitloom.extract.ai_model import (
    NotAModel,
    contradicted_format,
    detect_ai_model_format_from_header,
    detect_ai_model_format_from_name,
    not_a_model_reason,
    read_ai_model,
    refusal_reason,
)
from pitloom.extract.ai_model.limits import (
    ModelOverCap,
    ScanBudgetExceeded,
    cap_and_warn,
)
from pitloom.extract.ai_model.reader_requirements import require_library
from pitloom.logging_config import loggable
from pitloom.messages import (
    RELAY_FRAME,
    Message,
    emit,
    say_summary,
)
from pitloom.messages.files import (
    Cap,
    over_cap_of,
    warn_file_unreadable,
    warn_over_cap,
)
from pitloom.messages.models import (
    READER_UNSAFE,
    READER_UNSAFE_TWINS,
    USAGE_HINTS,
    USAGE_TARGET_PROJECT,
    USAGE_UNUSABLE,
)

log = logging.getLogger(__name__)
_T = TypeVar("_T")


# Extensions that might genuinely be AI models.
_ALLOWED_EXTS: frozenset[str] = model_file_suffixes() | {".zip"}

# The outcome of a model kept as a format-only entry over a bound.
_METADATA_NOT_READ = "metadata not read"

# A usage source larger than this is skipped, not read whole.
_USAGE_SCAN_MAX_BYTES = 1024 * 1024

# Model order: distribution path, then the stable physical path as the
# tie-break. Plain str compare, never Path (Windows compares Path
# case-insensitively). Positional consumers (enrichment results, registry
# claims in pitloom.assemble.spdx3.ai) rely on this order.
_PATH_ORDER = operator.attrgetter("distribution_path", "physical_path")


def is_model_candidate_name(distribution_path: str) -> bool:
    """Whether *distribution_path*'s suffix could be an AI model file."""
    return PurePosixPath(distribution_path).suffix.lower() in _ALLOWED_EXTS


@dataclass(frozen=True)
class ReaderGate:
    """Formats a producer does not read, because their reader can crash,
    hang or exhaust memory on a hostile file, and Ctrl-C cannot interrupt
    it. Such a model keeps a format-only entry.

    Attributes:
        formats: The gated formats.
        announce: Called by :meth:`report` once per gated format met, with
            that format; returns whether to name it in the ``INFO:`` line. The
            producer makes it claim a once-per-run slot for the format.
        met: The gated formats met so far.
        message: The ``reader-unsafe`` entry :meth:`report` says: a
            wheel's (the default) or a download's (``reader-unsafe/remote``).
        file: The downloaded wheel its line names, which picks the PyPI
            URL's line of ``reader-unsafe/remote``; ``None`` for the others.
    """

    formats: frozenset[AiModelFormat]
    announce: Callable[[AiModelFormat], bool]
    met: set[AiModelFormat] = field(default_factory=set)
    message: Message = READER_UNSAFE
    file: str | None = None

    def report(self) -> None:
        """Log one :attr:`message` line naming the gated formats met
        (sorted) that *announce* allows; nothing when it allows none."""
        named = [str(fmt) for fmt in sorted(self.met, key=str) if self.announce(fmt)]
        if not named:
            return
        line = READER_UNSAFE_TWINS[(self.message.code, self.file is not None)]
        if self.file is None:
            emit(log, self.message, logging.INFO, line=line, formats=named)
        else:
            emit(
                log,
                self.message,
                logging.INFO,
                line=line,
                file=self.file,
                formats=named,
            )


@dataclass(frozen=True)
class ModelCandidate:
    """A file that may be an AI model, as seen by one producer.

    Attributes:
        distribution_path: POSIX in-distribution path. Decides the suffix
            filter, the suffix check on the header and ``file_name``.
        physical_path: Stable display/lookup path: project-relative
            (``distribution_path`` for an absolute one), or the raw archive
            member name in a wheel. Never a temporary path; the shared code
            trusts this. Printed as ``FILE=`` in warnings.
        sniff: Returns at most ``SNIFF_BYTES`` leading bytes, ``b""`` when
            the file is absent. Raises :class:`OSError` when it exists but
            cannot be read; a scan warns and skips the candidate,
            :func:`read_model_candidate` lets it propagate.
        materialize: Returns a context manager yielding a real path for
            :func:`pitloom.extract.ai_model.read_ai_model`. May raise.
        read_path: The file ``sniff`` reads, when it is one; the scanner
            removes it, in every spelling, from the messages it logs.
        gate: Formats left unread (see :class:`ReaderGate`); the
            header sniff alone decides, and nothing is materialised.
        pointer: Returns the Git LFS pointer the whole file is (reading at
            most the pointer's size), else ``None``; ``None`` here: unknown,
            so a pointer-like header is a defect. Never raises.
    """

    distribution_path: str
    physical_path: str
    sniff: Callable[[], bytes]
    materialize: Callable[[], AbstractContextManager[Path]]
    read_path: Path | None = None
    gate: ReaderGate | None = None
    pointer: Callable[[], LfsPointer | None] | None = None


@dataclass(frozen=True)
class UsageSource:
    """A file that may reference model files by name.

    Attributes:
        distribution_path: Path recorded in ``usage_files``; the ``.py``
            filter applies to it.
        physical_path: Stable path (never a temporary one), printed as
            ``FILE=`` in warnings.
        open: Returns a context manager yielding a binary stream. May raise.
    """

    distribution_path: str
    physical_path: str
    open: Callable[[], AbstractContextManager[IO[bytes]]]


def _restore_source_name(meta: AiModelMetadata, path: Path, dist_name: str) -> None:
    """Rewrite the ``Source: <file name>`` prefix a reader derived from
    *path* to *dist_name*, when a copy under another name was read: in every
    provenance map the reader filled (the model's, each dataset's, each base
    model's, the converted-from model's and the tokenizer's), so both
    routes give one record.

    Exact prefix only: a model's own metadata may contain the same text.
    """
    if path.name == dist_name:
        return
    copied = provenance_source(path.name)
    real = provenance_source(dist_name)

    def renamed(provenance: Mapping[str, str]) -> dict[str, str]:
        return {
            key: (
                real + value[len(copied) :]
                if value == copied or value.startswith(copied + " |")
                else value
            )
            for key, value in provenance.items()
        }

    maps = [meta.provenance]
    maps.extend(ref.metadata.provenance for ref in meta.datasets)
    maps.extend(ref.provenance for ref in meta.base_models or [])
    if meta.converted_from is not None:
        maps.append(meta.converted_from.provenance)
    for provenance in maps:
        provenance.update(renamed(provenance))
    if meta.tokenizer is not None:  # frozen: its map is replaced, not changed
        meta.tokenizer = replace(
            meta.tokenizer, provenance=renamed(meta.tokenizer.provenance)
        )


def _set_paths(info: AiModelFormatInfo, candidate: ModelCandidate) -> None:
    """Record the candidate's stable names on *info*."""
    info.file_name = PurePosixPath(candidate.distribution_path).name
    info.file_path_relative = candidate.distribution_path
    info.physical_path = candidate.physical_path


def _stub(fmt: AiModelFormat, candidate: ModelCandidate) -> AiModelMetadata:
    """A format-only entry: the model's file and format, no metadata read."""
    stub = AiModelMetadata(format_info=AiModelFormatInfo(model_format=fmt))
    _set_paths(stub.format_info, candidate)
    return stub


def _relog_reader_records(
    records: Iterable[logging.LogRecord],
    fmt: AiModelFormat,
    candidate: ModelCandidate,
    path: Path,
) -> None:
    """Log what a reader logged, as the scanner's own messages: the stable
    ``FORMAT=``/``FILE=`` prefix on a warning (the catalogue's
    :data:`~pitloom.messages.RELAY_FRAME`), the text escaped, the path and
    name of the file the reader was handed replaced by the model's (a
    ``FILE=``/``SOURCE=`` value by its physical path,
    :func:`~pitloom.extract._reader_relay.named_stably`). An over-cap
    warning is said again through the shared helper, naming the model. A
    record's catalogued code is kept, unframed when the frame does not
    allow it (:func:`~pitloom.extract._reader_relay.relay`)."""
    dist_name = PurePosixPath(candidate.distribution_path).name
    copied = provenance_source(path.name)
    prefix = RELAY_FRAME.render({"format": fmt, "file": candidate.physical_path})
    for record in records:
        over = over_cap_of(record)
        if over is not None:  # a reader warns over a cap once per read
            cap, outcome = over
            warn_over_cap(log, model_cap(cap, fmt), candidate.physical_path, outcome)
            continue
        text = named_stably(record.getMessage(), path.name, candidate.physical_path)
        if path.name != dist_name:
            text = text.replace(copied, provenance_source(dist_name))
        relay(log, record, scrub(text, path, candidate.physical_path), prefix)


def _read_materialized(
    candidate: ModelCandidate, fmt: AiModelFormat, path: Path
) -> AiModelMetadata:
    """Read the file at *path*, relaying the reader's log records."""
    with capture_reader_logs() as records:
        try:
            meta = read_ai_model(path, model_format=fmt)
        finally:
            _relog_reader_records(records, fmt, candidate, path)
    _restore_source_name(meta, path, PurePosixPath(candidate.distribution_path).name)
    return meta


def sniff_model_format(candidate: ModelCandidate) -> AiModelFormat:
    """The candidate's format from its header.

    Raises:
        NotAModel: The header does not confirm a model format.
        OSError: The header cannot be read.
    """
    header = candidate.sniff()
    name = candidate.distribution_path
    fmt = detect_ai_model_format_from_header(header, name)
    if fmt != AiModelFormat.UNKNOWN:
        return fmt
    path = candidate.read_path
    message = refusal_reason(
        header, name, is_file=path is not None and os.path.isfile(path)
    )
    raise NotAModel(
        contradicted_format(header, name), not_a_model_reason(header, name), message
    )


def read_model_candidate(
    candidate: ModelCandidate, sidecars: SidecarCache | None = None
) -> AiModelMetadata:
    """Detect and read one candidate, the one rule for every surface.

    Returns the model, or, when it is a confirmed model whose read fails or is
    over a limit, a format-only entry (one ``WARNING:`` for the failure kinds
    that have one). A model read from a file on disk (not an archive
    member) has what its file leaves absent filled from the Hugging Face
    config files beside it
    (:func:`~pitloom.extract._hf_sidecar.fill_from_sidecars`, through the
    scan's *sidecars*), before its entries are capped; not a format that
    describes itself
    (:data:`~pitloom.extract._hf_sidecar.SELF_DESCRIBING_FORMATS`: GGUF),
    whose folder's files describe the checkpoint it was converted from.

    Raises:
        NotAModel: The header does not confirm a model format.
        OSError: The header cannot be read, so the format is not known.
    """
    fmt = sniff_model_format(candidate)
    where = loggable(candidate.physical_path)
    if candidate.gate is not None and fmt in candidate.gate.formats:
        candidate.gate.met.add(fmt)
        return _stub(fmt, candidate)

    path: Path | None = None
    try:
        # Before the model is copied out of its archive.
        require_library(fmt)
        with candidate.materialize() as path:
            meta = _read_materialized(candidate, fmt, path)
        _set_paths(meta.format_info, candidate)
        # A file on disk (not a member) that does not describe itself.
        if candidate.read_path is not None and fmt not in SELF_DESCRIBING_FORMATS:
            fill_from_sidecars(
                meta, candidate.read_path, candidate.physical_path, sidecars
            )
        cap_and_warn(meta, fmt, where)
        log.debug(
            "Discovered AI model: %s (format: %s)",
            loggable(candidate.distribution_path),
            fmt,
        )
        return meta
    except ModelOverCap as e:
        path_in = candidate.physical_path
        if e.member is not None:
            path_in += f":{e.member}"
        warn_over_cap(log, model_cap(e.cap, fmt), path_in, _METADATA_NOT_READ)
    except ScanBudgetExceeded:
        log.debug("Scan budget spent; %s kept without metadata", where)
    except InternalError:
        raise  # a programming error (a reader's record not relayable)
    # pylint: disable-next=broad-exception-caught
    except Exception as e:
        say_unread(log, fmt, candidate, e, path)
    return _stub(fmt, candidate)


def scan_step(
    candidate: ModelCandidate,
    step: Callable[[ModelCandidate], _T],
    pointers: list[str] | None = None,
    unreadable: list[tuple[str, OSError]] | None = None,
) -> _T | None:
    """*step* (:func:`read_model_candidate`, :func:`sniff_model_format`) on
    a scan's candidate, else ``None``, said in the scan's words: an
    unreadable header, its path and error added to *unreadable*; a header
    contradicting a model suffix; a whole Git LFS pointer only with
    ``--debug``, its path added to *pointers*."""
    try:
        return step(candidate)
    except OSError as e:
        if not is_missing_errno(e):  # gone since it was found: absent
            if unreadable is not None:
                unreadable.append((candidate.physical_path, e))
            warn_file_unreadable(
                log,
                e,
                file=candidate.physical_path,
                model_format=detect_ai_model_format_from_name(
                    candidate.distribution_path
                ),
            )
    except NotAModel as e:
        whole = e.reason is not None and say_not_a_model(log, e, candidate)
        if whole and pointers is not None:
            pointers.append(candidate.physical_path)
    return None


def _discover_one(
    candidate: ModelCandidate, sidecars: SidecarCache
) -> AiModelMetadata | None:
    """:func:`read_model_candidate` for a scan (:func:`scan_step`), through
    the scan's *sidecars*; a candidate whose suffix could not be a model is
    not even read."""
    if not is_model_candidate_name(candidate.distribution_path):
        return None
    return scan_step(
        candidate, functools.partial(read_model_candidate, sidecars=sidecars)
    )


def discover_ai_models(candidates: Iterable[ModelCandidate]) -> list[AiModelMetadata]:
    """Detect and read AI models among *candidates*.

    Returns models sorted by (distribution_path, physical_path), whatever the
    order of *candidates*; reads and warnings follow the same order. See the
    module docstring for what becomes an entry.
    """
    models: list[AiModelMetadata] = []
    sidecars = SidecarCache()  # this scan's: each folder's files read once
    for candidate in sorted(candidates, key=_PATH_ORDER):
        meta = _discover_one(candidate, sidecars)
        if meta is not None:
            models.append(meta)
    return models


def attach_usage_references(
    models: Sequence[AiModelMetadata], sources: Iterable[UsageSource]
) -> None:
    """Record how each ``.py`` source uses each model: read, write, both or
    unknown, from the script's syntax tree (see :mod:`pitloom.extract._usage_ast`).

    Reads every source even when *models* is empty, so unreadable sources
    are still reported; callers skip it altogether when usage scanning is
    off (see :func:`scan_ai_models`). Each model's ``usage_files`` ends
    with one entry per script, sorted by distribution path. A ``.PY`` source
    is not read: with a model found it is warned of once.
    """
    candidates = usage_models(models)
    for source in sorted(sources, key=_PATH_ORDER):
        if not source.distribution_path.endswith(".py"):
            if models and source.distribution_path.lower().endswith(".py"):
                emit(log, USAGE_UNUSABLE, logging.WARNING, file=source.physical_path)
            continue
        try:
            with source.open() as fh:
                raw = fh.read(_USAGE_SCAN_MAX_BYTES + 1)
            if len(raw) > _USAGE_SCAN_MAX_BYTES:
                warn_over_cap(
                    log,
                    Cap(_USAGE_SCAN_MAX_BYTES, "byte", "usage-scan"),
                    source.physical_path,
                )
                continue
            text = raw.decode("utf-8")
        # pylint: disable-next=broad-exception-caught
        except Exception as e:
            reraise_internal(e)
            if not (isinstance(e, OSError) and is_missing_errno(e)):
                warn_file_unreadable(
                    log, e, file=source.physical_path, use="for usage scanning"
                )
            continue
        attach_from_source(source, text, candidates)
    for meta in models:
        meta.usage_files = merge_usages(meta.usage_files)


def scan_ai_models(
    candidates: Iterable[ModelCandidate],
    sources: Iterable[UsageSource],
    *,
    scan_usage: bool,
    usage_hint: Callable[[], bool],
    usage_target: str = USAGE_TARGET_PROJECT,
) -> list[AiModelMetadata]:
    """Discover AI models, then attach their usages if *scan_usage*.

    Discovery always runs. The usage pass reads every Python source, so it
    runs only on request. Otherwise, with models found, *usage_hint* is
    called -- only then, so it may claim a once-per-run slot -- and when it
    returns true one ``INFO:`` line names how the surface that runs turns
    the scan on for *usage_target* (a key of
    :data:`~pitloom.messages.models.USAGE_HINTS`).
    Order: see :func:`discover_ai_models`.
    """
    models = discover_ai_models(candidates)
    if scan_usage:
        attach_usage_references(models, sources)
    elif models and usage_hint():
        say_summary(log, USAGE_HINTS[usage_target], number=len(models))
    return models
