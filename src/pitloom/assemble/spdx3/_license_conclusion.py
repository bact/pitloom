# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence relationships of the main package: one
``hasDeclaredLicense`` for each distinct licence its sources state, one
``hasConcludedLicense`` for the licence concluded, and one conflict record
when the statements disagree.

See also: :mod:`pitloom.extract._license_root` (which licences those are),
:mod:`pitloom.assemble.spdx3._license_record` (the record as written)
and :mod:`pitloom.assemble.spdx3.deps_license` (a dependency's).
"""

from __future__ import annotations

from functools import partial

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._license_elements import (
    get_or_create_license_element,
)
from pitloom.assemble.spdx3._license_record import add_licence_record
from pitloom.assemble.spdx3._license_relationship import build_license_relationship
from pitloom.assemble.spdx3.provenance import ProvenanceEncoder
from pitloom.core import claim as cm
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract._license_root import RootLicence, RootLicences

__all__ = ["attach_package_licenses"]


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
    Licences that are one element share one relationship of each kind, and
    the conflict record of them names those elements. *doc*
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
    refs: dict[tuple[str, str], str] = {}

    def add(licence: RootLicence, kind: str, slot: str) -> None:
        element = element_of(licence.value, licence.entry)
        if element is None:
            return
        refs[slot, licence.value] = element.spdx_id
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

    declare = spdx3.RelationshipType.hasDeclaredLicense
    for licence in licences.declared:
        add(licence, declare, cm.LICENSE_DECLARED_SLOT)
    if licences.concluded is not None:
        conclude = spdx3.RelationshipType.hasConcludedLicense
        add(licences.concluded, conclude, cm.LICENSE_CONCLUDED_SLOT)
    exporter.masked_texts += licences.disputed
    add_licence_record(licences.record, refs, package, doc, exporter)
    return bool(related)
