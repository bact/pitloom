# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Phantom-dependency package and relationship creation for SPDX 3 SBOM
documents, and their provenance (:func:`bundled_library_entries`).

See also: :mod:`pitloom.assemble.spdx3.deps` for declared dependencies.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Collection, Sequence
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._dep_claims import DEPENDENCY
from pitloom.assemble.spdx3._dep_scope import REQUIRED_EDGE
from pitloom.assemble.spdx3.provenance import ProvenanceEncoder, emit_provenance
from pitloom.core import claim as cm
from pitloom.core.claim.technique_names import (
    TECHNIQUE_BUNDLED_LIBRARY,
    TECHNIQUE_FILE_NAME_STEM,
)
from pitloom.core.file_hash import HexDigests
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.core.project import PhantomDependency
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import (
    Spdx3JsonExporter,
    file_hashes,
    require_spdx_id,
)
from pitloom.extract.copyright_notices import COPYRIGHT_NOASSERTION

__all__ = ["add_phantom_dependencies", "bundled_library_entries"]

#: Today's note of a library found by its suffix alone (no vendoring
#: tool's directory): kept while its ruled claim (``library-file-suffix``)
#: cannot be written (the facets ruled break R3 and R9).
_FOUND_NOTE: Final = "Phantom dependency bundled in distribution artifact"


def bundled_library_entries(dep: PhantomDependency) -> dict[str, str]:
    """The provenance entries of the bundled library *dep*: its ``name``
    made from its file name (``synthesized``, ``file-name-stem``); its
    ``dependency``, ``synthesized``, ``bundled-library``, when it was
    found in a vendoring tool's directory, else today's ``package`` note.
    Both claims name the file (kind ``artifact-name``), ``sbom-tool``,
    ``inferred``."""
    source = cm.SourceRef(label=dep.file_path, kind=cm.KIND_ARTIFACT_NAME)
    found = cm.Claim(
        field="name",
        source=source,
        asserter=cm.SBOM_TOOL,
        method=cm.SYNTHESIZED,
        technique=TECHNIQUE_FILE_NAME_STEM,
        basis=cm.INFERRED,
    )
    entries: dict[str, str] = {"name": claims_entry(found)}
    if dep.vendored:
        edge = dataclasses.replace(
            found, field=DEPENDENCY, technique=TECHNIQUE_BUNDLED_LIBRARY
        )
        entries[DEPENDENCY] = claims_entry(edge)
    else:
        entries["package"] = _FOUND_NOTE
    return entries


def _add_relationship(
    exporter: Spdx3JsonExporter, relationship: spdx3.Relationship | None
) -> None:
    """Add *relationship* to *exporter* unless it was not built."""
    if relationship:
        exporter.add_relationship(relationship)


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def add_phantom_dependencies(
    phantom_deps: list[PhantomDependency],
    main_package_spdx_id: str,
    file_spdx_ids: dict[str, str],
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    resolved_ids: Sequence[str | None] | None = None,
    not_looked_up: Collection[int] = frozenset(),
) -> None:
    """Build SPDX elements for bundled phantom binary dependencies.

    *resolved_ids*, when given, holds one pre-resolved registry id (or
    ``None``) per entry of *phantom_deps*, in order. *not_looked_up* holds
    the indices of the entries that never looked up; their ids are added to
    :attr:`~pitloom.export.spdx3_json.Spdx3JsonExporter.registry_non_readers`.
    """
    hits = resolved_ids if resolved_ids is not None else [None] * len(phantom_deps)
    for index, (dep, resolved_id) in enumerate(zip(phantom_deps, hits, strict=True)):
        dep_package = spdx3.software_Package(
            spdxId=resolved_id
            or generate_spdx_id("Package", doc_name=doc_name, doc_uuid=doc_uuid),
            name=dep.name,
            creationInfo=creation_info,
        )
        if index in not_looked_up:
            exporter.registry_non_readers.add(require_spdx_id(dep_package))
        if dep.version:
            dep_package.software_packageVersion = dep.version

        dep_package.software_primaryPurpose = spdx3.software_SoftwarePurpose.library
        dep_package.software_copyrightText = COPYRIGHT_NOASSERTION
        if dep.digest_sha256:
            # The bundled file's own bytes, read from the wheel: both hashes.
            dep_package.verifiedUsing = file_hashes(
                HexDigests(dep.digest_sha256, dep.digest_sha512)
            )

        exporter.add_package(dep_package)
        emit_provenance(
            subject=dep_package,
            provenance=bundled_library_entries(dep),
            creation_info=creation_info,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            provenance_config=provenance_config,
            encoder=encoder,
        )

        _add_relationship(
            exporter,
            build_relationship(
                from_id=main_package_spdx_id,
                to_ids=[require_spdx_id(dep_package)],
                rel_type=REQUIRED_EDGE.rel_type,
                doc_name=doc_name,
                doc_uuid=doc_uuid,
                creation_info=creation_info,
                rel_class=spdx3.LifecycleScopedRelationship,
                scope=REQUIRED_EDGE.scope,
            ),
        )

        file_spdx_id = file_spdx_ids.get(dep.file_path)
        if file_spdx_id:
            _add_relationship(
                exporter,
                build_relationship(
                    from_id=require_spdx_id(dep_package),
                    to_ids=[file_spdx_id],
                    rel_type=spdx3.RelationshipType.contains,
                    doc_name=doc_name,
                    doc_uuid=doc_uuid,
                    creation_info=creation_info,
                ),
            )
