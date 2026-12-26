# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A directory that is an AI model (a Core ML ``.mlpackage`` or ``.mlmodelc``,
a TensorFlow SavedModel, an Orbax checkpoint:
:mod:`pitloom.extract.ai_model.directory_formats`): how a producer finds one,
the files of it, and its entry, the one rule of every surface.

**Found.** From a list of paths (a project's files, a wheel's members): each
ancestor directory with a bundle suffix, and the directory of each file
named as a container marker (:func:`directory_paths`), the paths under each
gathered in one pass (:func:`members_by_directory`); then confirmed by its
marker, read bounded
(:func:`~pitloom.extract._model_directory_disk.recognise_on_disk` for a
directory on disk). A bundle (by its suffix) is always a model directory. A
container (a marker in a directory of any name) is one only when it is no
Python package or project (:func:`is_package_root`) and no model file of a
format Pitloom reads lies directly in it (the scan's plan decides that:
:mod:`pitloom.extract._model_scan_plan`). Only the outermost of nested ones
is a model (:func:`outermost`), and it owns its files: a model file under
it of any format (the ``model.mlmodel`` of an ``.mlpackage``, an ``.onnx``)
and a model directory in it are files of its model, never models of their
own (:func:`under_any`). Each model directory in it is named in one
``INFO:`` when its files are listed (:func:`say_inner_directories`).

**Its files.** Every regular file under it, by its POSIX path from the
directory, sorted, each with its measured digests and size: a project's or
wheel's from its own list; on disk from one bounded walk
(:func:`~pitloom.extract._model_directory_walk.walk_directory`: its caps,
and the links it does not follow, are there).

**Its entry** (:func:`read_directory_candidate`): the directory's name and
format, its files as member files (role ``directory``) that the model
package ``contains``, its source outcome (``failed``, reason ``no-reader``:
the directory is the source) and one ``no-reader`` line; one of a format
with a reader, on disk, is read instead
(:mod:`pitloom.extract._model_bundle_read`). Otherwise no fact is
taken from a file in it, and the listing of its files is no judgement, so
neither gets a claim. Beside a model file of a format Pitloom reads,
in a directory whose ``config.json`` is a Hugging Face model config, it is
another serialisation of that file's model instead
(:func:`directory_serialisation_files`;
:mod:`pitloom.extract._model_grouping`); so is a container that is no model
directory because such a file lies in it (:func:`container_serialisation_files`:
its own files only).

See also: :mod:`pitloom.extract.scanner` (where a scan lists it),
:mod:`pitloom.extract.model_target` (``loom model DIR``),
:mod:`pitloom.extract._model_directory_disk` (a directory on disk) and
:mod:`pitloom.extract._model_directory_walk` (its files on disk).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence, Set
from dataclasses import dataclass
from pathlib import Path, PurePath, PurePosixPath

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.model_format_recognition import FormatRecognition
from pitloom.core.model_member import (
    DIRECTORY_ROLE,
    SERIALISATION_ROLE,
    MemberFile,
    Serialisation,
)
from pitloom.core.project_markers import PROJECT_MARKERS
from pitloom.core.source_path import label_names
from pitloom.extract._beside import shown_in
from pitloom.extract._format_only import no_reader_outcome
from pitloom.extract._model_bundle_read import read_bundle
from pitloom.extract._model_directory_walk import ListedFile
from pitloom.extract._model_sidecar_facts import (
    beside_directory,
    fill_unread_from_sidecars,
)
from pitloom.extract._model_sidecars import SidecarCache
from pitloom.extract.ai_model.directory_formats import (
    CONTAINER_FORMATS,
    MARKER_CAP,
    READ_DIRECTORY_FORMATS,
    Marker,
    MarkerOverCap,
    bundle_format,
    container_part,
    is_marker_name,
    recognise_directory,
)
from pitloom.extract.ai_model.limits import cap_and_warn
from pitloom.logging_config import loggable, once_path
from pitloom.messages import emit
from pitloom.messages.files import warn_over_cap
from pitloom.messages.model_formats import (
    NO_READER,
    NO_READER_DIRECTORY_LINE,
    NO_READER_DIRECTORY_NOT_ON_DISK_LINE,
    NO_READER_DIRECTORY_UNLISTED_LINE,
    SERIALISATION_AMBIGUOUS_NESTED,
)

__all__ = [
    "PACKAGE_MARKER",
    "DirectoryCandidate",
    "container_serialisation_files",
    "directory_paths",
    "directory_serialisation_files",
    "is_container",
    "directory_source",
    "inner_directories",
    "is_package_root",
    "listed_files",
    "members_by_directory",
    "outermost",
    "read_directory_candidate",
    "recognise_said",
    "recognised_inside",
    "say_inner_directories",
    "sorted_candidates",
    "under_any",
]

log = logging.getLogger(__name__)

#: The file that makes a directory a Python package.
PACKAGE_MARKER = "__init__.py"


@dataclass(frozen=True)
# pylint: disable-next=too-many-instance-attributes
class DirectoryCandidate:
    """A directory confirmed as a model of a directory format, as one
    producer sees it.

    Attributes:
        distribution_path: Its POSIX in-distribution path (its name alone
            for a directory named on its own; a Git URL's clone root by the
            repository's name).
        physical_path: Its stable display path (as
            :attr:`~pitloom.extract.scan_candidates.ModelCandidate.physical_path`).
        recognition: The format its marker showed, and that marker.
        files: Its files, sorted by name (:class:`ListedFile`); each call
            lists them (and may warn) again, so a reader calls it once.
        package_root: Whether a Python package's or project's file is
            directly in it (:func:`is_package_root`): a container is then no
            model directory.
        read_path: The directory on disk, when it is one; ``None`` in a
            wheel.
        sibling: Whether a regular file of a given name is beside the
            directory (in its parent), spelt exactly; ``None``: unknown.
        source_label: Its path inside :attr:`container` (POSIX), the label
            of its source outcome; ``None``: its own name.
        container: The name of what holds it (a wheel's canonical file
            name, a Git URL's repository URL), when its source outcome
            names one; ``None`` otherwise.
        container_note: The ``Note`` of its source outcome: the limit a
            name of :attr:`container` reached; ``None``: none reached.
        disk: Whether :attr:`read_path` is the user's own directory on
            disk, not a copy Pitloom made: its source outcome then names
            it in NFC, with its ``Listed``.
        root: The directory a claim names the directory's parent from,
            when it names it as what holds a file beside the model (a
            project's directory); ``None``: by its name alone.
        inner_format: The directory format of a directory in it, given by
            its POSIX path from it, as the producer recognises one (its
            marker read bounded, or a recognition the producer already
            made); ``None`` for none. ``None`` here: none is looked for.
    """

    distribution_path: str
    physical_path: str
    recognition: FormatRecognition
    files: Callable[[], list[ListedFile]]
    package_root: bool
    read_path: Path | None = None
    sibling: Callable[[str], bool] | None = None
    source_label: str | None = None
    container: str | None = None
    container_note: str | None = None
    disk: bool = False
    root: PurePath | None = None
    inner_format: Callable[[str], AiModelFormat | None] | None = None

    @property
    def model_format(self) -> AiModelFormat:
        """The format its marker showed."""
        return self.recognition.model_format


def is_package_root(names: Collection[str]) -> bool:
    """Whether a directory whose files directly in it are *names* (bare
    names) is a Python package's (``__init__.py``) or a project's
    (:data:`~pitloom.core.project_markers.PROJECT_MARKERS`)."""
    return PACKAGE_MARKER in names or any(m in names for m in PROJECT_MARKERS)


def is_container(fmt: AiModelFormat) -> bool:
    """Whether *fmt* is recognised by a marker in a directory of any name
    (:data:`~pitloom.extract.ai_model.directory_formats.CONTAINER_FORMATS`),
    not by a bundle's suffix."""
    return fmt in CONTAINER_FORMATS


def directory_paths(paths: Iterable[str]) -> list[str]:
    """The directories of the POSIX *paths* that could be models, sorted:
    each ancestor with a bundle suffix, and the directory of each file named
    as a container marker; never the distribution's root."""
    found: set[str] = set()
    for path in paths:
        pure = PurePosixPath(path)
        for parent in pure.parents:
            if parent.name and bundle_format(parent.name) is not None:
                found.add(parent.as_posix())
        if is_marker_name(pure.name) and pure.parent.name:
            found.add(pure.parent.as_posix())
    return sorted(found)


def members_by_directory(
    paths: Iterable[str], directories: Iterable[str]
) -> dict[str, list[str]]:
    """Each of the POSIX *directories* to the *paths* under it, in the order
    of *paths*, from one pass over them (each path's ancestors looked up):
    never a scan of every path per directory."""
    found: dict[str, list[str]] = {directory: [] for directory in directories}
    for path in paths:
        for parent in PurePosixPath(path).parents:
            members = found.get(parent.as_posix())
            if members is not None:
                members.append(path)
    return found


def under_any(path: str, directories: Set[str]) -> bool:
    """Whether the POSIX *path* is under one of *directories* (each of its
    ancestors looked up)."""
    return any(
        parent.as_posix() in directories for parent in PurePosixPath(path).parents
    )


def outermost(paths: Iterable[str]) -> list[str]:
    """The POSIX *paths* not under another of them, sorted."""
    chosen: set[str] = set()
    for path in sorted(set(paths)):
        if not under_any(path, chosen):
            chosen.add(path)
    return sorted(chosen)


def recognise_said(
    name: str,
    read: Callable[[Marker], bytes | None],
    shown: str,
    place: str | os.PathLike[str],
) -> FormatRecognition | None:
    """:func:`~pitloom.extract.ai_model.directory_formats.recognise_directory`
    of the directory *name* (named *shown*, at *place*: of a wheel, under the
    path of its file), a marker over its cap said once in an ``over-cap`` line:
    the directory is then no model."""
    try:
        return recognise_directory(name, read)
    except MarkerOverCap as exc:
        warn_over_cap(
            log,
            MARKER_CAP,
            f"{shown.rstrip('/')}/{exc.marker.name}",
            "the directory not recognised as a model",
            once=True,
            key=once_path(os.path.join(place, exc.marker.name)),
        )
        return None


def _name_of(candidate: DirectoryCandidate) -> str:
    """The directory's own name."""
    return PurePosixPath(candidate.distribution_path).name


def listed_files(candidate: DirectoryCandidate) -> list[ListedFile]:
    """The files of the model directory *candidate*, listed once: the one
    listing of every route that records them, a model directory of its own
    and one listed under a model Pitloom reads alike. A cap bounds what is
    read, never what is said: the files read up to it are listed, and the
    listing says each cap and each file it could not read in its own
    ``WARNING:``. Each model directory in it is said
    (:func:`say_inner_directories`): its files are this directory's."""
    files = candidate.files()
    say_inner_directories(candidate, files)
    return files


def inner_directories(
    candidate: DirectoryCandidate, files: Iterable[ListedFile]
) -> list[tuple[str, AiModelFormat]]:
    """The model directories in the model directory *candidate*, whose
    listed files are *files*, by POSIX path from it, sorted, each with its
    format: of each directory that could be one by the names of *files*
    (:func:`directory_paths`), the format the producer recognises
    (:attr:`DirectoryCandidate.inner_format`). The one rule of every
    route."""
    recognise = candidate.inner_format
    if recognise is None:
        return []
    found: list[tuple[str, AiModelFormat]] = []
    for path in directory_paths(listed.name for listed in files):
        fmt = recognise(path)
        if fmt is not None:
            found.append((path, fmt))
    return found


def recognised_inside(
    formats: Mapping[str, AiModelFormat], prefix: str
) -> Callable[[str], AiModelFormat | None]:
    """The :attr:`DirectoryCandidate.inner_format` of the directory
    *prefix* (a POSIX distribution path) of a producer that recognised its
    directories from a list (a project's files, a wheel's members): the
    format of a directory in it as *formats*, each directory's by
    distribution path, holds it when it is asked (filled while the list is
    read: no marker is read twice)."""

    def inner_format(rel: str) -> AiModelFormat | None:
        return formats.get(f"{prefix}/{rel}")

    return inner_format


def say_inner_directories(
    candidate: DirectoryCandidate, files: Iterable[ListedFile]
) -> None:
    """Say, in one ``INFO:`` each, that a model directory in the model
    directory *candidate* (:func:`inner_directories` of its *files*) is no
    model of its own: the outermost model directory owns its files."""
    outer = candidate.physical_path.rstrip("/\\")
    for path, fmt in inner_directories(candidate, files):
        emit(
            log,
            SERIALISATION_AMBIGUOUS_NESTED,
            logging.INFO,
            file=shown_in(outer, path),
            format=fmt,
            files=outer,
        )


def _members(
    files: Iterable[ListedFile],
    name: str,
    role: str,
    serialisation: Serialisation | None,
) -> list[MemberFile]:
    """The *files* of a model directory as member files of *role*, each
    named by its path from the directory's parent: under *name*, the
    directory's own (its files' paths alone for ``""``)."""
    return [
        MemberFile(
            f"{name}/{listed.name}" if name else listed.name,
            role,
            listed.sha256,
            listed.sha512,
            listed.size,
            serialisation,
            listed.unmeasured,
            listed.lfs_oid,
        )
        for listed in files
    ]


def directory_source(candidate: DirectoryCandidate) -> tuple[str, str | None]:
    """How the source outcome of the model directory *candidate* names it:
    its label and its ``Listed``. Its path inside what holds it
    (:attr:`DirectoryCandidate.source_label`), else its own name; of the
    user's own directory on disk the name is NFC, with the name as its
    parent lists it when that differs
    (:func:`pitloom.core.source_path.label_names`)."""
    if candidate.source_label is not None:
        return candidate.source_label, None
    name = _name_of(candidate)
    if not candidate.disk or candidate.read_path is None:
        return name, None
    names = label_names(name, candidate.read_path, None)
    return names.label, names.listed


def read_directory_candidate(
    candidate: DirectoryCandidate,
    *,
    listed: bool = True,
    sidecars: SidecarCache | None = None,
) -> AiModelMetadata:
    """The entry of the model directory *candidate*: its name and format,
    its files (role ``directory``) and its source outcome, the directory
    as the source (``failed``, reason ``no-reader``); what the Hugging Face
    files beside it state (on disk only;
    :func:`~pitloom.extract._model_sidecar_facts.fill_unread_from_sidecars`,
    through the scan's *sidecars*), cut and settled as every model's; then
    one ``no-reader`` line. No fact is taken from a file in it. With
    ``listed=False`` (a caller that writes no file of the model) its files
    are not listed: none is walked or hashed, no file beside it is read,
    and the line says so.

    One of a format with a reader
    (:data:`~pitloom.extract.ai_model.directory_formats.READ_DIRECTORY_FORMATS`)
    is read instead where it is one directory on disk
    (:func:`~pitloom.extract._model_bundle_read.read_bundle`); not in a
    wheel, nor where a build assembles it from several directories."""
    fmt = candidate.model_format
    if fmt in READ_DIRECTORY_FORMATS and candidate.read_path is not None:
        return _read(candidate, candidate.read_path, listed, sidecars)
    label, listed_as = directory_source(candidate)
    name = _name_of(candidate)
    info = AiModelFormatInfo(model_format=fmt, file_name=name)
    info.source_label = candidate.source_label
    info.container = candidate.container
    if candidate.source_label is None and label != name:  # its NFC label
        info.source_label, info.source_listed, info.file_name = label, listed_as, label
    info.file_path_relative = candidate.distribution_path
    info.physical_path = candidate.physical_path
    info.mark_recognised(candidate.recognition)
    meta = AiModelMetadata(format_info=info)
    meta.source_outcome.append(
        no_reader_outcome(
            label, candidate.container, candidate.container_note, listed=listed_as
        )
    )
    if listed:
        files = listed_files(candidate)
        meta.member_files = _members(files, name, DIRECTORY_ROLE, None)
    if listed:
        fill_unread_from_sidecars(meta, beside_directory(candidate), sidecars)
    cap_and_warn(meta, fmt, loggable(candidate.physical_path))
    line = NO_READER_DIRECTORY_LINE if listed else NO_READER_DIRECTORY_UNLISTED_LINE
    if fmt in READ_DIRECTORY_FORMATS:  # only a scan, which lists, meets one
        line = NO_READER_DIRECTORY_NOT_ON_DISK_LINE
    emit(
        log,
        NO_READER,
        logging.INFO,
        line=line,
        format=fmt,
        file=candidate.physical_path,
    )
    return meta


def _read(
    candidate: DirectoryCandidate,
    path: Path,
    listed: bool,
    sidecars: SidecarCache | None,
) -> AiModelMetadata:
    """The entry of *candidate*, the directory *path* on disk, read, its
    files listed first when *listed*."""
    files = listed_files(candidate) if listed else None
    members = _members(files or (), _name_of(candidate), DIRECTORY_ROLE, None)
    names = None if files is None else frozenset(file.name for file in files)
    return read_bundle(candidate, path, members, names, sidecars)


def _recognised(fmt: AiModelFormat, directory: str | None) -> Serialisation:
    """The :class:`Serialisation` of a directory of *fmt* (named
    *directory*, ``None`` for the model file's own directory)."""
    return Serialisation(str(fmt), directory=directory)


def directory_serialisation_files(candidate: DirectoryCandidate) -> list[MemberFile]:
    """The record of *candidate* as another serialisation of the model
    beside it: each file of it, measured, with the directory's format and
    the directory's name. Its files are listed as those of a model
    directory of its own are (:func:`listed_files`: what a cap let through,
    a file that could not be read with why, each said in its line)."""
    name = _name_of(candidate)
    found = _recognised(candidate.model_format, name)
    return _members(listed_files(candidate), name, SERIALISATION_ROLE, found)


def container_serialisation_files(candidate: DirectoryCandidate) -> list[MemberFile]:
    """The record of the container *candidate* (a SavedModel, an Orbax step)
    whose directory is the model file's own as another serialisation of
    that model: only the files that are the container's own
    (:func:`~pitloom.extract.ai_model.directory_formats.container_part`),
    named by their path from the directory, measured, with the format.
    Its files are listed once (each read once), as
    :func:`directory_serialisation_files` lists them; it is no model
    directory, so none in it is said as a model directory inside one."""
    files = candidate.files()
    listed = {file.name for file in files}
    fmt = candidate.model_format
    own = [f for f in files if container_part(fmt, f.name, listed.__contains__)]
    return _members(own, "", SERIALISATION_ROLE, _recognised(fmt, None))


def sorted_candidates(
    candidates: Sequence[DirectoryCandidate],
) -> list[DirectoryCandidate]:
    """*candidates* sorted by distribution path, then physical path, the
    outermost only (one under another is a file of it)."""
    ordered = sorted(candidates, key=lambda c: (c.distribution_path, c.physical_path))
    keep = set(outermost(c.distribution_path for c in ordered))
    return [c for c in ordered if c.distribution_path in keep]
