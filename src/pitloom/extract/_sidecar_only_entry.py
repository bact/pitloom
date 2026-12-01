# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entry of a model file in a format Pitloom recognises but does not read
(:mod:`pitloom.extract.ai_model.sidecar_only`): what the files beside it
state, the weights file of an OpenVINO IR pair, the entry cap and the one
``reader-missing`` line; the same entry for a file of a format with a
reader whose read failed (:func:`complete_failed_entry`, no line of its
own); and the record of such a file as another serialisation of a model
beside it (:func:`serialisation_files`).

The same completion as a read format gets (:func:`~pitloom.extract.scanner.
read_model_candidate`): the Hugging Face config, tokenizer and card sidecars
(:func:`~pitloom.extract._hf_sidecar.fill_from_sidecars`), only for a file on
disk, and the entry cap. What needs the weights is already ``not_measured``
(:func:`~pitloom.extract.ai_model.sidecar_only.format_only_entry`).

A file of the model that is not its model file is measured once
(:func:`measure_beside`): its digests are the producer's, when it measured
them (a project's file list), else read here in chunks by the rule a model
directory's files are (a Git LFS pointer recorded as one, with no digest; in
a Git URL's clone a link out of the clone is not followed).

See also: :mod:`pitloom.extract.scanner` and
:mod:`pitloom.extract._model_grouping` (the callers).
"""

from __future__ import annotations

import logging
import os
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.evidence import DECLARED, MEASURED_READ
from pitloom.core.model_companion import (
    SERIALISATION_ROLE,
    WEIGHTS_ROLE,
    CompanionFile,
    Serialisation,
)
from pitloom.extract._hf_sidecar import (
    SidecarCache,
    fill_from_sidecars,
    shown_beside,
)
from pitloom.extract._model_directory_walk import ListedFile, measure_file
from pitloom.extract.ai_model.format_roles import is_unread
from pitloom.extract.ai_model.limits import cap_and_warn
from pitloom.extract.ai_model.sidecar_only import (
    NEEDS_PAIR,
    pair_name,
    recognition_of,
)
from pitloom.logging_config import loggable
from pitloom.messages import emit
from pitloom.messages.model_formats import NO_READER, NO_READER_FILE_LINE

if TYPE_CHECKING:
    from pitloom.extract.scan_candidates import ModelCandidate

__all__ = [
    "complete_failed_entry",
    "complete_unread_entry",
    "measure_beside",
    "serialisation_files",
]

log = logging.getLogger(__name__)


def _stat_size(path: os.PathLike[str]) -> int | None:
    """The size of *path* from the file system (a link in a Git URL's clone
    not followed); ``None`` when it cannot be looked at."""
    try:
        return os.stat(path, follow_symlinks=not in_remote_clone()).st_size
    except OSError:
        return None


def measure_beside(
    candidate: ModelCandidate, name: str, *, quiet: bool = False
) -> ListedFile:
    """The record of the file *name* in the directory of *candidate*'s file:
    nothing measured for an archive member; the producer's digests when it
    measured both (:attr:`~pitloom.extract.scan_candidates.ModelCandidate.measured`),
    else one chunked read here
    (:func:`~pitloom.extract._model_directory_walk.measure_file`, the rule a
    model directory's files are measured by: a Git LFS pointer, a file that
    cannot be read, one out of a Git URL's clone get no digest and the
    reason; *quiet*: the record says it, no ``WARNING:`` does)."""
    if candidate.read_path is None:
        return ListedFile(name)
    path = candidate.read_path.with_name(name)
    known = None if candidate.measured is None else candidate.measured(name)
    if known is not None and known.sha512 is not None:
        return ListedFile(name, known.sha256, known.sha512, _stat_size(path))
    shown = shown_beside(candidate.physical_path, name)
    return measure_file(path, name, shown, log, quiet=quiet)


def _companion(
    listed: ListedFile, role: str, serialisation: Serialisation | None = None
) -> CompanionFile:
    """The companion file of *role* that the record *listed* measured."""
    return CompanionFile(
        listed.name,
        role,
        listed.sha256,
        listed.sha512,
        listed.size,
        serialisation,
        listed.unmeasured,
    )


def _weights_file(candidate: ModelCandidate) -> CompanionFile:
    """The ``.bin`` beside the OpenVINO IR ``.xml`` of *candidate*, with its
    digests and size when it is a file on disk (:func:`measure_beside`)."""
    name = pair_name(PurePosixPath(candidate.distribution_path).name)
    return _companion(measure_beside(candidate, name), WEIGHTS_ROLE)


def serialisation_files(
    candidate: ModelCandidate, fmt: AiModelFormat
) -> list[CompanionFile]:
    """The record of *candidate*, a file of *fmt* (recognised, not read in
    this run), as another serialisation of the model beside it: its file,
    measured, with its format, how it was recognised
    (:func:`~pitloom.extract.ai_model.sidecar_only.recognition_of`) and
    whether Pitloom has a reader for it
    (:func:`~pitloom.extract.ai_model.format_roles.is_unread`), then, for an
    OpenVINO IR, its weights file. Nothing of it is read but its hashes; a
    file that cannot be hashed is recorded so, saying nothing: it is listed
    under a model Pitloom reads, which says nothing new of its own."""
    name = PurePosixPath(candidate.distribution_path).name
    recognised = recognition_of(fmt)
    evidence = DECLARED if recognised.declared else MEASURED_READ
    readable = not is_unread(fmt)
    files = [
        _companion(
            measure_beside(candidate, name, quiet=True),
            SERIALISATION_ROLE,
            Serialisation(str(fmt), evidence, recognised.field, readable=readable),
        )
    ]
    if fmt in NEEDS_PAIR:
        pair = pair_name(name)
        files.append(
            _companion(
                measure_beside(candidate, pair, quiet=True),
                SERIALISATION_ROLE,
                Serialisation(
                    str(fmt),
                    evidence,
                    recognised.field,
                    part_of=name,
                    readable=readable,
                ),
            )
        )
    return files


def complete_unread_entry(
    meta: AiModelMetadata,
    fmt: AiModelFormat,
    candidate: ModelCandidate,
    sidecars: SidecarCache | None,
) -> AiModelMetadata:
    """*meta*, the entry of the *candidate* file of *fmt* (a recognised,
    not read format), completed: its companion files, what the files beside
    it state (a file on disk only), the entry cap, then the one
    ``reader-missing`` line, whatever the number of fields it leaves out."""
    _complete(meta, fmt, candidate, sidecars)
    emit(
        log,
        NO_READER,
        logging.INFO,
        line=NO_READER_FILE_LINE,
        format=fmt,
        file=candidate.physical_path,
    )
    log.debug(
        "Discovered AI model: %s (format: %s)",
        loggable(candidate.distribution_path),
        fmt,
    )
    return meta


def complete_failed_entry(
    meta: AiModelMetadata,
    fmt: AiModelFormat,
    candidate: ModelCandidate,
    sidecars: SidecarCache | None,
) -> AiModelMetadata:
    """*meta*, the format-only entry of the *candidate* file of *fmt* whose
    reader failed (a format of
    :data:`~pitloom.extract.ai_model.format_roles.FALLBACK_ENTRY_FORMATS`),
    completed as :func:`complete_unread_entry` completes one, with no line
    of its own: the scanner has said why the read failed."""
    _complete(meta, fmt, candidate, sidecars)
    log.debug(
        "Discovered AI model: %s (format: %s, not read)",
        loggable(candidate.distribution_path),
        fmt,
    )
    return meta


def _complete(
    meta: AiModelMetadata,
    fmt: AiModelFormat,
    candidate: ModelCandidate,
    sidecars: SidecarCache | None,
) -> None:
    """Complete *meta* in place: the weights file of a pair, the sidecars
    of a file on disk, the entry cap."""
    if fmt in NEEDS_PAIR:
        meta.companion_files = [_weights_file(candidate)]
    if candidate.read_path is not None:
        fill_from_sidecars(meta, candidate.read_path, candidate.physical_path, sidecars)
    cap_and_warn(meta, fmt, loggable(candidate.physical_path))
