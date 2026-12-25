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
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path, PurePath, PurePosixPath
from typing import NamedTuple

from pitloom.assemble.spdx3._project_model_ids import project_model_ids
from pitloom.core.document import DocumentModel
from pitloom.core.file_identity import FileId, file_id, on_disk_name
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
    system's, which alone can follow that (the folder before it can be a
    link)."""
    parts = PurePath(path).parts
    after = len(parts) - parts[::-1].index("..") if ".." in parts else 0
    above = os.path.realpath(os.path.join(*parts[:after])) if after else ""
    return os.path.normcase(os.path.abspath(os.path.join(above, *parts[after:])))


def _entry(path: str) -> tuple[FileId | str, str]:
    """The directory entry *path* names, its own link not followed: one for
    each spelling of it (a linked folder, a ``..``, another letter case), and
    another for each hard link."""
    folder, name = os.path.split(path)
    folder = os.path.realpath(folder)
    return file_id(folder) or os.path.normcase(folder), on_disk_name(folder, name)


def _real_entry(path: str) -> tuple[FileId | str, str]:
    """:func:`_entry` of what *path* is a link to, itself for no link: the
    same for two paths of one physical file, not for its hard links."""
    return _entry(os.path.realpath(path))


def _marker_of(directory: Path) -> str | None:
    """The name of the file in the model directory *directory* that shows its
    format; ``None`` for no directory."""
    if not os.path.isdir(directory):
        return None
    names = [marker.name for marker, _ in markers_of(model_directory_name(directory))]
    return next((n for n in names if os.path.isfile(directory / n)), None)


def _at_path(models: Sequence[_Listed], model_path: Path) -> dict[int, str]:
    """Which of *models* list the file at *model_path*, by its path or as the
    same file on disk (a link), and the path of each there; for a directory,
    its marker file, not a model file beside that in it."""
    marker = _marker_of(model_path)

    def places(listed: _Listed) -> list[str]:
        files = listed.files.items()
        if marker is None:
            return [file.path for _, file in files]
        markers = [f.path for n, f in files if PurePosixPath(n).name == marker]
        return [os.path.dirname(path) for path in markers]

    for key in (_as_written, _entry, _real_entry, file_id):
        place = key(str(model_path))
        found = {
            index: path
            for index, listed in enumerate(models)
            for path in places(listed)
            if place is not None and key(path) == place
        }
        if found:
            return found
    return {}


def _packaged_twice(
    models: Sequence[_Listed],
    found: Mapping[int, str],
    model_path: Path,
    project_dir: Path,
) -> list[int]:
    """Of *found*, several models at one place on disk: those of the longest
    listed path that *model_path* ends in, taken from *project_dir* (a folder
    above that says nothing), else all in order, as nothing tells them apart.
    ``[]`` for several places: hard links, each a file of its own."""
    if len(set(map(_real_entry, found.values()))) > 1:
        return []
    root = PurePath(_as_written(str(project_dir)))
    inside = below_root(root, _as_written(str(model_path)), resolve=False)
    parts = on_disk_parts(*inside) if inside else []

    def shared(index: int) -> int:
        ending = list(PurePosixPath(models[index].listed).parts)
        return len(ending) if parts[-len(ending) :] == ending else 0

    most = max(map(shared, found))
    return [index for index in found if shared(index) == most]


def _of_bytes(models: Sequence[_Listed], sha256: str | None) -> list[int]:
    """Which of *models* list a file of *sha256*."""
    return [
        index
        for index, listed in enumerate(models)
        if sha256 is not None and sha256 in [f.sha256 for f in listed.files.values()]
    ]


def model_id_in_project(
    doc: DocumentModel,
    doc_uuid: str,
    project_dir: Path,
    registry: IdRegistry | None,
    model: tuple[Path, str, Callable[[], str | None]],
) -> str | None:
    """The id the SBOM of the project at *project_dir* (*doc*, its files
    listed, under *doc_uuid*, made with *registry*) gives a model: *model* is
    its path, its name and what reads its SHA-256. It is the model that lists
    that file or directory (of a file packaged at several places, the one its
    path in the project names, else the first, with one ``INFO:``), else, for a
    file, the only one that lists a file of the same bytes, with one ``INFO:``.
    ``None`` where none has its bytes or its name.

    The project's models are read as for its SBOM, whose run says what there
    is to say of them: only what is of the given one is said here.

    Raises:
        pitloom.messages.CodedFileNotFoundError: The file is no model of the
            project, and may be one of several there of its bytes, or one of
            its name (``input-not-found/project-model``): the fragment would
            say of that one what it found of this.
    """
    model_path, name, sha256 = model
    with unsaid_lines():
        doc.ai_models = scan_project_for_ai_models(
            project_dir, doc.project.files, scan_usage=False, usage_hint=lambda: False
        )
    models = _listed(doc, project_dir)
    at_path = _at_path(models, model_path)
    found, said = list(at_path), None
    if len(found) > 1 and (
        packaged := _packaged_twice(models, at_path, model_path, project_dir)
    ):
        said = PROJECT_MODEL_SEVERAL_LINE if len(packaged) > 1 else None
        found = packaged[:1]  # one file on disk: what is found is of each
    if models and not found and not model_path.is_dir():
        found = _of_bytes(models, sha256())
        said = PROJECT_MODEL_COPY_LINE
    if len(found) == 1:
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
    found = found or [i for i, listed in enumerate(models) if listed.name == name]
    if not found:
        return None
    raise CodedFileNotFoundError(
        INPUT_NOT_FOUND_MODEL,
        path=model_path,
        dir=project_dir,
        files=names_text(list({models[index].listed for index in found})),
    )
