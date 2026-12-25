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

import functools
import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import NamedTuple, TypeAlias

from pitloom.assemble._model_local import model_file_sha256
from pitloom.assemble.spdx3._project_model_ids import project_model_ids
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.file_identity import file_id
from pitloom.extract._model_directory_disk import model_directory_name
from pitloom.extract.ai_model.directory_formats import markers_of
from pitloom.extract.scanner_project import scan_project_for_ai_models
from pitloom.id_registry import IdRegistry
from pitloom.logging_config import unsaid_lines
from pitloom.messages import CodedFileNotFoundError
from pitloom.messages.targets import INPUT_NOT_FOUND_MODEL

__all__ = ["model_id_in_project"]

_Test: TypeAlias = "Callable[[_Listed], bool]"


class _File(NamedTuple):
    """A file of a model of the project: its *path* on disk and its SHA-256
    (``None``: not measured)."""

    path: str
    sha256: str | None


class _Listed(NamedTuple):
    """A model of the project as the project's files list it: its *name*, the
    path it is *listed* by (its place on disk can be another: a linked folder,
    a file taken in from elsewhere) and its *files*, by path from the folder
    its own file or directory is in."""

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
        listed = os.path.join(project_dir, *relative.parts)
        found.append(_Listed(model.resolve_name()[0], listed, files))
    return found


def _as_written(path: str) -> str | None:
    """*path*'s absolute spelling; ``None`` with a ``..``, which only the
    file system can follow (the folder before it can be a link)."""
    if ".." in Path(path).parts:
        return None
    return os.path.normcase(os.path.abspath(path))


def _in_real_folder(path: str) -> str:
    """*path* with the links of its folder followed, not its own."""
    folder, name = os.path.split(path)
    return os.path.normcase(os.path.join(os.path.realpath(folder), name))


def _marker_of(directory: Path) -> str | None:
    """The name of the file in the model directory *directory* that shows its
    format; ``None`` for no directory."""
    if not os.path.isdir(directory):
        return None
    names = [marker.name for marker, _ in markers_of(model_directory_name(directory))]
    return next((n for n in names if os.path.isfile(directory / n)), None)


def _is_copy(
    listed: _Listed, marker: str, sha256_of: Callable[[str], str | None]
) -> bool:
    """Whether a directory with the file *marker*, whose files *sha256_of*
    reads (``None``: not there), holds the bytes of each file of one of
    *listed*."""
    folders = [
        name.removesuffix(marker) for name in listed.files if _base(name) == marker
    ]
    return any(
        all(
            file.sha256 is not None
            and sha256_of(name.removeprefix(folder)) == file.sha256
            for name, file in listed.files.items()
            if name.startswith(folder)
        )
        for folder in folders
    )


def _base(name: str) -> str:
    return PurePosixPath(name).name


def _named(models: Sequence[_Listed], name: str, test: _Test) -> list[int]:
    """The *models* that pass *test*: those of the *name*, else all."""
    found = [index for index, listed in enumerate(models) if test(listed)]
    return [index for index in found if models[index].name == name] or found


def _index_of(
    models: Sequence[_Listed],
    project_files: Iterable[str],
    model_path: Path,
    name: str,
    sha256: Callable[[], str | None],
) -> int | None:
    """Which of *models* the file or directory at *model_path* is: the one
    with a file of that path, else of that identity (a link, another letter
    case), else, for one that is none of the *project_files*, with the same
    bytes (a copy). A directory
    is the model that lists its marker file, not one of a model file beside
    that in it. Where several are, the one of the *name*, then the one listed
    by that path, then the first: they are one file on disk. ``None``: none,
    or a copy of several, which is not said to be of one."""
    marker = _marker_of(model_path)

    def places(listed: _Listed) -> list[str]:
        if marker is None:
            return [file.path for file in listed.files.values()]
        markers = [f.path for n, f in listed.files.items() if _base(n) == marker]
        return [os.path.dirname(path) for path in markers]

    def there(key: Callable[[str], object]) -> _Test:
        place = key(str(model_path))
        return lambda listed: place is not None and place in map(key, places(listed))

    for key in (_as_written, _in_real_folder, file_id):
        found = _named(models, name, there(key))
        if found:
            spelt = _as_written(str(model_path))
            listed_so = [i for i in found if _as_written(models[i].listed) == spelt]
            return (listed_so or found)[0]

    itself = _in_real_folder(str(model_path / (marker or "")))
    if itself in map(_in_real_folder, project_files):
        return None  # the project's SBOM lists it, under no model

    @functools.cache
    def inner(file: str) -> str | None:
        path = model_path / file
        return model_file_sha256(path) if os.path.isfile(path) else None

    def copied(listed: _Listed) -> bool:
        if marker is not None:
            return _is_copy(listed, marker, inner)
        digest = sha256()
        return digest is not None and digest in [
            f.sha256 for f in listed.files.values()
        ]

    found = _named(models, name, copied)
    return found[0] if len(found) == 1 else None


def _same_named(models: Sequence[AiModelMetadata], name: str) -> AiModelMetadata | None:
    return next((m for m in models if m.resolve_name()[0] == name), None)


def model_id_in_project(
    doc: DocumentModel,
    doc_uuid: str,
    project_dir: Path,
    registry: IdRegistry | None,
    model: tuple[Path, str, Callable[[], str | None]],
) -> str | None:
    """The id the SBOM of the project at *project_dir* (*doc*, its files
    listed, under *doc_uuid*, made with *registry*) gives a model: *model* is
    its path, its name and what reads its SHA-256. ``None`` for a file that is
    no model of the project, none of which has its name.

    The project's models are read as for its SBOM, whose run says what there
    is to say of them: only what cannot be read of the given one is said here.

    Raises:
        pitloom.messages.CodedFileNotFoundError: The file is no model of the
            project, and another model there has its name
            (``input-not-found/project-model``): the fragment would say what
            it found of that one.
    """
    model_path, name, sha256 = model
    with unsaid_lines():
        doc.ai_models = scan_project_for_ai_models(
            project_dir, doc.project.files, scan_usage=False, usage_hint=lambda: False
        )
    # Said: the given file could not be read.
    paths = [os.path.join(project_dir, f.physical_path) for f in doc.project.files]
    index = _index_of(_listed(doc, project_dir), paths, model_path, name, sha256)
    if index is not None:
        with unsaid_lines():
            return project_model_ids(doc, doc_uuid, registry)[index]
    namesake = _same_named(doc.ai_models, name)
    if namesake is None:
        return None
    info = namesake.format_info
    raise CodedFileNotFoundError(
        INPUT_NOT_FOUND_MODEL,
        path=model_path,
        dir=project_dir,
        file=info.physical_path or info.file_path_relative or name,
    )
