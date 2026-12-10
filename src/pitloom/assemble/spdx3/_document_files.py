# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""SPDX 3 file-element assembly for :mod:`pitloom.assemble.spdx3.document`.

See also: :mod:`pitloom.assemble.spdx3.document`, the public entry point
that re-exports :func:`_add_package_files`;
:mod:`pitloom.assemble.spdx3._document_file_hits` (registry hits).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version
from pathlib import Path
from typing import cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._document_file_hits import FileHits
from pitloom.assemble.spdx3.deps_license import build_file_declared_license
from pitloom.assemble.spdx3.provenance import ProvenanceEncoder, emit_provenance
from pitloom.core.document import DocumentModel
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.file_hash import HexDigests
from pitloom.core.lfs_pointer import LfsPointer, pointer_entry
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.core.path_below import nfc
from pitloom.core.project import ProjectFile, project_relative_or_fallback
from pitloom.core.provenance import (
    ProvenanceConfig,
    provenance_segment,
    provenance_source,
)
from pitloom.export.spdx3_json import (
    Spdx3JsonExporter,
    file_hashes,
    lfs_pointer_hashes,
    require_spdx_id,
)
from pitloom.extract._license import warn_unless_expression
from pitloom.extract._license_entries import file_origin, stated_licence_entry

# SPDX 2.x FileType -> SPDX 3 SoftwarePurpose: only the categories with a
# clean, identity-shaped equivalent. BINARY/AUDIO/IMAGE/TEXT/VIDEO
# (media-kind categories) and anything unrecognised have no
# SoftwarePurpose equivalent -- SPDX 3's own spec is explicit that
# SoftwarePurpose is "intrinsic to how the Element is being used rather
# than the content of the Element", a genuinely different axis from a
# file's content/media kind. Never derive a mapping from `contentType`
# for these -- see working-docs/implementation/file-headers.md.
_FILE_TYPE_TO_SOFTWARE_PURPOSE: dict[str, str] = {
    "SOURCE": spdx3.software_SoftwarePurpose.source,
    "ARCHIVE": spdx3.software_SoftwarePurpose.archive,
    "APPLICATION": spdx3.software_SoftwarePurpose.application,
    "DOCUMENTATION": spdx3.software_SoftwarePurpose.documentation,
    "OTHER": spdx3.software_SoftwarePurpose.other,
    "SPDX": spdx3.software_SoftwarePurpose.bom,
}

#: The header tag a file states its own licence with, and the location of
#: that claim.
_LICENSE_TAG = "SPDX-License-Identifier"


def _stand_in_pointer(package_file: ProjectFile) -> LfsPointer | None:
    """The Git LFS pointer of a checkout's *package_file*, recorded by its
    ``oid`` (no SHA-512 read), else ``None``: an archive's pointer keeps
    its own digests (:func:`~pitloom.core.file_hash.digest_fields`)."""
    if package_file.digest_sha512 is not None:
        return None
    return package_file.lfs_pointer


def _verified_using(package_file: ProjectFile) -> list[spdx3.Hash]:
    """*package_file*'s ``verifiedUsing``: the pointer's ``oid`` when it
    stands in for the content, else the digests read."""
    pointer = _stand_in_pointer(package_file)
    if pointer is not None:
        return lfs_pointer_hashes(pointer)
    # Optional only for get_wheel_files(skip_merkle_root=True)
    # (_embed_build_sbom.py's project-file metadata); a document's
    # files are always hashed.
    return file_hashes(cast(HexDigests, package_file.hex_digests()))


@lru_cache(maxsize=1)
def _magika_version() -> str:
    """Best-effort ``magika`` package version for the ``detected``-role
    provenance ``Tool:`` segment. Falls back to ``"unknown"`` if the
    version can't be resolved -- shouldn't happen in practice, since
    ``content_type_method == "magika"`` is only ever set after ``magika``
    actually ran successfully earlier in this same process.

    Cached for process lifetime -- the installed version can't change
    mid-process, and this is called once per file whose content type was
    magika-detected, same rationale as ``_get_magika()`` in
    :mod:`pitloom.extract._file_headers`.
    """
    try:
        return _pkg_version("magika")
    except PackageNotFoundError:
        return "unknown"


# pylint: disable-next=too-many-arguments
def _emit_file_header_metadata(
    package_entry: spdx3.software_File,
    package_file: ProjectFile,
    spdx_ci: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    provenance_config: ProvenanceConfig | None,
    encoder: ProvenanceEncoder | None,
) -> None:
    """Wire one file's SPDX-header-derived metadata onto *package_entry*.

    Native fields (``software_copyrightText``, ``software_primaryPurpose``,
    ``contentType``, a ``hasDeclaredLicense`` relationship) get their
    actual value set directly; the accompanying provenance Annotation
    records only *where* each came from -- role ``declared`` for
    everything read from the file's own header, ``detected`` for
    ``content_type`` resolved by Pitloom's own magika/extension-guess
    detection, or ``sbomAuthorSupplied`` when it instead came from a
    matching ``[[tool.pitloom.content-type.override]]`` entry (the config
    author's own assertion, not something Pitloom detected) -- see
    ``working-docs/implementation/provenance/annotation-provenance.md``'s role
    vocabulary. ``file_type``/``file_contributors`` values with no native
    SPDX 3 slot go into ``package_entry.summary`` instead, as one sorted
    ``"Key: value; Key: value"`` string -- never onto
    ``software_primaryPurpose``/``software_additionalPurpose``, which the
    SPDX 3 spec defines as being about usage, not content.

    Nothing is emitted when *package_file* carries no header-derived data
    at all (every field checked here is falsy) -- a project can have
    thousands of files; only ones that actually said something get an
    entry, unlike the ``NOASSERTION`` copyright policy in
    :mod:`pitloom.assemble.spdx3.deps`, which applies to a handful of
    packages, not every source file.
    """
    # physical_path is normally project-root-relative and therefore
    # already stable across runs; the one exception is a build-and-read
    # discovered file (see ProjectFile.physical_path's docstring), whose
    # physical_path is an absolute path into a fresh tempfile.mkdtemp()
    # directory that differs every run -- baking that into a "Source:"
    # provenance string would break SBOM determinism (AGENTS.md's "SBOM
    # output" invariant) even though the file's own content is
    # unchanged. distribution_path is always deterministic, so use it
    # instead whenever physical_path isn't project-relative.
    # A file name is untrusted text: a "|" in it would forge a segment
    # (an "Evidence: not_measured" that a merge then acts on).
    label = project_relative_or_fallback(
        package_file.physical_path, package_file.distribution_path
    )
    source = provenance_source(label)
    field_provenance: dict[str, str] = {}
    summary_entries: list[tuple[str, str]] = []

    if package_file.copyright_text:
        package_entry.software_copyrightText = package_file.copyright_text
        field = (
            "SPDX-FileCopyrightText"
            if package_file.copyright_source == "spdx_tag"
            else "bare Copyright line"
        )
        field_provenance["copyright_text"] = provenance_segment(source, "Field", field)

    if package_file.file_type:
        purpose = _FILE_TYPE_TO_SOFTWARE_PURPOSE.get(package_file.file_type)
        if purpose:
            package_entry.software_primaryPurpose = purpose
        else:
            summary_entries.append(("FileType", package_file.file_type))
        field_provenance["file_type"] = provenance_segment(
            source, "Field", "SPDX-FileType"
        )

    if package_file.content_type:
        package_entry.contentType = package_file.content_type
        if package_file.content_type_method == "config_override":
            # A [[tool.pitloom.content-type.override]] match -- the
            # config author asserted this value directly, Pitloom
            # detected nothing, so role sbomAuthorSupplied rather than the
            # detected shape below (see working-docs/implementation/file-headers.md).
            content_type = provenance_segment(source, "Role", "sbomAuthorSupplied")
        elif package_file.content_type_method == "magika":
            content_type = provenance_segment(
                provenance_segment(source, "Method", "magika_content_detection"),
                "Tool",
                f"magika=={_magika_version()}",
            )
        else:
            content_type = provenance_segment(source, "Method", "extension_guess")
        field_provenance["content_type"] = content_type

    if _stand_in_pointer(package_file) is not None:
        field_provenance[VERIFIED_USING_FIELD] = pointer_entry(label)

    if package_file.file_contributors:
        summary_entries.extend(
            ("Contributor", name) for name in package_file.file_contributors
        )
        field_provenance["file_contributors"] = provenance_segment(
            source, "Field", "SPDX-FileContributor"
        )

    if summary_entries:
        # Canonical: feeds package_entry.summary, an SBOM output field
        # (see docstring above) -- not cosmetic iteration order.
        summary_entries.sort()
        package_entry.summary = "; ".join(f"{k}: {v}" for k, v in summary_entries)

    if field_provenance:
        emit_provenance(
            subject=package_entry,
            provenance=field_provenance,
            creation_info=spdx_ci,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            provenance_config=provenance_config,
            encoder=encoder,
        )

    _emit_file_license_relationship(
        package_entry,
        package_file,
        label,
        spdx_ci,
        doc_name,
        doc_uuid,
        exporter,
        provenance_config=provenance_config,
        encoder=encoder,
    )


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _emit_file_license_relationship(
    package_entry: spdx3.software_File,
    package_file: ProjectFile,
    label: str,
    spdx_ci: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    provenance_config: ProvenanceConfig | None,
    encoder: ProvenanceEncoder | None,
) -> None:
    """Build *package_entry*'s ``hasDeclaredLicense`` relationship from the
    file's own ``SPDX-License-Identifier:`` header tag, if it has one; its
    provenance is the entry of the claim that the file, named *label*,
    states the licence at that tag."""
    license_id = package_file.spdx_license_identifier
    if not license_id:
        return
    warn_unless_expression(license_id, _LICENSE_TAG)
    license_provenance = stated_licence_entry(file_origin(label, field=_LICENSE_TAG))

    relationship = build_file_declared_license(
        license_id,
        require_spdx_id(package_entry),
        license_provenance,
        spdx_ci,
        doc_name,
        doc_uuid,
        exporter,
        provenance_config=provenance_config,
        encoder=encoder,
    )
    if relationship:
        exporter.add_relationship(relationship)


@dataclass(frozen=True)
class _FileAssemblyContext:
    """Shared, unchanging context threaded through directory/file
    assembly for one document build -- bundled so
    :func:`_ensure_directory_chain` takes it as a single argument instead
    of five positional ones."""

    main_package: spdx3.software_Package
    spdx_ci: spdx3.CreationInfo
    doc_name: str
    doc_uuid: str
    exporter: Spdx3JsonExporter


def _ensure_directory_chain(
    parent_paths: list[Path],
    dir_spdx_ids: dict[str, str],
    dir_hits: dict[str, str],
    ctx: _FileAssemblyContext,
    name_of: Callable[[str], str] = str,
) -> None:
    """Ensure a ``software_File``(directory) element and ``contains``
    relationship exist for every not-yet-seen directory in *parent_paths*
    (root-to-leaf order), updating *dir_spdx_ids* in place.

    *dir_hits* is the pre-resolved, already-reserved map from
    :func:`~pitloom.assemble.spdx3._document_file_hits.resolve_file_hits`
    -- the single source of truth for what was reserved, so a hit here is
    reused as-is, never looked up again.
    """
    for index, directory_path in enumerate(parent_paths):
        directory_name = directory_path.as_posix()
        if directory_name in dir_spdx_ids:
            continue

        directory_file = spdx3.software_File(
            spdxId=dir_hits.get(directory_name)
            or generate_spdx_id("File", doc_name=ctx.doc_name, doc_uuid=ctx.doc_uuid),
            name=name_of(directory_name),
            creationInfo=ctx.spdx_ci,
        )
        directory_file.software_fileKind = spdx3.software_FileKindType.directory
        ctx.exporter.add_file(directory_file)
        dir_spdx_ids[directory_name] = require_spdx_id(directory_file)

        parent_id = (
            ctx.main_package.spdxId
            if index == 0
            else dir_spdx_ids[parent_paths[index - 1].as_posix()]
        )
        rel = build_relationship(
            from_id=parent_id,
            to_ids=[require_spdx_id(directory_file)],
            rel_type=spdx3.RelationshipType.contains,
            doc_name=ctx.doc_name,
            doc_uuid=ctx.doc_uuid,
            creation_info=ctx.spdx_ci,
        )
        if rel:
            ctx.exporter.add_relationship(rel)


# pylint: disable-next=too-many-arguments,too-many-locals
def _add_package_files(
    doc: DocumentModel,
    main_package: spdx3.software_Package,
    spdx_ci: spdx3.CreationInfo,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    hits: FileHits,
    *,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
) -> dict[str, str]:
    """Add package files and directory containment relationships.

    *hits* are the pre-resolved registry hits from
    :func:`~pitloom.assemble.spdx3._document_file_hits.resolve_file_hits`
    (already reserved by the caller before the first mint); a hit
    reuses the registered ``spdxId`` instead of minting a fresh one, so
    this element and the ``software_File`` a ``pitloom.loom`` fragment
    emits for the same script become literally the same element once
    merged (see :func:`pitloom.assemble.spdx3.fragments.merge_fragments`).
    A miss (not in the dict) falls back to the existing deterministic
    minting -- unchanged behaviour when no registry applies (both empty).
    Every file's key is then recorded for the id it got
    (:meth:`~pitloom.assemble.spdx3._document_file_hits.FileHits.record`).

    When a ``package_file`` carries SPDX-header-derived data (see
    :class:`pitloom.core.project.ProjectFile`), it's wired onto the
    resulting ``software_File`` element by
    :func:`_emit_file_header_metadata` -- *provenance_config*/*encoder*
    are forwarded there.
    """
    metadata = doc.project
    dir_hits, file_hits = hits.dirs, hits.files
    file_spdx_ids: dict[str, str] = {}
    dir_spdx_ids: dict[str, str] = {}
    ctx = _FileAssemblyContext(main_package, spdx_ci, metadata.name, doc_uuid, exporter)

    for package_file in metadata.files:
        dist_path = Path(package_file.distribution_path)
        parent_paths = [p for p in list(dist_path.parents)[::-1] if p.name]

        name_of = nfc if package_file.on_disk else str
        _ensure_directory_chain(parent_paths, dir_spdx_ids, dir_hits, ctx, name_of)

        registered_id = file_hits.get(package_file.distribution_path)
        package_entry = spdx3.software_File(
            spdxId=registered_id
            or generate_spdx_id("File", doc_name=metadata.name, doc_uuid=doc_uuid),
            name=package_file.element_name,
            creationInfo=spdx_ci,
        )
        package_entry.software_fileKind = spdx3.software_FileKindType.file
        package_entry.verifiedUsing = _verified_using(package_file)
        exporter.add_file(package_entry)
        _emit_file_header_metadata(
            package_entry,
            package_file,
            spdx_ci,
            metadata.name,
            doc_uuid,
            exporter,
            provenance_config=provenance_config,
            encoder=encoder,
        )
        file_spdx_ids[package_file.distribution_path] = require_spdx_id(package_entry)

        parent_id = (
            dir_spdx_ids[parent_paths[-1].as_posix()]
            if parent_paths
            else main_package.spdxId
        )
        rel2 = build_relationship(
            from_id=parent_id,
            to_ids=[require_spdx_id(package_entry)],
            rel_type=spdx3.RelationshipType.contains,
            doc_name=metadata.name,
            doc_uuid=doc_uuid,
            creation_info=spdx_ci,
        )
        if rel2:
            exporter.add_relationship(rel2)

    hits.record(file_spdx_ids)
    return file_spdx_ids
