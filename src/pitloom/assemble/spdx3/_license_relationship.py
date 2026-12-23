# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The relationship from a package, model, dataset or file to a licence
element, with the notes that belong to its source and not to the element.

See also: :mod:`pitloom.assemble.spdx3.deps_license` (which relationships a
package gets) and :mod:`pitloom.assemble.spdx3._license_elements` (the
elements).
"""

from __future__ import annotations

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3._license_elements import LicenseElement
from pitloom.assemble.spdx3.provenance import ProvenanceEncoder, emit_provenance
from pitloom.core.internal_error import InternalError
from pitloom.core.models import build_relationship
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license_family import tag_narrowed_from

__all__ = ["build_license_relationship"]


# Shared document context plus the element; see build_license_elements.
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def build_license_relationship(
    package_spdx_id: str,
    element: LicenseElement,
    relationship_type: str,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    narrowed: str | None = None,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    escapes: StatementEscapes | None = None,
) -> spdx3.Relationship:
    """Build a declared/concluded license ``dependsOn``-family relationship.

    Unlike every other :func:`build_relationship` call site in this
    codebase (``ai.py``, ``_document_files.py``, ``deps.py``, ...), which
    treat a ``None`` result as expected -- their ``from_id`` often comes
    from a raw, genuinely-``Optional`` ``.spdxId`` field access -- and
    skip adding that relationship, this one raises. *package_spdx_id* is
    typed ``str`` (not ``Optional``) and every caller sources it from
    :func:`~pitloom.export.spdx3_json.require_spdx_id`, which itself
    raises immediately if the element has no ``spdxId``. So a ``None``
    here would mean that guarantee was silently violated somewhere else
    -- a real internal bug, not an expected missing-data case -- and
    fails fast instead of masking it as a silently-dropped license edge.

    When *element* was made for an earlier source and this source's value
    was normalised (or has a deprecated id), that note is recorded on the
    relationship (it is per source; the shared element keeps only the first
    source's). *narrowed* is the name of a family of licences that
    another source of the package states, when *element* is a member of
    it (else the one its own provenance noted, :attr:`LicenseElement.narrowed`):
    the relationship always records that (``Narrowed-From``), and the
    element never does, as other packages share it. *escapes* is the
    collector of the model *package_spdx_id* is, if any.
    """
    rel = build_relationship(
        from_id=package_spdx_id,
        to_ids=[element.spdx_id],
        rel_type=relationship_type,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        creation_info=creation_info,
    )
    if not rel:
        raise InternalError("Failed to build relationship")
    provenance = element.provenance
    narrowed = narrowed or element.narrowed
    if narrowed is not None:
        provenance = tag_narrowed_from(provenance, narrowed)
    if narrowed is not None or (element.noted and not element.created):
        emit_provenance(
            subject=rel,
            provenance={"license": provenance},
            creation_info=creation_info,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            provenance_config=provenance_config,
            encoder=encoder,
            escapes=escapes,
        )
    return rel
