# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One model whose format is confirmed, read by its format's reader, the one
guard of every surface (:func:`read_or_stub`): what the reader logs is said
again under the model's own name, its claims name the model as its source
outcome does, and a read that fails or is over a limit gives the
format-only entry with the outcome that says why.

See also: :mod:`pitloom.extract.scanner` (a model file) and
:mod:`pitloom.extract._model_bundle_read` (a model directory with a reader).
"""

from __future__ import annotations

import logging
from pathlib import Path

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.base_model_caller import mark_read
from pitloom.core.claim import REASON_READER_NOT_RUN, SourceRef
from pitloom.core.claim_entry import place_entry, place_record
from pitloom.core.internal_error import InternalError
from pitloom.core.source_metadata import model_cap
from pitloom.extract._format_only import format_only, own_source, set_paths
from pitloom.extract._reader_log import capture_reader_logs
from pitloom.extract._scanner_messages import relog_reader_records, say_unread
from pitloom.extract._source_outcomes import (
    failed,
    record_partial,
    record_uncounted,
    refused,
)
from pitloom.extract.ai_model import read_ai_model
from pitloom.extract.ai_model.limits import (
    ModelOverCap,
    ScanBudgetExceeded,
    cap_and_warn,
)
from pitloom.extract.ai_model.reader_requirements import require_library
from pitloom.extract.scan_candidates import ModelCandidate
from pitloom.logging_config import loggable
from pitloom.messages import code_of
from pitloom.messages.files import (
    METADATA_NOT_READ,
    OVER_CAP,
    Cap,
    warn_over_cap,
)

__all__ = ["read_or_stub", "settled"]

# The scanner's: its lines are the scan's.
log = logging.getLogger("pitloom.extract.scanner")


def _restore_source_name(
    meta: AiModelMetadata, path: Path, candidate: ModelCandidate
) -> None:
    """Name *candidate*'s file in the entries a reader wrote under the name
    of *path*, the copy it read: in the model's provenance, in its conflict
    records and in the provenance of each dataset the reader found. A claim
    names the file by its path inside what holds it, with that as its
    ``Container`` (:attr:`ModelCandidate.source_label`,
    :attr:`ModelCandidate.container`), as its source outcome does; a claim of
    a file nothing holds, by the file's own name.

    The source only (:func:`~pitloom.core.claim_entry.place_entry`): a
    model's own metadata may contain the same text.
    """
    target = own_source(candidate)
    if candidate.source_label is not None:
        target = SourceRef(label=candidate.source_label, container=candidate.container)
    maps = [meta.provenance]
    for ref in meta.datasets:
        maps.append(ref.metadata.provenance)
        ref.metadata.passed_over.place(path.name, target)
    for provenance in maps:
        for key, value in provenance.items():
            provenance[key] = place_entry(value, path.name, target)
    meta.field_conflicts = tuple(
        place_record(record, path.name, target) for record in meta.field_conflicts
    )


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


def settled(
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


def read_or_stub(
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
        if code_of(e) == OVER_CAP.code:  # the whole archive is refused
            raise
        say_unread(log, fmt, candidate, e, path)
        return failed(fmt, candidate, e), None
    log.debug(
        "Discovered AI model: %s (format: %s)",
        loggable(candidate.distribution_path),
        fmt,
    )
    return meta, reached
