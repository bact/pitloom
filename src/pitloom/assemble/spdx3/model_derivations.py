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

from collections.abc import Iterable, Iterator
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.relationship_edges import (
    PROPOSED,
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
from pitloom.core.claim.line import is_claim_line
from pitloom.core.provenance import escape_provenance_comment_part

__all__ = [
    "DERIVATION_COMMENT_PREFIX",
    "DERIVATION_EDGES",
    "derivation_edges",
    "fold_derivations",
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


_RUNTIME: Final = EdgeSpec(
    spdx3.RelationshipType.dependsOn, scope=spdx3.LifecycleScopeType.runtime
)
_VARIANT: Final = EdgeSpec(spdx3.RelationshipType.hasVariant, reverse=True)

#: (relation word, output format version) -> the edges to write, in order.
#: SPDX 3.0.1 has no subtype of descendantOf that says how a model was
#: derived, so each word is descendantOf with a comment. An adapter cannot
#: run without its base: also ``model dependsOn base``, scope runtime,
#: exact. A conversion is both a descendant and a variant, and 3.0.1 has no
#: type linking the two: also ``base hasVariant model`` ("every `to`
#: Element is a variant of the `from` Element"), exact. The proposed
#: column holds the types Pitloom proposes for SPDX (one exact edge per
#: word, no comment; ``distilledFrom`` has no source word yet), the
#: adapter's dependsOn and the conversion's hasVariant beside them.
DERIVATION_EDGES: Final[EdgeTable] = {
    (RELATION_FINETUNE, SPDX_3_0_1): (_derived(RELATION_FINETUNE),),
    (RELATION_FINETUNE, PROPOSED): (EdgeSpec("finetunedFrom"),),
    (RELATION_ADAPTER, SPDX_3_0_1): (_derived(RELATION_ADAPTER), _RUNTIME),
    (RELATION_ADAPTER, PROPOSED): (EdgeSpec("adapterOf"), _RUNTIME),
    (RELATION_QUANTIZED, SPDX_3_0_1): (_derived(RELATION_QUANTIZED),),
    (RELATION_QUANTIZED, PROPOSED): (EdgeSpec("quantizedFrom"),),
    (RELATION_MERGE, SPDX_3_0_1): (_derived(RELATION_MERGE),),
    (RELATION_MERGE, PROPOSED): (EdgeSpec("mergedFrom"),),
    (RELATION_CONVERTED, SPDX_3_0_1): (_derived(RELATION_CONVERTED), _VARIANT),
    (RELATION_CONVERTED, PROPOSED): (EdgeSpec("convertedFrom"), _VARIANT),
}


def _comment_word(word: str) -> str:
    """*word* as one of the comma-separated words of one part of a comment:
    :func:`~pitloom.core.provenance.escape_provenance_comment_part` of it,
    its ``,`` written ``\\u002c`` too."""
    return escape_provenance_comment_part(word).replace(",", "\\u002c")


def _comment_parts(comment: str) -> Iterator[tuple[str, str]]:
    """The parts of *comment*, each with what stands before it: ``"\\n"``
    before a line's first part, ``"; "`` within a line. A claim string
    (:func:`~pitloom.core.claim.line.is_claim_line`) is one part, a ``"; "``
    in it too."""
    for line in comment.split("\n"):
        before = "\n"
        for part in [line] if is_claim_line(line) else line.split("; "):
            yield before, part
            before = "; "


def fold_derivations(comment: str) -> str:
    """The relationship *comment* with every ``derivation:`` part
    (:func:`_comment_parts`) folded into the first: the words of all, each
    once, in the order :func:`derivation_edges` writes them. Another part is
    unchanged, as is a comment with fewer than two such parts. The parts
    on either side of one folded away keep a line break between them if
    either had one."""
    parts = list(_comment_parts(comment))
    at = [
        i for i, (_, p) in enumerate(parts) if p.startswith(DERIVATION_COMMENT_PREFIX)
    ]
    if len(at) < 2:
        return comment
    words = [
        word
        for index in at
        for word in parts[index][1].removeprefix(DERIVATION_COMMENT_PREFIX).split(", ")
    ]
    folded = prefixed_comment(
        DERIVATION_COMMENT_PREFIX, ordered_words(words, DERIVATION_EDGES)
    )
    parts[at[0]] = (parts[at[0]][0], folded or "")
    joined, line_break = "", False
    for index, (before, part) in enumerate(parts):
        line_break = line_break or before == "\n"
        if not part or index in at[1:]:
            continue
        if joined:
            joined += "\n" if line_break else "; "
        joined += part
        line_break = False
    return joined


def derivation_edges(
    relations: Iterable[str], version: str = SPDX_3_0_1
) -> list[EdgeSpec]:
    """The edges a model has to one base model it was derived from by
    *relations*, in *version*
    (:func:`~pitloom.assemble.spdx3.relationship_edges.table_edges` of
    :data:`DERIVATION_EDGES`; another word: a commented ``descendantOf``).
    None stated: a ``descendantOf`` with no comment. A card states such a
    word: it is written as one part of the comment
    (:func:`_comment_word`)."""
    words = [_comment_word(word) for word in relations]
    edges = table_edges(
        words, DERIVATION_EDGES, version, DERIVATION_COMMENT_PREFIX, _derived
    )
    return edges or [EdgeSpec(spdx3.RelationshipType.descendantOf)]
