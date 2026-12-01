# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read serialisations of one model in SPDX 3: one ``hasVariant``
relationship from the ``ai_AIPackage`` of the set's primary to the package
of each variant (:class:`~pitloom.core.model_variant.VariantSet`), on every
surface that builds a document's models together
(:func:`pitloom.assemble.spdx3.ai.add_ai_models`: a project, a wheel, the
Hatchling hook).

Only relationships are added: every package stays as it was built. Each has
its own id series (``Relationship-variant``), so no other element's id moves.
SPDX 3.0.1 has no property for why one element is a variant of another nor
how sure that is: the inference is not measured, so the relationship's
``comment`` says so and names its basis and the two formats
(:func:`variant_comment`). The comment is built from fixed words and format
names only, never from a path.
"""

from __future__ import annotations

from collections.abc import Sequence

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._agents import Doc
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.model_variant import VariantFile, VariantSet
from pitloom.core.models import build_relationship
from pitloom.export.spdx3_json import Spdx3JsonExporter

__all__ = ["add_variant_relationships", "variant_comment"]

#: The id series of the relationships.
_ID_SUFFIX = "Relationship-variant"


def variant_comment(found: VariantSet, variant: VariantFile) -> str:
    """The ``comment`` of the relationship from *found*'s primary to its
    *variant*: inferred, not measured, the two formats and the basis."""
    return (
        f"Inferred, not measured: the {variant.model_format} file is another "
        f"serialisation of the model of the {found.primary.model_format} file; "
        f"basis: {found.grouped_by}"
    )


def add_variant_relationships(
    ai_models: Sequence[AiModelMetadata],
    package_ids: Sequence[str],
    doc: Doc,
    exporter: Spdx3JsonExporter,
) -> None:
    """Add, to *exporter*, a ``hasVariant`` from the package of each primary
    of *ai_models* (each built as *package_ids*, same order) to the package
    of each of its variants, in the set's order; nothing for a variant with
    no package in the document."""
    ids = {
        (m.format_info.file_path_relative, m.format_info.physical_path): pkg_id
        for m, pkg_id in zip(ai_models, package_ids, strict=True)
    }
    creation_info, doc_name, doc_uuid = doc
    for ai_model, pkg_id in zip(ai_models, package_ids, strict=True):
        found = ai_model.variant_set
        info = ai_model.format_info
        if found is None or not found.is_primary(
            info.file_path_relative, info.physical_path
        ):
            continue
        for variant in found.variants:
            to_id = ids.get((variant.distribution_path, variant.physical_path))
            if to_id is None:
                continue
            relationship = build_relationship(
                from_id=pkg_id,
                to_ids=[to_id],
                rel_type=spdx3.RelationshipType.hasVariant,
                doc_name=doc_name,
                doc_uuid=doc_uuid,
                creation_info=creation_info,
                id_suffix=_ID_SUFFIX,
                comment=variant_comment(found, variant),
            )
            if relationship is not None:
                exporter.add_relationship(relationship)
