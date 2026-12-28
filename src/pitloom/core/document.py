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

import os
from dataclasses import dataclass, field
from pathlib import PurePath
from typing import TypedDict

from packaging.utils import canonicalize_name

from pitloom.core.acquisition import Acquisition, ArchiveFile
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.creation import CreationMetadata
from pitloom.core.file_identity import on_disk_name
from pitloom.core.git_state import GitState
from pitloom.core.models import archive_base_name, compute_doc_uuid
from pitloom.core.path_below import nfc
from pitloom.core.phantom_dependency import PhantomDependency
from pitloom.core.placeholder_words import is_placeholder_word
from pitloom.core.project import FilesOrigin, ProjectMetadata

#: The name of a project whose archive states none: a placeholder.
UNKNOWN_NAME = "unknown"


def stated_name(value: object) -> str | None:
    """*value*, a ``Name`` header or ``[project].name`` as read, stripped,
    when it names a project; ``None`` when it is not text, is blank or is
    a placeholder word (:func:`placeholder_name`)."""
    name = value.strip() if isinstance(value, str) else ""
    return name if name and not placeholder_name(name) else None


def placeholder_name(value: object) -> bool:
    """Whether *value*, read as :func:`stated_name` reads it, is a
    placeholder word of a name, the exact ``UNKNOWN`` legacy setuptools
    writes for a missing one
    (:func:`~pitloom.core.placeholder_words.is_placeholder_word`): stated,
    but no name (an absent or blank one is not stated)."""
    return is_placeholder_word("name", value)


def name_known(metadata: ProjectMetadata) -> bool:
    """Whether *metadata* names the project: ``False`` for the placeholder
    :data:`UNKNOWN_NAME` an archive reader leaves where no ``Name`` header
    or ``[project].name`` states one (only ``provenance`` tells it from a
    project of that name), and for a name :func:`stated_name` refuses. Any
    other name is one, whoever built *metadata*."""
    if stated_name(metadata.name) is None:
        return False
    return metadata.name != UNKNOWN_NAME or "name" in metadata.provenance


def document_name(name: str) -> str:
    """The name a project stated as *name* is known by in its document and
    the files named after it: the stand-in :data:`UNKNOWN_NAME` for the
    placeholder ``UNKNOWN`` (:func:`placeholder_name`), else *name*."""
    return UNKNOWN_NAME if placeholder_name(name) else name


def name_as_stated(metadata: ProjectMetadata) -> ProjectMetadata:
    """*metadata* with a name stated as the placeholder ``UNKNOWN``
    (:func:`placeholder_name`) read as no name: a copy named the stand-in
    :data:`UNKNOWN_NAME`, with no ``name`` provenance, as an archive reader
    leaves a name it does not read (:func:`name_known` is ``False``);
    otherwise *metadata* itself. *metadata* is never changed."""
    if not placeholder_name(metadata.name):
        return metadata
    provenance = dict(metadata.provenance)
    provenance.pop("name", None)
    return metadata.replace_with_fresh_containers(
        name=document_name(metadata.name), provenance=provenance
    )


def placeholder_identity(name: object, package_url: object) -> bool:
    """Whether a document's root package, named *name* with the PURL
    *package_url*, has the placeholder identity of an archive that states
    no name, read from the document alone: no PURL, and a name
    :func:`stated_name` refuses or :data:`UNKNOWN_NAME` (as PEP 503 compares
    it, the key a registry files it under). A document whose
    ``identity_known`` is off writes its main package so
    (:func:`~pitloom.assemble.spdx3._document_main_package.build_main_package`
    writes it no PURL); a PURL is a known identity whatever the name's
    spelling (a project that names itself ``unknown`` or ``UNKNOWN`` and
    states a version has one)."""
    if package_url:
        return False
    stated = stated_name(name)
    return stated is None or canonicalize_name(stated) == UNKNOWN_NAME


class ArchiveIdentity(TypedDict):
    """The :class:`DocumentModel` fields that say whether an archive's name
    was read (:func:`archive_identity`)."""

    identity_known: bool
    identity_seed: str | None


def archive_identity(known: bool, archive_path: PurePath | str) -> ArchiveIdentity:
    """``identity_known`` and ``identity_seed`` for a document of the wheel
    or sdist at *archive_path*, *known* saying whether its metadata named
    it: every route that builds one, or computes its id, passes them on, so
    each treats a placeholder name alike.

    An archive whose name was not read is not looked up in an ID registry,
    and its base file name seeds the document UUID (see
    :func:`~pitloom.core.models.archive_base_name`), spelt as its directory
    lists it (:func:`~pitloom.core.file_identity.on_disk_name`): a name
    typed in another letter case on a case-insensitive file system seeds
    the same id.
    """
    if known:
        return {"identity_known": True, "identity_seed": None}
    text = os.fspath(archive_path)
    listed = on_disk_name(os.path.dirname(text) or os.curdir, os.path.basename(text))
    seed = nfc(archive_base_name(listed))  # a disk name: one form on every OS
    return {"identity_known": False, "identity_seed": seed}


def project_identity(
    metadata: ProjectMetadata, target: PurePath | str
) -> ArchiveIdentity:
    """:func:`archive_identity` for a document of the project at *target*,
    read as *metadata*: an sdist (a file) that states no name
    (:func:`name_known`) is a placeholder; a directory is known by the
    name read, unless it is the placeholder ``UNKNOWN``
    (:func:`placeholder_name`), and is never seeded with its own name: that
    is where it was checked out, not the project's. So two unrelated
    directory projects stated as ``UNKNOWN`` at one version and file set
    share one document namespace.

    Every route reaches it through :func:`project_document_fields`, so the
    one that builds the project's SBOM and those that only compute its
    document id seed one id."""
    if os.path.isfile(target):
        return archive_identity(name_known(metadata), target)
    return {
        "identity_known": not placeholder_name(metadata.name),
        "identity_seed": None,
    }


class ProjectDocumentFields(ArchiveIdentity):
    """The :class:`DocumentModel` fields a project's metadata and target
    decide (:func:`project_document_fields`)."""

    project: ProjectMetadata


def project_document_fields(
    metadata: ProjectMetadata, target: PurePath | str
) -> ProjectDocumentFields:
    """``project``, ``identity_known`` and ``identity_seed`` of the
    :class:`DocumentModel` of the project at *target*, read as *metadata*
    on any route (CLI, library, Hatchling hook, document id): its name as
    stated (:func:`name_as_stated`) and its identity
    (:func:`project_identity`), both read from the name itself, so no
    route can apply one without the other."""
    return {
        "project": name_as_stated(metadata),
        **project_identity(metadata, target),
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
        archive_file: The local archive described (see
            :class:`~pitloom.core.acquisition.ArchiveFile`); ``None`` for a
            download, for any other target and for an SBOM to embed, as the
            embed changes the file.
        git_state: What the Git address given resolved to (see
            :class:`~pitloom.core.git_state.GitState`); ``None`` for any
            other target.
    """

    project: ProjectMetadata
    creation_metadata: CreationMetadata = field(default_factory=CreationMetadata)
    ai_models: list[AiModelMetadata] = field(default_factory=list)
    phantom_dependencies: list[PhantomDependency] = field(default_factory=list)
    identity_known: bool = True
    identity_seed: str | None = None
    files_origin: FilesOrigin = FilesOrigin()
    acquisition: Acquisition | None = None
    archive_file: ArchiveFile | None = None
    git_state: GitState | None = None


def document_uuid(doc: DocumentModel, merkle_root: str | None = None) -> str:
    """The UUID of *doc*'s SPDX document
    (:func:`~pitloom.core.models.compute_doc_uuid`), *merkle_root* that of
    its main package's files: the one derivation for the route that builds
    the document and those that only compute its id."""
    metadata = doc.project
    return compute_doc_uuid(
        name=metadata.name,
        version=metadata.version or "unknown",
        dependencies=metadata.dependencies,
        merkle_root=merkle_root,
        locked_dependencies=metadata.locked_dependencies,
        locked_dependencies_seed=metadata.locked_dependencies_seed(),
        identity_seed=doc.identity_seed,
        unseen_seed=metadata.unseen_payload.seed(),
    )
