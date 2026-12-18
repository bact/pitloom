# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read serialisations of one model in SPDX 3: one ``hasVariant``
relationship from the ``ai_AIPackage`` of a folder's primary to the package
of each of its variants
(:attr:`~pitloom.core.ai_metadata.AiModelMetadata.variant_of`), on every
surface that builds a document's models together
(:func:`pitloom.assemble.spdx3.ai.add_ai_models`: a project, a wheel, the
Hatchling hook, the library).

Only relationships are added: every package stays as it was built. They
have an id series of their own (``Relationship-variant``), so no other
element's id moves. The relationship carries no comment and no claim: the
judgement that the two files are one model is the claim on the variant's
package (:data:`~pitloom.extract._model_variants.VARIANT_FIELD`), as the
claim of every other edge sits on an element.
"""

from __future__ import annotations

from collections.abc import Sequence

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._agents import Doc
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.models import build_relationship
from pitloom.export.spdx3_json import Spdx3JsonExporter

__all__ = ["add_variant_relationships"]

#: The id series of the relationships.
_ID_SUFFIX = "Relationship-variant"


def add_variant_relationships(
    ai_models: Sequence[AiModelMetadata],
    package_ids: Sequence[str],
    doc: Doc,
    exporter: Spdx3JsonExporter,
) -> None:
    """Add, to *exporter*, a ``hasVariant`` from the package of each primary
    of *ai_models* (each built as *package_ids*, same order) to the package
    of each model that is its variant, in *ai_models* order; nothing for a
    variant whose primary has no package among them."""
    ids = {
        (m.format_info.file_path_relative, m.format_info.physical_path): pkg_id
        for m, pkg_id in zip(ai_models, package_ids, strict=True)
    }
    creation_info, doc_name, doc_uuid = doc
    for ai_model, pkg_id in zip(ai_models, package_ids, strict=True):
        primary = ai_model.variant_of
        relationship = build_relationship(
            # no primary, or none built here: no relationship, no id
            from_id=None if primary is None else ids.get(primary),
            to_ids=[pkg_id],
            rel_type=spdx3.RelationshipType.hasVariant,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            creation_info=creation_info,
            id_suffix=_ID_SUFFIX,
        )
        if relationship:
            exporter.add_relationship(relationship)
