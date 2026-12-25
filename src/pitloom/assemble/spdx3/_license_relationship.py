# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The relationship from a package, model, dataset or file to a licence
element.

See also: :mod:`pitloom.assemble.spdx3.deps_license` (which relationships a
package gets) and :mod:`pitloom.assemble.spdx3._license_elements` (the
elements).
"""

from __future__ import annotations

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._license_elements import LicenceDoc, LicenseElement
from pitloom.core.internal_error import InternalError
from pitloom.core.models import build_relationship

__all__ = ["build_license_relationship"]


def build_license_relationship(
    package_spdx_id: str,
    element: LicenseElement,
    relationship_type: str,
    doc: LicenceDoc,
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

    It holds no provenance: what states the licence holds its claim.
    """
    creation_info, doc_name, doc_uuid = doc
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
    return rel
