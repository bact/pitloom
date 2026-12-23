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
A confirmed model file in a format Pitloom has no reader for, beside another
serialisation of its model (one directory whose ``config.json`` is a Hugging
Face model config), gives no entry of its own either: it is a file of that
model's entry (:mod:`pitloom.extract._model_grouping`). A directory that is
a model (:mod:`pitloom.extract._model_directory`) gives one entry; a file
under it gives none of its own unless it is of a format Pitloom reads
(:mod:`pitloom.extract._model_scan_plan`).

A model on disk is filled, where its own file left a field absent, from
the Hugging Face config and tokenizer files of its directory, each read
once per scan and listed as a file of the model
(:mod:`pitloom.extract._model_sidecar_facts`); an archive member has none
read, nor a model whose own read failed or was refused over a limit
(:func:`~pitloom.extract._model_sidecar_facts.unread_file_is_sound`).

The file's source outcome says the same in the SBOM: ``refused`` for a
gated format (``reader-not-run``) and a model over a limit on the whole of
it (``over-`` and the name of its run-record setting, the variant of its
``over-cap`` line), ``partial`` for a limit on one field or part,
``failed`` for a read that raised
(:mod:`pitloom.extract._source_outcomes`) and for a recognised format with
no reader (``no-reader``; of a model directory, the directory is the
source). A spent scan budget records none.

See also: :mod:`pitloom.extract.scan_candidates` (what a producer hands
it), :mod:`pitloom.extract.scanner_project`,
:mod:`pitloom.extract.scanner_wheel` and :mod:`pitloom.extract._scanner_messages`.
"""

from __future__ import annotations

import functools
import logging
import operator
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path, PurePosixPath
from typing import TypeVar

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.base_model_caller import mark_read
from pitloom.core.claim import REASON_READER_NOT_RUN, SourceRef
from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.core.legacy_entry import place_entry
from pitloom.core.model_format_recognition import FormatRecognition
from pitloom.core.model_usage import merge_usages
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.source_metadata import model_cap
from pitloom.extract._format_only import format_only, own_source, set_paths
from pitloom.extract._model_directory import (
    DirectoryCandidate,
    read_directory_candidate,
)
from pitloom.extract._model_grouping import (
    ScanPlan,
    key_of,
    say_containers_left,
    say_unlisted_containers,
)
from pitloom.extract._model_grouping_attach import attach_planned
from pitloom.extract._model_scan_plan import plan_scan
from pitloom.extract._model_sidecar_facts import beside_file, fill_from_sidecars
from pitloom.extract._model_sidecars import SidecarCache
from pitloom.extract._model_sniff import sniff_recognition
from pitloom.extract._model_variants import record_variants
from pitloom.extract._reader_log import capture_reader_logs
from pitloom.extract._scanner_messages import (
    relog_reader_records,
    say_not_a_model,
    say_unread,
)
from pitloom.extract._source_outcomes import (
    failed,
    record_partial,
    record_uncounted,
    refused,
)
from pitloom.extract._unread_entry import fill_stub, unread_entry
from pitloom.extract._usage_attach import attach_from_source, usage_models
from pitloom.extract._usage_parse import decode_python
from pitloom.extract.ai_model import (
    NotAModel,
    detect_ai_model_format_from_name,
    read_ai_model,
)
from pitloom.extract.ai_model.format_roles import is_unread
from pitloom.extract.ai_model.limits import (
    ModelOverCap,
    ScanBudgetExceeded,
    cap_and_warn,
)
from pitloom.extract.ai_model.reader_requirements import require_library
from pitloom.extract.scan_candidates import (
    ModelCandidate,
    UsageSource,
    is_scan_candidate,
)
from pitloom.logging_config import loggable
from pitloom.messages import emit, say_summary
from pitloom.messages.files import (
    METADATA_NOT_READ,
    Cap,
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


# A usage source larger than this is skipped, not read whole.
_USAGE_SCAN_MAX_BYTES = 1024 * 1024

# Model order: distribution path, then the stable physical path as the
# tie-break. Plain str compare, never Path (Windows compares Path
# case-insensitively). Positional consumers (enrichment results, registry
# claims in pitloom.assemble.spdx3.ai) rely on this order.
_PATH_ORDER = operator.attrgetter("distribution_path", "physical_path")


def _restore_source_name(
    meta: AiModelMetadata, path: Path, candidate: ModelCandidate
) -> None:
    """Name *candidate*'s file in the entries a reader wrote under the name
    of *path*, the copy it read: in the model's provenance and in that of
    each dataset the reader found. A claim names the file by its path
    inside what holds it, with that as its ``Container``
    (:attr:`ModelCandidate.source_label`, :attr:`ModelCandidate.container`),
    as its source outcome does; an entry of today's form, and a claim of a
    file nothing holds, by the file's own name.

    The source only (:func:`~pitloom.core.legacy_entry.place_entry`): a
    model's own metadata may contain the same text.
    """
    dist_name = PurePosixPath(candidate.distribution_path).name
    inside: SourceRef | None = None
    if candidate.source_label is not None:
        inside = SourceRef(label=candidate.source_label, container=candidate.container)
    own = None if inside is not None else own_source(candidate)
    maps = [meta.provenance]
    maps.extend(ref.metadata.provenance for ref in meta.datasets)
    for provenance in maps:
        for key, value in provenance.items():
            provenance[key] = place_entry(value, path.name, dist_name, inside, own)


def _read_materialized(
    candidate: ModelCandidate, fmt: AiModelFormat, path: Path
) -> tuple[AiModelMetadata, list[Cap]]:
    """Read the file at *path*, relaying the reader's log records: the
    model, and the limits on one field or part its reader reached."""
    reached: list[Cap] = []
    with capture_reader_logs() as records:
        try:
            meta = read_ai_model(path, model_format=fmt)
        finally:
            reached += relog_reader_records(log, records, fmt, candidate, path)
    _restore_source_name(meta, path, candidate)
    set_paths(meta.format_info, candidate)
    record_uncounted(meta, candidate)
    return meta, reached


def _settled(
    meta: AiModelMetadata,
    candidate: ModelCandidate,
    fmt: AiModelFormat,
    reached: list[Cap],
) -> AiModelMetadata:
    """*meta*, read and filled, with the cut every surface shares, and the
    file's outcome ``partial`` when a limit on one field or part was
    reached (*reached*, the reader's)."""
    reached += cap_and_warn(meta, fmt, loggable(candidate.physical_path))
    record_partial(meta, candidate, reached)
    mark_read(meta)  # its claims now name the file by the candidate's label
    return meta


def read_model_candidate(
    candidate: ModelCandidate,
    *,
    listed: bool = True,
    sidecars: SidecarCache | None = None,
) -> AiModelMetadata:
    """Detect and read one candidate, the one rule for every surface.

    Returns the model, or, when it is a confirmed model whose read fails or is
    over a limit, a format-only entry (one ``WARNING:`` for the failure kinds
    that have one). A model read from a file on disk (not an archive
    member) has what its file leaves absent filled from the Hugging Face
    files beside it, each listed as a file of the model
    (:mod:`pitloom.extract._model_sidecar_facts`; through *sidecars*, the
    scan's memory of the files it read), before its entries are capped;
    not a format that describes itself (GGUF). That fill runs after the
    model's own read and outside its guard: what a file beside it raises
    unexpectedly is no failure of the model file, and goes to the caller.

    A file in a recognised format with no reader
    (:data:`~pitloom.extract.ai_model.format_roles.UNREAD_FORMATS`) is
    listed through no reader, gate or library
    (:func:`~pitloom.extract._unread_entry.unread_entry`): a format-only
    entry, its source outcome ``failed`` with the reason ``no-reader``, one
    ``no-reader`` line. With ``listed=False`` (a caller that writes no
    file of the model) an entry holds no member file and hashes none.

    Raises:
        NotAModel: The header does not confirm a model format.
        OSError: The header cannot be read, so the format is not known.
    """
    found = sniff_recognition(candidate)
    return _read_confirmed(candidate, found, listed=listed, sidecars=sidecars)


def _read_confirmed(
    candidate: ModelCandidate,
    found: FormatRecognition,
    *,
    listed: bool = True,
    sidecars: SidecarCache | None = None,
) -> AiModelMetadata:
    """:func:`read_model_candidate` of *candidate*, whose header confirmed
    a format (*found*): the entry, read or format-only, carries how."""
    meta = _entry(candidate, found.model_format, listed=listed, sidecars=sidecars)
    meta.format_info.mark_recognised(found)
    return meta


def _entry(
    candidate: ModelCandidate,
    fmt: AiModelFormat,
    *,
    listed: bool,
    sidecars: SidecarCache | None,
) -> AiModelMetadata:
    """The entry of *candidate*, whose header confirmed *fmt*: read, or
    format-only, then filled from the files beside it when *listed*. That
    fill is outside the guard of the model's read: a file beside it is not
    the model file."""
    if is_unread(fmt):  # nothing is read: no gate, no library
        return unread_entry(fmt, candidate, listed=listed, sidecars=sidecars)
    meta, reached = _read_or_stub(candidate, fmt)
    if reached is None:
        if listed:
            fill_stub(meta, candidate, fmt, sidecars)
        return meta
    if listed:
        fill_from_sidecars(meta, beside_file(candidate, fmt), sidecars)
    return _settled(meta, candidate, fmt, reached)


def _read_or_stub(
    candidate: ModelCandidate, fmt: AiModelFormat
) -> tuple[AiModelMetadata, list[Cap] | None]:
    """The model read from *candidate*'s file of *fmt* and the limits on
    one field or part its reader reached; or its format-only entry, with
    the source outcome that says why, and ``None``: nothing was read."""
    where = loggable(candidate.physical_path)
    if candidate.gate is not None and fmt in candidate.gate.formats:
        candidate.gate.met.add(fmt)
        return format_only(fmt, candidate, REASON_READER_NOT_RUN), None

    path: Path | None = None
    try:
        # Before the model is copied out of its archive.
        require_library(fmt)
        with candidate.materialize() as path:
            meta, reached = _read_materialized(candidate, fmt, path)
    except ModelOverCap as e:
        path_in = candidate.physical_path
        if e.member is not None:
            path_in += f":{e.member}"
        warn_over_cap(log, model_cap(e.cap, fmt), path_in, METADATA_NOT_READ)
        return refused(fmt, candidate, e.cap), None
    except ScanBudgetExceeded:
        log.debug("Scan budget spent; %s kept without metadata", where)
        return format_only(fmt, candidate), None
    except InternalError:
        raise  # a programming error (a reader's record not relayable)
    # pylint: disable-next=broad-exception-caught
    except Exception as e:
        say_unread(log, fmt, candidate, e, path)
        return failed(fmt, candidate, e), None
    log.debug(
        "Discovered AI model: %s (format: %s)",
        loggable(candidate.distribution_path),
        fmt,
    )
    return meta, reached


def scan_step(
    candidate: ModelCandidate,
    step: Callable[[ModelCandidate], _T],
    pointers: list[str] | None = None,
    unreadable: list[tuple[str, OSError]] | None = None,
) -> _T | None:
    """*step* (:func:`read_model_candidate`,
    :func:`~pitloom.extract._model_sniff.sniff_model_format`) on a scan's
    candidate, else ``None``, said in the scan's words: an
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
    """:func:`read_model_candidate` for a scan (:func:`scan_step`), with the
    format *plan* already sniffed (else sniffed here, said in the scan's
    words)."""
    found = plan.recognition_of(candidate)
    if found is None:
        read = functools.partial(read_model_candidate, sidecars=sidecars)
        return scan_step(candidate, read)
    return scan_step(
        candidate, functools.partial(_read_confirmed, found=found, sidecars=sidecars)
    )


def _read_item(
    item: ModelCandidate | DirectoryCandidate, plan: ScanPlan, sidecars: SidecarCache
) -> AiModelMetadata | None:
    """The entry of the scan's *item*, a model file (else ``None``: no
    model) or a model directory."""
    if isinstance(item, DirectoryCandidate):
        return read_directory_candidate(item, sidecars=sidecars)
    return _discover_one(item, plan, sidecars)


def discover_ai_models(
    candidates: Iterable[ModelCandidate],
    directories: Iterable[DirectoryCandidate] = (),
) -> list[AiModelMetadata]:
    """Detect and read AI models among *candidates* and the model
    *directories* (:mod:`pitloom.extract._model_directory`).

    Returns models sorted by (distribution_path, physical_path), whatever the
    order of *candidates*; reads and warnings follow the same order. A
    candidate whose name could not be a model's is not even read, nor any
    under a model directory, whatever its format (a file of that
    directory's model: the outermost model directory owns it). One model in
    several serialisations in one folder is one entry
    (:mod:`pitloom.extract._model_grouping`): a file or directory listed
    under another's model gives none, unless that model gives no entry
    either (then it is read as its own, after the others). A read model file
    that is a variant of its folder's primary stays its own entry, which
    records that primary (:mod:`pitloom.extract._model_variants`). A container
    marker in a directory that is no model directory is said in one
    ``INFO:`` when nothing lists its files. See the module docstring for
    what becomes an entry.
    """
    plan = plan_scan(
        [c for c in candidates if is_scan_candidate(c)],
        directories=list(directories),
    )
    say_unlisted_containers(plan.demoted)
    sidecars = SidecarCache()  # this scan's: each file beside a model read once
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
    record_variants(read, plan.variants)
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
            text = decode_python(raw)
        # pylint: disable-next=broad-exception-caught
        except Exception as e:
            reraise_internal(e)
            if not (isinstance(e, OSError) and is_missing_errno(e)):
                warn_file_unreadable(
                    log,
                    e,
                    file=source.physical_path,
                    use="for usage scanning",
                    by_cookie=True,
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
