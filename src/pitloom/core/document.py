# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Format-neutral document model for assembled SBOM content.

``DocumentModel`` is the format-neutral internal document model that decouples
metadata extraction from output serialisation. It holds all captured information
so that any serialiser can use what it needs without touching the extractors.

Architecture::

    Extractors -> DocumentModel -> Serialisers / Assemblers
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePath
from typing import TypedDict

from pitloom.core.acquisition import Acquisition
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.creation import CreationMetadata
from pitloom.core.models import archive_base_name
from pitloom.core.project import FilesOrigin, PhantomDependency, ProjectMetadata


class ArchiveIdentity(TypedDict):
    """The :class:`DocumentModel` fields that say whether an archive's name
    was read (:func:`archive_identity`)."""

    identity_known: bool
    identity_seed: str | None


def archive_identity(known: bool, archive_path: PurePath | str) -> ArchiveIdentity:
    """``identity_known`` and ``identity_seed`` for a document of the wheel
    or sdist at *archive_path*, *known* saying whether its metadata named
    it: every route that builds one passes them on, so each treats a
    placeholder name alike.

    An archive whose name was not read is not looked up in an ID registry,
    and its base file name seeds the document UUID (see
    :func:`~pitloom.core.models.archive_base_name`).
    """
    return {
        "identity_known": known,
        "identity_seed": None if known else archive_base_name(archive_path),
    }


@dataclass
class DocumentModel:
    """Format-neutral assembled document ready for serialisation.

    Holds everything that *could* appear in any output format. Serialisers
    pick the fields they understand and ignore the rest.

    Attributes:
        project: Project metadata, from whichever source resolved it.
        creation_metadata: Creator and timestamp metadata for the SBOM document.
        ai_models: AI model metadata, one entry per model file processed.
            Assembly keeps this order; pass the scanner's (sorted) list for
            deterministic output.
        phantom_dependencies: Bundled binary dependencies discovered inside
            distribution archives.
        identity_known: ``False`` when the project's name is a placeholder
            (the source did not carry one), so the main package is neither
            looked up in nor harvested into an ID registry.
        identity_seed: ``None``, or a string folded into the document UUID
            (:func:`~pitloom.core.models.compute_doc_uuid`): for a wheel or
            sdist of unknown identity, its base file name
            (:func:`archive_identity`).
        files_origin: How the file list was produced (see
            :class:`~pitloom.core.project.FilesOrigin`).
        acquisition: How the archive described was downloaded (see
            :class:`~pitloom.core.acquisition.Acquisition`); ``None`` for a
            local target.
    """

    project: ProjectMetadata
    creation_metadata: CreationMetadata = field(default_factory=CreationMetadata)
    ai_models: list[AiModelMetadata] = field(default_factory=list)
    phantom_dependencies: list[PhantomDependency] = field(default_factory=list)
    identity_known: bool = True
    identity_seed: str | None = None
    files_origin: FilesOrigin = FilesOrigin()
    acquisition: Acquisition | None = None
