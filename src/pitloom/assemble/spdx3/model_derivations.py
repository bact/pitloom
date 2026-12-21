# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The relationships a model has to a base model for the ways it was
derived from it, per output format version: each edge's type, direction
and, where the version has no exact type, the comment naming the way.

One rule for every route that relates a model to its base model
(:mod:`pitloom.assemble.spdx3._ai_base_model`: a model's own document and
an enrichment fragment), on the table shape of
:mod:`pitloom.assemble.spdx3.relationship_edges`, which the dataset-role
table shares.

See also: :mod:`pitloom.assemble.spdx3._ai_base_model`,
:mod:`pitloom.assemble.spdx3.dataset_roles` and
:mod:`pitloom.core.base_models` (the relation words a source states).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.relationship_edges import (
    SPDX_3_0_1,
    EdgeSpec,
    EdgeTable,
    named_edge,
    ordered_words,
    prefixed_comment,
    table_edges,
)
from pitloom.core.base_models import (
    RELATION_ADAPTER,
    RELATION_CONVERTED,
    RELATION_FINETUNE,
    RELATION_MERGE,
    RELATION_QUANTIZED,
)

__all__ = [
    "DERIVATION_COMMENT_PREFIX",
    "DERIVATION_EDGES",
    "derivation_comment",
    "derivation_edges",
]

#: The start of the comment that names how a model was derived from its
#: base where the format has no exact type: ``derivation: <word>[, ...]``,
#: so a tool can prefix-match it.
DERIVATION_COMMENT_PREFIX: Final = "derivation: "


def _derived(word: str) -> EdgeSpec:
    """``model descendantOf base``, its comment naming *word*."""
    return named_edge(
        spdx3.RelationshipType.descendantOf, DERIVATION_COMMENT_PREFIX, word
    )


#: (relation word, output format version) -> the edges to write, in order.
#: SPDX 3.0.1 has no subtype of descendantOf that says how a model was
#: derived, so each word is descendantOf with a comment. An adapter cannot
#: run without its base: also ``model dependsOn base``, scope runtime,
#: exact. A conversion is both a descendant and a variant, and 3.0.1 has no
#: type linking the two: also ``base hasVariant model`` ("every `to`
#: Element is a variant of the `from` Element"), exact. Only the 3.0.1
#: column is written. The proposed types (finetunedFrom, adapterOf,
#: quantizedFrom, mergedFrom, distilledFrom, convertedFrom) would be a
#: later version's column: one exact edge per word, no comment; for an
#: adapter still the dependsOn, for a conversion still the hasVariant.
DERIVATION_EDGES: Final[EdgeTable] = {
    (RELATION_FINETUNE, SPDX_3_0_1): (_derived(RELATION_FINETUNE),),
    (RELATION_ADAPTER, SPDX_3_0_1): (
        _derived(RELATION_ADAPTER),
        EdgeSpec(
            spdx3.RelationshipType.dependsOn,
            scope=spdx3.LifecycleScopeType.runtime,
        ),
    ),
    (RELATION_QUANTIZED, SPDX_3_0_1): (_derived(RELATION_QUANTIZED),),
    (RELATION_MERGE, SPDX_3_0_1): (_derived(RELATION_MERGE),),
    (RELATION_CONVERTED, SPDX_3_0_1): (
        _derived(RELATION_CONVERTED),
        EdgeSpec(spdx3.RelationshipType.hasVariant, reverse=True),
    ),
}


def derivation_comment(relations: Iterable[str]) -> str | None:
    """The comment naming the *relations* a model has to one base model, in
    the table's order, then any other sorted; ``None`` when none is
    left."""
    return prefixed_comment(
        DERIVATION_COMMENT_PREFIX, ordered_words(relations, DERIVATION_EDGES)
    )


def derivation_edges(
    relations: Iterable[str], version: str = SPDX_3_0_1
) -> list[EdgeSpec]:
    """The edges a model has to one base model it was derived from by
    *relations*, in *version*
    (:func:`~pitloom.assemble.spdx3.relationship_edges.table_edges` of
    :data:`DERIVATION_EDGES`; another word: a commented ``descendantOf``).
    None stated: a ``descendantOf`` with no comment."""
    edges = table_edges(
        relations, DERIVATION_EDGES, version, DERIVATION_COMMENT_PREFIX, _derived
    )
    return edges or [EdgeSpec(spdx3.RelationshipType.descendantOf)]
