# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which of a project's models a file given to ``loom enrich --project-dir``
is, so that its fragment names that one and not another of the same name.

See also: :mod:`pitloom.assemble._model_enrich` (the caller) and
:mod:`pitloom.assemble.spdx3._project_model_ids` (the ids).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path, PurePath, PurePosixPath
from typing import NamedTuple

from pitloom.assemble._model_weight_files import same_weights
from pitloom.assemble.spdx3._project_model_ids import project_model_ids
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.file_identity import file_id, fold_name, on_disk_name
from pitloom.core.path_below import below_root, on_disk_parts
from pitloom.extract._model_directory_disk import model_directory_name
from pitloom.extract._model_folder import names_text
from pitloom.extract.ai_model.directory_formats import markers_of
from pitloom.extract.scanner_project import scan_project_for_ai_models
from pitloom.id_registry import IdRegistry
from pitloom.logging_config import unsaid_lines
from pitloom.messages import CodedFileNotFoundError, emit
from pitloom.messages.targets import (
    INPUT_NOT_FOUND_MODEL,
    PROJECT_MODEL_COPY_LINE,
    PROJECT_MODEL_SEVERAL_LINE,
)

__all__ = ["model_id_in_project"]

log = logging.getLogger(__name__)


class _File(NamedTuple):
    """A file of a model of the project: its *path* on disk and its SHA-256
    (``None``: not measured)."""

    path: str
    sha256: str | None


class _Listed(NamedTuple):
    """A model of the project as the project's files list it: its *name*, the
    path it is *listed* by, POSIX (its place on disk can be another: a
    ``src/`` layout, a linked folder, a file taken in from elsewhere) and its
    *files*, by path from the folder its own file or directory is in."""

    name: str
    listed: str
    files: Mapping[str, _File]


class _Place(NamedTuple):
    """Where a file or directory of a model is: its *path* on disk, and the
    one it is *listed* by."""

    path: str
    listed: PurePosixPath


def _listed(doc: DocumentModel, project_dir: Path) -> list[_Listed]:
    held = {f.distribution_path: f for f in doc.project.files}
    found = []
    for model in doc.ai_models:
        relative = PurePosixPath(model.format_info.file_path_relative or "")
        names = {member.name: member.sha256 for member in model.member_files}
        files = {}
        for name, sha256 in {relative.name: None, **names}.items():
            file = held.get((relative.parent / name).as_posix())
            if file is not None:
                path = os.path.join(project_dir, file.physical_path)
                files[name] = _File(path, sha256 or file.digest_sha256)
        found.append(_Listed(model.resolve_name()[0], str(relative), files))
    return found


def _as_written(path: str) -> str:
    """*path*'s absolute spelling; its part up to a ``..`` is the file
    system's, which alone can follow that: the folder before it can be a link,
    which POSIX follows first, while Windows takes ``link/..`` off by its text,
    as its ``realpath`` does, so this is the file that is opened on both."""
    parts = PurePath(path).parts
    after = len(parts) - parts[::-1].index("..") if ".." in parts else 0
    above = os.path.realpath(os.path.join(*parts[:after])) if after else ""
    return os.path.normcase(os.path.abspath(os.path.join(above, *parts[after:])))


def _is_spelt(path: str, given: str) -> bool:
    return _as_written(path) == _as_written(given)


def _is_entry(path: str, given: str) -> bool:
    """Whether *path* and *given* name one directory entry, its own link not
    followed: in any spelling (a linked folder, a ``..``, another letter
    case), but not another hard link."""
    (folder, name), (other, wanted) = os.path.split(path), os.path.split(given)
    if fold_name(name) != fold_name(wanted):
        return False
    folder, other = os.path.realpath(folder), os.path.realpath(other)
    if folder != other and (
        file_id(folder) is None or file_id(folder) != file_id(other)
    ):
        return False
    return name == wanted or on_disk_name(folder, name) == on_disk_name(other, wanted)


def _is_one_file(path: str, given: str) -> bool:
    """:func:`_is_entry` of what the two are links to, if they are: one
    physical file, not two hard links."""
    return _is_entry(os.path.realpath(path), os.path.realpath(given))


def _marker_of(directory: Path) -> str | None:
    """The name of the file in the model directory *directory* that shows its
    format; ``None`` for no directory."""
    if not os.path.isdir(directory):
        return None
    names = [marker.name for marker, _ in markers_of(model_directory_name(directory))]
    return next((n for n in names if os.path.isfile(directory / n)), None)


def _at_path(
    models: Sequence[_Listed], model_path: Path
) -> tuple[dict[int, _Place], bool]:
    """Which of *models* list the file at *model_path* and where, and whether
    only through a link to the file, from beside a card of its own; for a
    directory, its marker file, not a model file beside that in it."""
    marker = _marker_of(model_path)

    def places(model: _Listed) -> Iterator[_Place]:
        for name, file in model.files.items():
            listed = PurePosixPath(model.listed).parent / name
            if marker is None:
                yield _Place(file.path, listed)
            elif listed.name == marker:
                yield _Place(os.path.dirname(file.path), listed.parent)

    found: dict[int, _Place] = {}
    for is_same in (_is_spelt, _is_entry, _is_one_file):
        found = {
            index: place
            for index, model in enumerate(models)
            for place in places(model)
            if is_same(place.path, str(model_path))
        }
        if found:
            return found, is_same is _is_one_file
    return found, False


def _packaged_twice(
    found: Mapping[int, _Place], model_path: Path, project_dir: Path
) -> list[int]:
    """Of *found*, several models of one file on disk: the one listed by the
    path that *model_path* is in the project (without a ``src/`` first), else
    all in order, as nothing tells them apart: the end of a path, a file name
    above all, is no evidence."""
    root = PurePath(_as_written(str(project_dir)))
    inside = below_root(root, _as_written(str(model_path)), resolve=False)
    parts = tuple(on_disk_parts(*inside)) if inside else ()
    for named in (parts, parts[1:] if parts[:1] == ("src",) else ()):
        own = [index for index, place in found.items() if place.listed.parts == named]
        if own:
            return own
    return list(found)


def _of_bytes(
    models: Sequence[_Listed], sha256: str | None
) -> Iterator[tuple[int, _Place]]:
    """Which of *models* list a file of *sha256*, and where."""
    for index, model in enumerate(models):
        for name, file in model.files.items():
            if sha256 is not None and file.sha256 == sha256:
                yield (
                    index,
                    _Place(file.path, PurePosixPath(model.listed).parent / name),
                )


def _whole(
    models: Sequence[_Listed],
    same: Sequence[tuple[int, _Place]],
    given: Path,
    fmt: AiModelFormat,
) -> tuple[list[int], bool]:
    """Of *same*, the models with a file of the bytes of the file *given*, of
    *fmt*, those it is shown to be, and ``True``: it is no file of a model
    directory, and its weights in other files are the same; else all, and
    ``False``."""
    whole = [
        index
        for index, place in same
        if place.listed.parent == PurePosixPath(models[index].listed).parent
        and same_weights(given, Path(place.path), fmt)
    ]
    return list(dict.fromkeys(whole or [index for index, _ in same])), bool(whole)


def model_id_in_project(
    doc: DocumentModel,
    doc_uuid: str,
    project_dir: Path,
    registry: IdRegistry | None,
    model: tuple[Path, AiModelMetadata, Callable[[], str | None]],
) -> str | None:
    """The id the SBOM of the project at *project_dir* (*doc*, its files
    listed, under *doc_uuid*, made with *registry*) gives a model: *model* is
    its path, what was read of it and what reads its SHA-256. It is the model
    that lists that file or directory (of a file packaged at several places, the
    one its path in the project is, else the first, with one ``INFO:``), else,
    for a file, the only one that lists a file of the same bytes, whose weights
    in other files are the same too
    (:func:`~pitloom.assemble._model_weight_files.same_weights`), with one
    ``INFO:``: a copy or a hard link, as a link to the file, is beside a card of
    its own. ``None`` where none has its bytes or its name.

    The project's models are read as for its SBOM, whose run says what there
    is to say of them: only what is of the given one is said here.

    Raises:
        pitloom.messages.CodedFileNotFoundError: The file is no model of the
            project, and may be one of several there of its bytes, or one of
            its name (``input-not-found/project-model``): the fragment would
            say of that one what it found of this.
    """
    model_path, metadata, sha256 = model
    with unsaid_lines():
        doc.ai_models = scan_project_for_ai_models(
            project_dir, doc.project.files, scan_usage=False, usage_hint=lambda: False
        )
    models = _listed(doc, project_dir)
    at_path, linked = _at_path(models, model_path)
    found, said = list(at_path), PROJECT_MODEL_COPY_LINE if linked else None
    if len(found) > 1:
        found = _packaged_twice(at_path, model_path, project_dir)
        said = PROJECT_MODEL_SEVERAL_LINE if len(found) > 1 else said
        found = found[:1]  # one file on disk: what is found is of each
    is_one = bool(found)
    if models and not os.path.isdir(model_path) and (linked or not found):
        same = [(index, at_path[index]) for index in found]
        if not found:
            same, said = list(_of_bytes(models, sha256())), PROJECT_MODEL_COPY_LINE
        found, is_one = _whole(
            models, same, model_path, metadata.format_info.model_format
        )
    if is_one and len(found) == 1:
        if said:
            file = models[found[0]].listed
            emit(
                log,
                INPUT_NOT_FOUND_MODEL,
                logging.INFO,
                line=said,
                path=model_path,
                dir=project_dir,
                file=file,
            )
        with unsaid_lines():
            return project_model_ids(doc, doc_uuid, registry)[found[0]]
    name = metadata.resolve_name()[0]
    found = found or [i for i, listed in enumerate(models) if listed.name == name]
    if not found:
        return None
    raise CodedFileNotFoundError(
        INPUT_NOT_FOUND_MODEL,
        path=model_path,
        dir=project_dir,
        files=names_text(list({models[index].listed for index in found})),
    )
