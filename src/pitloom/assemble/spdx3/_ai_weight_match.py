# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a run of the Model Provenance Kit found of a model, in SPDX 3.0.1,
for every assembler (:func:`add_weight_matches`).

Each model of
:attr:`~pitloom.core.ai_metadata.AiModelMetadata.weight_matches` (the
weights match it, and it is not shown to be the declared base model): the
relationship :func:`~pitloom.assemble.spdx3.model_matches.weight_match_edge`
gives (in SPDX 3.0.1 ``other``, comment ``weight match:
sharesWeightsWith``), to the package of that model. The kit proves shared
weights, not their direction. The package
is a stub made by the identity rule of a declared base model's
(:func:`~pitloom.assemble.spdx3._ai_base_model.find_or_create_base_pkg`:
left out of the ID registry), named and located as a declared base model
of that text is (:func:`~pitloom.core.base_model_key.base_model_key`: a
Hub id at its Hub page). A match that names the model itself
(:func:`~pitloom.core.base_model_key.is_own_base`) is no link. The
scores and the tool are in the claim (``base_model_match`` of the model's
provenance), not in the comment.

A conflict of the field ``base_model`` (the card's base model, which
stands, and a match that differs) is one ``conflict/1`` annotation on the
model's package, the card's value first.

See also: :mod:`pitloom.enrich.provenance_kit._enricher` (the writer of
both fields) and :mod:`pitloom.assemble.spdx3._ai_base_model`.
"""

from __future__ import annotations

from collections.abc import Callable

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model import (
    LINEAGE_ID,
    LINEAGE_ID_WIDTH,
    BaseName,
    base_model_lineage_from,
    find_or_create_base_pkg,
)
from pitloom.assemble.spdx3._ai_base_model_amend import restated_lineage
from pitloom.assemble.spdx3._ai_package import _LineageContext
from pitloom.assemble.spdx3._display_text import (
    BASE_MODEL,
    BASE_MODEL_RELATIONSHIP,
    StatementEscapes,
)
from pitloom.assemble.spdx3.model_matches import weight_match_edge
from pitloom.assemble.spdx3.provenance import build_conflict_annotation
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_key import base_model_key, is_own_base, own_name_key
from pitloom.core.base_models import BASE_MODEL_FIELD, BASE_MODEL_RELATION_FIELD
from pitloom.core.field_conflict import conflict_candidates
from pitloom.core.hub_repo_id import is_hub_repo_id
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.enrich.base import EnrichmentResult

__all__ = [
    "add_weight_matches",
    "fragment_lineage",
]


def add_weight_matches(
    from_id: str,
    own_key: str,
    ai_model: AiModelMetadata,
    ctx: _LineageContext,
    *,
    escapes: StatementEscapes | None = None,
) -> list[tuple[str, spdx3.Element]]:
    """*ai_model*'s weight matches, from its package *from_id* (whose name
    compares as *own_key*), in the document of *ctx*: one relationship per
    matched model, the stub packages made for them (both labelled, for
    :func:`~pitloom.assemble.spdx3._ai_package.finish_ai_package`), and the
    annotation of a conflict with the declared base model. The one step of
    every assembler, after the model's declared lineage is drawn."""
    created: list[tuple[str, spdx3.Element]] = []
    drawn: set[str] = set()
    edge = weight_match_edge()
    for stated in ai_model.weight_matches:
        name = stated.strip()
        if not is_hub_repo_id(name) or is_own_base(own_key, name):
            continue  # no model's name, or the model itself
        to_id, stub = find_or_create_base_pkg(
            BaseName(*base_model_key(name)), ctx, ai_model
        )
        if to_id == from_id or to_id in drawn:
            continue
        drawn.add(to_id)
        if stub is not None:
            created.append((BASE_MODEL, stub))
        rel = build_relationship(
            from_id=from_id,
            to_ids=[to_id],
            rel_type=edge.rel_type,
            doc_name=ctx.doc_name,
            doc_uuid=ctx.doc_uuid,
            creation_info=ctx.creation_info,
            id_suffix=LINEAGE_ID,
            id_width=LINEAGE_ID_WIDTH,
            comment=edge.comment,
        )
        if rel is not None:
            ctx.exporter.add_relationship(rel)
            created.append((BASE_MODEL_RELATIONSHIP, rel))
    # One record of the base models; one of each base model's relation.
    records = [(BASE_MODEL_FIELD, ai_model.base_model_conflicts)]
    records += [
        (BASE_MODEL_RELATION_FIELD, (conflict,))
        for conflict in ai_model.base_model_relation_conflicts
    ]
    for field, conflicts in records:
        if conflicts:
            ctx.exporter.add_annotation(
                build_conflict_annotation(
                    subject_spdx_id=from_id,
                    field=field,
                    candidates=conflict_candidates(conflicts),
                    creation_info=ctx.creation_info,
                    annotation_spdx_id=generate_spdx_id(
                        "Annotation", doc_name=ctx.doc_name, doc_uuid=ctx.doc_uuid
                    ),
                    escapes=escapes,
                )
            )
    return created


def fragment_lineage(
    model: AiModelMetadata,
    enrichment_results: list[EnrichmentResult],
    ai_package_spdx_id: str,
    contexts: tuple[_LineageContext, Callable[[], _LineageContext]],
    escapes: StatementEscapes,
) -> list[tuple[str, spdx3.Element]]:
    """What an enrichment run adds to *model*'s lineage, in a fragment:
    the base models only the statements its card added name (those from
    the index the run reports,
    :attr:`~pitloom.enrich.base.EnrichmentResult.held_bases`, folded with
    the model file's by the rule of every route: none the base document
    drew, :mod:`pitloom.enrich._readme_base_models`), with the lines those
    statements call for, each relationship to a base model the base
    document drew whose relation the run learned, restated
    (:func:`~pitloom.assemble.spdx3._ai_base_model_amend.restated_lineage`,
    *contexts* as there: the fragment's and the base document's),
    and the models a Model Provenance Kit run found
    its weights to match; from the package *ai_package_spdx_id* of the base
    document, named as *model* is."""
    ctx = contexts[0]
    own_key = own_name_key(model)
    held = next(
        (r.held_bases for r in enrichment_results if r.held_bases is not None), None
    )
    related = (
        []
        if held is None
        else base_model_lineage_from(
            ai_package_spdx_id, own_key, model, ctx, run_from=held
        )
    )
    learned = next((r.related_held for r in enrichment_results if r.related_held), {})
    related += restated_lineage(ai_package_spdx_id, model, held, learned, contexts)
    related += add_weight_matches(
        ai_package_spdx_id, own_key, model, ctx, escapes=escapes
    )
    return related
