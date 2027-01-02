# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a wheel embed takes from its project directory onto the wheel's own
metadata: the rescan's per-file extras, its licence files' statements and the
authors.

See also: :mod:`pitloom._embed_build_sbom` (the Build SBOM that calls
these, importing them under private aliases).
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Iterable
from pathlib import Path

from packaging.utils import canonicalize_name

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.file_hash import sha256_digest
from pitloom.core.internal_error import reraise_internal
from pitloom.core.license_text_ref import same_words
from pitloom.core.model_media_type import registered_media_type
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.project import (
    ProjectFile,
    ProjectMetadata,
    project_relative_or_fallback,
)
from pitloom.core.stated_licence import joined_tried
from pitloom.extract._license import apply_in_package_license
from pitloom.extract._license_detect import (
    license_candidates_from_members,
    read_license_sources,
)
from pitloom.extract._license_root_read import is_project_file
from pitloom.extract._license_unread import is_unread_name
from pitloom.extract.authors import warn_project_authors_unread
from pitloom.extract.project import read_project
from pitloom.extract.project._pyproject_license import unread_license_file
from pitloom.messages import emit
from pitloom.messages.files import warn_file_unreadable
from pitloom.messages.metadata import METADATA_CONFLICT

__all__ = [
    "add_project_licences",
    "adopt_project_authors",
    "mark_other_bytes",
    "merge_file_extras",
]

log = logging.getLogger(__name__)


def merge_file_extras(
    wheel_files: list[ProjectFile], project_files: list[ProjectFile]
) -> list[ProjectFile]:
    """Layer re-scanned content-type/header data onto the wheel's own files.

    ``wheel_files`` (from :func:`pitloom.extract.wheel.read_wheel`) is the
    source of truth for what the already-built wheel actually contains --
    excluding the wheel's own ``.dist-info`` but including any
    build-hook-injected files that never existed in ``project_dir`` -- so it
    is kept intact, including its hashes computed from the wheel's own bytes.
    ``project_files`` (from :func:`~pitloom.core.models.get_wheel_files`)
    only supplies the content-type/file-header extras it computed by
    re-scanning the sources, adopted for files present in both lists.
    """
    extras_by_path = {f.distribution_path: f for f in project_files}
    merged: list[ProjectFile] = []
    for wheel_file in wheel_files:
        extra = extras_by_path.get(wheel_file.distribution_path)
        if extra is None:
            merged.append(wheel_file)
            continue
        merged.append(
            dataclasses.replace(
                wheel_file,
                copyright_text=extra.copyright_text,
                copyright_source=extra.copyright_source,
                file_contributors=extra.file_contributors,
                file_type=extra.file_type,
                spdx_license_identifier=extra.spdx_license_identifier,
                content_type=extra.content_type,
                content_type_method=extra.content_type_method,
                content_type_source=extra.content_type_source,
            )
        )
    return merged


def mark_other_bytes(
    ai_models: Iterable[AiModelMetadata],
    project_files: Iterable[ProjectFile],
    wheel_files: Iterable[ProjectFile],
    project_dir: Path,
) -> None:
    """Mark each of *ai_models*, read from *project_dir*, whose own file in
    the wheel holds other bytes
    (:attr:`~pitloom.core.ai_metadata.AiModelFormatInfo.other_bytes`): a
    build that replaced it, or a Git LFS pointer it shipped. Only a model
    with a registered media type, which alone asks, is hashed; one that
    cannot be read counts as other, with one ``WARNING:`` unless it is gone."""
    sources = {f.distribution_path: f.physical_path for f in project_files}
    shipped = {f.distribution_path: f.digest_sha256 for f in wheel_files}
    for model in ai_models:
        info = model.format_info
        path = info.file_path_relative
        if registered_media_type(info) is None or path not in sources:
            continue
        try:
            digest = sha256_digest(project_dir / sources[path]).hex()
        except OSError as exc:
            if not is_missing_errno(exc):
                shown = project_relative_or_fallback(sources[path], path)
                warn_file_unreadable(log, exc, file=shown, use="for the model hash")
            digest = ""
        info.other_bytes = shipped.get(path) != digest


def add_project_licences(metadata: ProjectMetadata, project_dir: Path) -> None:
    """Add what the licence files of *project_dir* say to *metadata*, the
    wheel's, by the one rule of every project reader
    (:func:`~pitloom.extract._license.apply_in_package_license`): beside
    the licence the wheel's ``METADATA`` states they are statements of
    their own; where it states none, or a placeholder, the first that
    declares a licence is the declared one. One whose text a file of the wheel
    has is that file, not another statement. An sdist *project_dir* gives
    none, though ``loom project`` on that sdist reads its licence files.
    """
    if project_dir.is_dir():
        found = read_license_sources(project_dir)
        candidates = license_candidates_from_members(found.members, project=project_dir)
        # a file that the wheel holds too is one with it
        held = {
            same_words(str(one.text))
            for one in metadata.stated_licences
            if one.is_file and is_project_file(one)
        }
        apart = [
            one
            for one in candidates
            if one.origin.ref.location or same_words(one.value) not in held
        ]
        apply_in_package_license(metadata, apart, project_dir, found.tried)


def adopt_project_authors(
    metadata: ProjectMetadata, project_dir: Path, *, quiet: bool = False
) -> bool:
    """Take *metadata*'s authors from *project_dir* when it declares them;
    whether it did.

    Wheel ``METADATA`` lists the authors with an address before the others
    (see :func:`~pitloom.extract.authors.author_pairs`)
    and a poetry-core wheel only the first one; the project's own metadata
    has every author in declared order, as ``loom project`` reads it. The
    embed's one used read of the project, so it warns unless *quiet* (a
    batch's later wheels). A licence file the project names that is outside
    it, over the size cap or not to be opened, or is a Git LFS pointer, is noted
    in *metadata* whatever is taken.
    """
    try:
        project, _, _ = read_project(
            project_dir,
            include_locked_dependencies=False,
            include_installed_metadata=False,
            include_license_files=False,
            quiet=quiet,
            read_config=False,
            version_used=False,
        )
    except (OSError, ValueError) as exc:
        reraise_internal(exc)
        if not quiet:
            warn_project_authors_unread(project_dir, exc)
        metadata.licence_files_tried = joined_tried(
            metadata.licence_files_tried, unread_license_file(project_dir)
        )
        return False
    # a licence file the project names and this read could not read
    metadata.licence_files_tried = joined_tried(
        metadata.licence_files_tried, project.licence_files_tried
    )
    named = project.license_table_file
    if is_unread_name(named):
        metadata.license_table_file = named
    source = project.provenance.get("authors")
    if source is None:
        return False
    if canonicalize_name(project.name) != canonicalize_name(metadata.name):
        emit(
            log,
            METADATA_CONFLICT,
            logging.WARNING,
            dir=project_dir,
            project_value=project.name,
            wheel_value=metadata.name,
        )
        return False
    metadata.authors = list(project.authors)
    metadata.provenance["authors"] = source
    # The authors are the project's, so what its files disagree on in them
    # is recorded with them; its other fields are the wheel's.
    if "authors" in project.field_conflicts:
        metadata.field_conflicts["authors"] = project.field_conflicts["authors"]
    return True
