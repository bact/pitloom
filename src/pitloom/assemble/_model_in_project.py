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

import os
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import NamedTuple, TypeAlias

from pitloom.assemble._model_local import model_file_sha256
from pitloom.assemble.spdx3._project_model_ids import project_model_ids
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.file_identity import file_id
from pitloom.extract.scanner_project import scan_project_for_ai_models
from pitloom.id_registry import IdRegistry
from pitloom.logging_config import unsaid_lines
from pitloom.messages import CodedFileNotFoundError
from pitloom.messages.targets import INPUT_NOT_FOUND_MODEL

__all__ = ["model_id_in_project"]

_Test: TypeAlias = "Callable[[_Listed], bool]"


class _Listed(NamedTuple):
    """A model of the project as its files are listed: its *name*, the
    *folder* its file or directory is in, that *own* one's name there, and
    the SHA-256 (``None``: not measured) of each of its files, by path from
    *folder*; *listed* is the path the project lists it by, which differs
    where a build backend follows a linked folder."""

    name: str
    folder: str
    own: str
    files: Mapping[str, str | None]
    listed: str

    def paths(self) -> list[str]:
        """Each file of the model, and its directory if it is one."""
        return [os.path.join(self.folder, name) for name in (self.own, *self.files)]

    def folders(self) -> list[str]:
        """The directories that hold a file of the model: each is one a model
        directory given can be (a serialisation, or one that holds a model
        file the project's SBOM lists by itself)."""
        parents = {
            str(parent) for name in self.files for parent in PurePosixPath(name).parents
        }
        return [
            os.path.join(self.folder, *PurePosixPath(parent).parts)
            for parent in sorted(parents)
        ]


def _listed(doc: DocumentModel, project_dir: Path) -> list[_Listed]:
    digests = {f.distribution_path: f.digest_sha256 for f in doc.project.files}
    found = []
    for model in doc.ai_models:
        info = model.format_info
        folder, own = os.path.split(os.path.join(project_dir, info.physical_path or ""))
        files = {member.name: member.sha256 for member in model.member_files}
        relative = info.file_path_relative or ""
        if relative in digests:
            files[own] = digests[relative]
        listed = os.path.join(project_dir, relative)
        found.append(_Listed(model.resolve_name()[0], folder, own, files, listed))
    return found


def _as_written(path: Path | str) -> str | None:
    """*path*'s absolute spelling; ``None`` with a ``..``, which only the
    file system can follow (the folder before it can be a link)."""
    if ".." in Path(path).parts:
        return None
    return os.path.normcase(os.path.abspath(path))


def _in_real_folder(path: Path | str) -> str:
    """*path* with the links of its folder followed, not its own."""
    folder, name = os.path.split(os.path.abspath(path))
    if ".." in Path(path).parts:
        folder, name = os.path.split(path)
    return os.path.normcase(os.path.join(os.path.realpath(folder), name))


def _is_copy(model_path: Path, digest: str | None, listed: _Listed) -> bool:
    """Whether the file (of *digest*) or directory at *model_path* holds the
    bytes of a file, or of all the files of a directory, of *listed*."""
    if not os.path.isdir(model_path):
        return digest is not None and digest in listed.files.values()
    trees: dict[str, dict[str, str | None]] = {}
    for name, sha256 in listed.files.items():
        top, _, rest = name.partition("/")
        if rest:
            trees.setdefault(top, {})[rest] = sha256
    return any(
        all(
            sha256 is not None and model_file_sha256(model_path / name) == sha256
            for name, sha256 in tree.items()
        )
        for tree in trees.values()
    )


def _named(models: Sequence[_Listed], name: str, test: _Test) -> list[int]:
    """The *models* that pass *test*: those of the *name*, else all."""
    found = [index for index, listed in enumerate(models) if test(listed)]
    return [index for index in found if models[index].name == name] or found


def _index_of(
    models: Sequence[_Listed],
    model_path: Path,
    name: str,
    sha256: Callable[[], str | None],
) -> int | None:
    """Which of *models* the file or directory at *model_path* is: the one
    with a file of that path, else of that identity (a link, another letter
    case), else with a file in that directory, else with the same bytes (a
    copy outside the project). Where several are, the one of the *name*, then
    the one listed by that path, then the first: they are one file on disk.
    ``None``: none, or a copy of several, which is not said to be of one."""

    def same(
        key: Callable[[str], object], paths: Callable[[_Listed], list[str]]
    ) -> _Test:
        def test(listed: _Listed) -> bool:
            wanted = key(str(model_path))
            return wanted is not None and wanted in map(key, paths(listed))

        return test

    tests = [
        same(key, paths)
        for paths in (_Listed.paths, _Listed.folders)
        for key in (_as_written, _in_real_folder, file_id)
    ]
    for test in tests:
        found = _named(models, name, test)
        if found:
            wanted = _as_written(model_path)
            listed_so = [i for i in found if _as_written(models[i].listed) == wanted]
            return (listed_so or found)[0]
    copied = _named(models, name, lambda m: _is_copy(model_path, sha256(), m))
    return copied[0] if len(copied) == 1 else None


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
    is to say of them: nothing is written to stderr here.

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
        index = _index_of(_listed(doc, project_dir), model_path, name, sha256)
        if index is not None:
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
