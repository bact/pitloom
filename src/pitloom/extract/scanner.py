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
A confirmed model file in a format recognised but not read, beside another
serialisation of its model (one directory whose ``config.json`` is a Hugging
Face model config), gives no entry of its own either: it is a file of that
model's entry (:mod:`pitloom.extract._model_grouping`). A directory that is
a model (:mod:`pitloom.extract._model_directory`) gives one entry; a file
under it gives none of its own unless it is of a format Pitloom reads, which
is read as before (:mod:`pitloom.extract._model_scan_plan`).

See also: :mod:`pitloom.extract.scan_candidates` (what a producer hands
it), :mod:`pitloom.extract.scanner_project`,
:mod:`pitloom.extract.scanner_wheel` and :mod:`pitloom.extract._scanner_messages`.
"""

from __future__ import annotations

import functools
import logging
import operator
import os
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path, PurePosixPath
from typing import TypeVar

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    model_cap,
)
from pitloom.core.evidence import MODEL_UNREADABLE, OVER_CAP
from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.core.model_usage import merge_usages
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.provenance import provenance_source
from pitloom.extract._hf_sidecar import (
    SELF_DESCRIBING_FORMATS,
    SidecarCache,
    fill_from_sidecars,
)
from pitloom.extract._model_directory import (
    DirectoryCandidate,
    read_directory_candidate,
)
from pitloom.extract._model_grouping import ScanPlan, attach_planned, key_of
from pitloom.extract._model_grouping_say import (
    say_containers_left,
    say_unlisted_containers,
)
from pitloom.extract._model_scan_plan import plan_scan
from pitloom.extract._model_variants import record_variants
from pitloom.extract._reader_log import capture_reader_logs
from pitloom.extract._reader_relay import named_stably, relay, restore_source_name
from pitloom.extract._scanner_messages import (
    say_not_a_model,
    say_unread,
    scrub,
)
from pitloom.extract._sidecar_only_entry import (
    complete_failed_entry,
    complete_unread_entry,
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
from pitloom.extract.ai_model.format_roles import (
    is_unread,
    keeps_format_only_entry,
)
from pitloom.extract.ai_model.limits import (
    ModelOverCap,
    ScanBudgetExceeded,
    cap_and_warn,
)
from pitloom.extract.ai_model.reader_requirements import require_library
from pitloom.extract.ai_model.sidecar_only import format_only_entry
from pitloom.extract.scan_candidates import (
    ModelCandidate,
    UsageSource,
    is_scan_candidate_name,
)
from pitloom.logging_config import loggable
from pitloom.messages import (
    RELAY_FRAME,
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
    USAGE_HINTS,
    USAGE_TARGET_PROJECT,
    USAGE_UNUSABLE,
)

log = logging.getLogger(__name__)
_T = TypeVar("_T")


# The outcome of a model kept as a format-only entry over a bound.
_METADATA_NOT_READ = "metadata not read"

# A usage source larger than this is skipped, not read whole.
_USAGE_SCAN_MAX_BYTES = 1024 * 1024

# Model order: distribution path, then the stable physical path as the
# tie-break. Plain str compare, never Path (Windows compares Path
# case-insensitively). Positional consumers (enrichment results, registry
# claims in pitloom.assemble.spdx3.ai) rely on this order.
_PATH_ORDER = operator.attrgetter("distribution_path", "physical_path")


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
    restore_source_name(meta, path, PurePosixPath(candidate.distribution_path).name)
    return meta


def sniff_model_format(candidate: ModelCandidate) -> AiModelFormat:
    """The candidate's format from its header.

    Raises:
        NotAModel: The header does not confirm a model format.
        OSError: The header cannot be read.
    """
    header = candidate.sniff()
    name = candidate.distribution_path
    fmt = detect_ai_model_format_from_header(header, name, sibling=candidate.sibling)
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

    A file in a format recognised but not read
    (:data:`~pitloom.extract.ai_model.format_roles.UNREAD_FORMATS`) is
    listed without a reader, gate or library
    (:func:`~pitloom.extract._sidecar_only_entry.complete_unread_entry`):
    its sidecars, and its weights' facts ``not_measured``, one
    ``reader-missing`` line.

    Raises:
        NotAModel: The header does not confirm a model format.
        OSError: The header cannot be read, so the format is not known.
    """
    return _read_confirmed(candidate, sniff_model_format(candidate), sidecars)


def _read_confirmed(
    candidate: ModelCandidate, fmt: AiModelFormat, sidecars: SidecarCache | None
) -> AiModelMetadata:
    """:func:`read_model_candidate` of *candidate*, whose header confirmed
    *fmt*."""
    if is_unread(fmt):  # nothing is read: no gate, no library
        meta = format_only_entry(fmt, PurePosixPath(candidate.distribution_path).name)
        _set_paths(meta.format_info, candidate)
        return complete_unread_entry(meta, fmt, candidate, sidecars)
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
        reason = OVER_CAP
    except ScanBudgetExceeded:
        log.debug("Scan budget spent; %s kept without metadata", where)
        reason = OVER_CAP
    except InternalError:
        raise  # a programming error (a reader's record not relayable)
    # pylint: disable-next=broad-exception-caught
    except Exception as e:
        say_unread(log, fmt, candidate, e, path)
        reason = MODEL_UNREADABLE
    return _failed_entry(fmt, candidate, sidecars, reason)


def _failed_entry(
    fmt: AiModelFormat,
    candidate: ModelCandidate,
    sidecars: SidecarCache | None,
    reason: str,
) -> AiModelMetadata:
    """The entry of *candidate*, a confirmed model of *fmt* whose read failed
    (the line saying why already said): for a format that keeps the
    format-only entry
    (:func:`~pitloom.extract.ai_model.format_roles.keeps_format_only_entry`,
    TensorFlow Lite, Core ML), that entry, completed as an unread format's is, its
    weights' facts ``not_measured`` for *reason* (the code of the line said,
    ``model-unreadable`` or ``over-cap``); else a bare stub."""
    if not keeps_format_only_entry(fmt):
        return _stub(fmt, candidate)
    name = PurePosixPath(candidate.distribution_path).name
    meta = format_only_entry(fmt, name, reason=reason)
    _set_paths(meta.format_info, candidate)
    return complete_failed_entry(meta, fmt, candidate, sidecars)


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
    candidate: ModelCandidate, plan: ScanPlan, sidecars: SidecarCache
) -> AiModelMetadata | None:
    """:func:`read_model_candidate` for a scan (:func:`scan_step`), through
    the scan's *sidecars*, with the format *plan* already sniffed (else
    sniffed here, said in the scan's words)."""
    fmt = plan.format_of(candidate)
    if fmt is None:
        step = functools.partial(read_model_candidate, sidecars=sidecars)
    else:
        step = functools.partial(_read_confirmed, fmt=fmt, sidecars=sidecars)
    return scan_step(candidate, step)


def _read_item(
    item: ModelCandidate | DirectoryCandidate, plan: ScanPlan, sidecars: SidecarCache
) -> AiModelMetadata | None:
    """The entry of the scan's *item*, a model file (else ``None``: no
    model) or a model directory."""
    if isinstance(item, DirectoryCandidate):
        return read_directory_candidate(item, sidecars)
    return _discover_one(item, plan, sidecars)


def discover_ai_models(
    candidates: Iterable[ModelCandidate],
    directories: Iterable[DirectoryCandidate] = (),
) -> list[AiModelMetadata]:
    """Detect and read AI models among *candidates* and the model
    *directories* (:mod:`pitloom.extract._model_directory`).

    Returns models sorted by (distribution_path, physical_path), whatever the
    order of *candidates*; reads and warnings follow the same order. A
    candidate whose suffix could not be a model is not even read, nor one of
    a format Pitloom does not read under a model directory (a file of that
    model); one of a format Pitloom reads is read wherever it lies. One
    model in several serialisations in one folder is one entry
    (:mod:`pitloom.extract._model_grouping`): a file or directory listed
    under another's model gives none, unless that model gives no entry
    either (then it is read as its own, after the others). Read files of
    one model stay one entry each, recorded as variants of its primary
    (:mod:`pitloom.extract._model_variants`). A container
    marker in a directory that is no model directory is said in one
    ``INFO:`` when nothing lists its files. See the module docstring for
    what becomes an entry.
    """
    plan = plan_scan(
        [c for c in candidates if is_scan_candidate_name(c.distribution_path)],
        directories=list(directories),
        single_model=False,
    )
    say_unlisted_containers(plan.demoted)
    sidecars = SidecarCache()  # this scan's: each folder's files read once
    items: list[ModelCandidate | DirectoryCandidate] = [*plan.files, *plan.models]
    read: list[tuple[tuple[str, str], AiModelMetadata]] = []
    waiting: list[ModelCandidate | DirectoryCandidate] = []
    for item in sorted(items, key=_PATH_ORDER):
        if plan.is_attached(item):
            waiting.append(item)  # listed by its primary, if that has an entry
            continue
        meta = _read_item(item, plan, sidecars)
        if meta is None:
            continue
        if isinstance(item, ModelCandidate):
            attach_planned(meta, item, plan)
        read.append((key_of(item), meta))
    listed = {key for key, _ in read}
    for item in waiting:
        if plan.primary_of(item) in listed:
            continue
        meta = _read_item(item, plan, sidecars)  # its primary gave no entry
        if meta is not None:
            read.append((key_of(item), meta))
    say_containers_left(plan, listed)
    record_variants(read, plan.variants, plan.formats)
    return [meta for _, meta in sorted(read, key=operator.itemgetter(0))]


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


# pylint: disable-next=too-many-arguments
def scan_ai_models(
    candidates: Iterable[ModelCandidate],
    sources: Iterable[UsageSource],
    *,
    scan_usage: bool,
    usage_hint: Callable[[], bool],
    usage_target: str = USAGE_TARGET_PROJECT,
    directories: Iterable[DirectoryCandidate] = (),
) -> list[AiModelMetadata]:
    """Discover AI models, then attach their usages if *scan_usage*.

    Discovery always runs. The usage pass reads every Python source, so it
    runs only on request. Otherwise, with models found, *usage_hint* is
    called -- only then, so it may claim a once-per-run slot -- and when it
    returns true one ``INFO:`` line names how the surface that runs turns
    the scan on for *usage_target* (a key of
    :data:`~pitloom.messages.models.USAGE_HINTS`).
    The model *directories* are listed as :func:`discover_ai_models` says.
    Order: see :func:`discover_ai_models`.
    """
    models = discover_ai_models(candidates, directories)
    if scan_usage:
        attach_usage_references(models, sources)
    elif models and usage_hint():
        say_summary(log, USAGE_HINTS[usage_target], number=len(models))
    return models
