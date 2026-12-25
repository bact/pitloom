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
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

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


def _paths_of(project_dir: Path, model: AiModelMetadata) -> Iterator[str]:
    """The path on disk of *model*'s own file or directory in *project_dir*,
    then of each file listed with it (a shard, another serialisation)."""
    own = os.path.join(project_dir, model.format_info.physical_path or "")
    yield own
    for member in model.member_files:
        yield os.path.join(os.path.dirname(own), member.name)


def _spelt(path: Path | str) -> str:
    return os.path.normcase(os.path.abspath(path))


def _index_of(
    doc: DocumentModel,
    project_dir: Path,
    model_path: Path,
    sha256: Callable[[], str | None],
) -> int | None:
    """Which of *doc*'s models the file at *model_path* is: the one with a
    file of that path, else of that identity (a link, another letter case),
    else with its own file of the same bytes (a copy outside the project);
    ``None``: none."""
    places = [list(_paths_of(project_dir, model)) for model in doc.ai_models]
    wanted = _spelt(model_path)
    for index, paths in enumerate(places):
        if wanted in map(_spelt, paths):
            return index
    identity = file_id(model_path)
    for index, paths in enumerate(places):
        if identity is not None and identity in map(file_id, paths):
            return index
    digests = {f.distribution_path: f.digest_sha256 for f in doc.project.files}
    own = [digests.get(m.format_info.file_path_relative or "") for m in doc.ai_models]
    digest = sha256() if any(own) else None
    return None if digest is None or digest not in own else own.index(digest)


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
    is to say of them: nothing is said here.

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
        index = _index_of(doc, project_dir, model_path, sha256)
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
