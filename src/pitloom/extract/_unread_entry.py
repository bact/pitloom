# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entry of a model file in a format Pitloom recognises and has no
reader for (:mod:`pitloom.extract.ai_model.unread_formats`): the format-only
entry with its source outcome (``failed``, reason ``no-reader``), the
weights file of an OpenVINO IR pair and the one ``no-reader`` line; and
the record of such a file as another serialisation of a model beside it
(:func:`serialisation_files`).

No fact is taken from the file's content, so the entry has no claim of it:
a fact that cannot be computed gets none. What the Hugging Face files
beside the file state is recorded as for a model Pitloom reads
(:mod:`pitloom.extract._model_sidecar_facts`).

A file of the model that is not its model file is measured once
(:func:`measure_beside`): a link out of its folder first gets no digest,
said once, as in a model directory; else its digests are the producer's,
when it measured them (a project's file list), else read here in chunks by
the rule a model directory's files are (a Git LFS pointer recorded as one,
with no digest; in a Git URL's clone a link out of the clone is not
followed).

A model of a format with a reader, its file not read, is filled from the
files beside it here too (:func:`fill_stub`).

See also: :mod:`pitloom.extract.scanner` and
:mod:`pitloom.extract._model_grouping` (the callers).
"""

from __future__ import annotations

import logging
import os
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.model_member import (
    SERIALISATION_ROLE,
    WEIGHTS_ROLE,
    MemberFile,
    Serialisation,
)
from pitloom.extract._beside import shown_beside
from pitloom.extract._format_only import no_reader
from pitloom.extract._model_directory_walk import ListedFile, link_out, measure_file
from pitloom.extract._model_sidecar_facts import beside_file, fill_unread_from_sidecars
from pitloom.extract._model_sidecars import SidecarCache
from pitloom.extract.ai_model.limits import cap_and_warn
from pitloom.extract.ai_model.unread_formats import NEEDS_PAIR, pair_name
from pitloom.logging_config import loggable
from pitloom.messages import emit
from pitloom.messages.model_formats import (
    NO_READER,
    NO_READER_FILE_LINE,
    NO_READER_FILE_UNLISTED_LINE,
)

if TYPE_CHECKING:
    from pitloom.extract.scan_candidates import ModelCandidate

__all__ = [
    "cap_stub",
    "fill_stub",
    "measure_beside",
    "serialisation_files",
    "unread_entry",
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
    nothing measured for an archive member, nor for a name the producer's
    list does not hold; the producer's digests when it
    measured both (:attr:`~pitloom.extract.scan_candidates.BesideFiles.measured`)
    and it is no link out of its folder
    (:func:`~pitloom.extract._model_directory_walk.link_out`, asked first: no
    digest and why), else one chunked read here, of the file where the
    producer's list places it
    (:attr:`~pitloom.extract.scan_candidates.BesideFiles.located`; none:
    beside the model file on disk)
    (:func:`~pitloom.extract._model_directory_walk.measure_file`, the rule a
    model directory's files are measured by: a Git LFS pointer, a file that
    cannot be read, one out of a Git URL's clone get no digest and the
    reason; *quiet*: the record says it, no ``WARNING:`` does)."""
    if candidate.read_path is None:
        return ListedFile(name)
    path: Path | None = candidate.read_path.with_name(name)
    if candidate.beside.located is not None:
        path = candidate.beside.located(name)
    if path is None:
        return ListedFile(name)
    shown = shown_beside(candidate.physical_path, name)
    out = link_out(path, name, shown, quiet=quiet)
    if out is not None:
        return out  # before any digest the producer holds of it
    measured = candidate.beside.measured
    known = None if measured is None else measured(name)
    if known is not None and known.sha512 is not None:
        return ListedFile(name, known.sha256, known.sha512, _stat_size(path))
    return measure_file(path, name, shown, log, quiet=quiet)


def _member(
    listed: ListedFile, role: str, serialisation: Serialisation | None = None
) -> MemberFile:
    """The member file of *role* that the record *listed* measured."""
    return MemberFile(
        listed.name,
        role,
        listed.sha256,
        listed.sha512,
        listed.size,
        serialisation,
        listed.unmeasured,
        listed.lfs_oid,
    )


def _weights_file(candidate: ModelCandidate) -> MemberFile:
    """The ``.bin`` beside the OpenVINO IR ``.xml`` of *candidate*, with its
    digests and size when it is a file on disk (:func:`measure_beside`)."""
    name = pair_name(PurePosixPath(candidate.distribution_path).name)
    return _member(measure_beside(candidate, name), WEIGHTS_ROLE)


def serialisation_files(
    candidate: ModelCandidate, fmt: AiModelFormat
) -> list[MemberFile]:
    """The record of *candidate*, a file of *fmt* (a format with no
    reader), as another serialisation of the model beside it: its file,
    measured, with its format, then, for an OpenVINO IR, its weights file.
    Nothing of it is read but its hashes; a file that cannot be hashed is
    recorded so, saying nothing: it is listed under a model Pitloom reads,
    which says nothing new of its own."""
    name = PurePosixPath(candidate.distribution_path).name
    files = [
        _member(
            measure_beside(candidate, name, quiet=True),
            SERIALISATION_ROLE,
            Serialisation(str(fmt)),
        )
    ]
    if fmt in NEEDS_PAIR:
        pair = pair_name(name)
        files.append(
            _member(
                measure_beside(candidate, pair, quiet=True),
                SERIALISATION_ROLE,
                Serialisation(str(fmt), part_of=name),
            )
        )
    return files


def fill_stub(
    meta: AiModelMetadata,
    candidate: ModelCandidate,
    fmt: AiModelFormat,
    sidecars: SidecarCache | None,
) -> None:
    """Give *meta*, the format-only entry of *candidate*, a file of *fmt*
    whose reader did not give its content, what the Hugging Face files
    beside it state when the file is sound
    (:func:`~pitloom.extract._model_sidecar_facts.fill_unread_from_sidecars`);
    the caller settles it (:func:`cap_stub`)."""
    fill_unread_from_sidecars(meta, beside_file(candidate, fmt), sidecars)


def cap_stub(
    meta: AiModelMetadata, candidate: ModelCandidate, fmt: AiModelFormat
) -> None:
    """Cut and settle *meta*, a format-only entry, as every model's: its
    name is that of its file, which may not be UTF-8."""
    cap_and_warn(meta, fmt, loggable(candidate.physical_path))


def unread_entry(
    fmt: AiModelFormat,
    candidate: ModelCandidate,
    *,
    listed: bool = True,
    sidecars: SidecarCache | None = None,
) -> AiModelMetadata:
    """The entry of the *candidate* file of *fmt*, a format with no reader:
    its format-only entry and source outcome
    (:func:`~pitloom.extract._format_only.no_reader`), its member files
    (the weights of an OpenVINO IR pair), what the Hugging Face files
    beside it state (a file on disk only;
    :func:`~pitloom.extract._model_sidecar_facts.fill_unread_from_sidecars`,
    through the scan's *sidecars*), cut and settled as every model's, then
    the one ``no-reader`` line. With ``listed=False`` (a caller that
    writes no file of the model) no member file is recorded, so none is
    hashed, no file beside it is read, and the line says so."""
    meta = no_reader(fmt, candidate)
    if listed and fmt in NEEDS_PAIR:
        meta.member_files = [_weights_file(candidate)]
    if listed:
        fill_unread_from_sidecars(meta, beside_file(candidate, fmt), sidecars)
    cap_and_warn(meta, fmt, loggable(candidate.physical_path))
    emit(
        log,
        NO_READER,
        logging.INFO,
        line=NO_READER_FILE_LINE if listed else NO_READER_FILE_UNLISTED_LINE,
        format=fmt,
        file=candidate.physical_path,
    )
    log.debug(
        "Discovered AI model: %s (format: %s)",
        loggable(candidate.distribution_path),
        fmt,
    )
    return meta
