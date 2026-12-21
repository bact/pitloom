# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The relationships a model has to a base model for the ways it was
derived from it, per output format version: each edge's type, direction
and, where the version has no exact type, the comment naming the way.

One rule for every route that relates a model to its base model
(:mod:`pitloom.assemble.spdx3._ai_base_model`: a model's own document and
an enrichment fragment). :class:`EdgeSpec` is the shape a relation-to-edges
table takes; the dataset-role table can move onto it.

See also: :mod:`pitloom.assemble.spdx3._ai_base_model` and
:mod:`pitloom.core.base_models` (the relation words a source states).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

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
    "SPDX_3_0_1",
    "EdgeSpec",
    "derivation_comment",
    "derivation_edges",
]

#: The start of the comment that names how a model was derived from its
#: base where the format has no exact type: ``derivation: <word>[, ...]``,
#: so a tool can prefix-match it.
DERIVATION_COMMENT_PREFIX: Final = "derivation: "

#: The output format version a table column is for.
SPDX_3_0_1: Final = "spdx-3.0.1"


@dataclass(frozen=True)
class EdgeSpec:
    """One relationship to write between a model and a related element: its
    *rel_type*, whether it runs from the related element to the model
    (*reverse*), the *comment* naming what the type does not say (``None``
    where the type is exact) and, for a lifecycle-scoped relationship, its
    *scope*."""

    rel_type: str
    reverse: bool = False
    comment: str | None = None
    scope: str | None = None


def _derived(word: str) -> EdgeSpec:
    """``model descendantOf base``, its comment naming *word*."""
    return EdgeSpec(
        spdx3.RelationshipType.descendantOf,
        comment=DERIVATION_COMMENT_PREFIX + word,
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
DERIVATION_EDGES: Final[Mapping[tuple[str, str], tuple[EdgeSpec, ...]]] = {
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

#: The relation words of the table, in its order: the order of the words in
#: a comment.
_WORDS: Final = tuple(dict.fromkeys(word for word, _ in DERIVATION_EDGES))


def _ordered(relations: Iterable[str]) -> list[str]:
    """*relations*, each once, a blank one left out: the table's words in
    its order, then any other as spelt, sorted."""
    stated = {relation for relation in relations if relation.strip()}
    return [w for w in _WORDS if w in stated] + sorted(stated.difference(_WORDS))


def derivation_comment(relations: Iterable[str]) -> str | None:
    """The comment naming the *relations* a model has to one base model
    (:func:`_ordered`); ``None`` when none is left."""
    words = _ordered(relations)
    return DERIVATION_COMMENT_PREFIX + ", ".join(words) if words else None


def derivation_edges(
    relations: Iterable[str], version: str = SPDX_3_0_1
) -> list[EdgeSpec]:
    """The edges a model has to one base model it was derived from by
    *relations*, in *version*: each word's from :data:`DERIVATION_EDGES`
    (another word: a commented ``descendantOf``), in word order; two of one
    type, direction and scope are one edge, a comment naming every word
    whose edge has one (:func:`derivation_comment`). None stated: a
    ``descendantOf`` with no comment."""
    merged: dict[tuple[str, bool, str | None], tuple[EdgeSpec, list[str]]] = {}
    for word in _ordered(relations) or [""]:
        for spec in DERIVATION_EDGES.get((word, version)) or (_derived(word),):
            held = merged.setdefault(
                (spec.rel_type, spec.reverse, spec.scope), (spec, [])
            )
            if spec.comment is not None:
                held[1].append(word)
    return [
        replace(spec, comment=derivation_comment(words)) if words else spec
        for spec, words in merged.values()
    ]
