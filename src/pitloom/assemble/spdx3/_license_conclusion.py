# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence relationships of the main package: one
``hasDeclaredLicense`` for each distinct licence its sources state, one
``hasConcludedLicense`` for the licence concluded, and a ``conflict``
Annotation when the statements disagree.

See also: :mod:`pitloom.extract._license_root` (which licences those are)
and :mod:`pitloom.assemble.spdx3.deps_license` (a dependency's).
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from typing import NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._license_elements import (
    LicenseElement,
    get_or_create_license_element,
)
from pitloom.assemble.spdx3._license_relationship import build_license_relationship
from pitloom.assemble.spdx3.provenance import (
    ProvenanceEncoder,
    build_conflict_annotation,
)
from pitloom.core import claim as cm
from pitloom.core.field_conflict import candidate_role, entry_role
from pitloom.core.models import generate_spdx_id
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract._license_root import RootLicence, RootLicences

__all__ = ["attach_package_licenses"]

#: The ``conflict/1`` roles of a package's two licence slots, for a licence
#: whose provenance is no single claim: the originator's stated licence and
#: the licence Pitloom matched from text (:func:`candidate_role`).
DECLARED_ROLE = candidate_role(cm.ORIGINATOR)
CONCLUDED_ROLE = candidate_role(cm.SBOM_TOOL)


class LicenceSide(NamedTuple):
    """One of the licences compared."""

    #: The element its value resolved to.
    element: LicenseElement
    #: The provenance it was given with (before any note).
    given: str | None
    #: Its role when *given* keeps no one claim.
    slot_role: str


def emit_licence_conflict(
    package_spdx_id: str,
    sides: Sequence[LicenceSide],
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
) -> None:
    """Add to *exporter* the ``conflict/1`` Annotation on *package_spdx_id*
    holding the *sides*, the declared ones first. *doc* is the creation
    info, document name and uuid."""
    creation_info, doc_name, doc_uuid = doc
    exporter.add_annotation(
        build_conflict_annotation(
            subject_spdx_id=package_spdx_id,
            field="license",
            candidates=[
                {
                    "value": side.element.value,
                    "role": entry_role(side.given, side.slot_role),
                    "source": side.element.provenance,
                    "ref": side.element.spdx_id,
                }
                for side in sides
            ],
            creation_info=creation_info,
            annotation_spdx_id=generate_spdx_id(
                "Annotation", doc_name=doc_name, doc_uuid=doc_uuid
            ),
        )
    )


# pylint: disable-next=too-many-arguments,too-many-locals
def attach_package_licenses(
    licences: RootLicences,
    package: spdx3.software_Package,
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
    *,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
) -> bool:
    """Add to *exporter* the elements and relationships of *licences*, those
    of *package*; nothing when there is none: Pitloom asserts nothing.
    Licences that are one element share one relationship of each kind. *doc*
    is the creation info, document name and uuid. Whether any was added."""
    creation_info, doc_name, doc_uuid = doc
    package_id = require_spdx_id(package)
    element_of = partial(
        get_or_create_license_element,
        creation_info=creation_info,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=provenance_config,
        encoder=encoder,
    )

    related: set[tuple[str, str]] = set()
    sides: dict[str, LicenceSide] = {}

    def add(licence: RootLicence, kind: str, role: str) -> None:
        element = element_of(licence.value, licence.entry)
        if element is None:
            return
        side = LicenceSide(element, licence.entry, role)
        sides.setdefault(element.spdx_id, side)
        if (kind, element.spdx_id) in related:
            return
        related.add((kind, element.spdx_id))
        rel = build_license_relationship(
            package_id,
            element,
            kind,
            creation_info,
            doc_name,
            doc_uuid,
            exporter,
            provenance_config=provenance_config,
            encoder=encoder,
        )
        exporter.add_relationship(rel)

    for licence in licences.declared:
        add(licence, spdx3.RelationshipType.hasDeclaredLicense, DECLARED_ROLE)
    if licences.concluded is not None:
        conclude = spdx3.RelationshipType.hasConcludedLicense
        add(licences.concluded, conclude, CONCLUDED_ROLE)
    if licences.conflict and len(sides) > 1:
        emit_licence_conflict(package_id, list(sides.values()), doc, exporter)
    return bool(related)
