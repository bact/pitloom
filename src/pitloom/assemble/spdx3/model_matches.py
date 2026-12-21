# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The relationship a model has to another model a tool found its weights
to match, per output format version, on the table shape of
:mod:`pitloom.assemble.spdx3.relationship_edges`, which the derivation and
dataset-role tables share.

A weight comparison (the Model Provenance Kit's) measures similarity: it
states no direction and no lineage, so the edge is not ``descendantOf``.
Pitloom proposes the symmetric type ``sharesWeightsWith``; SPDX 3.0.1 has
none, so the edge is ``other``, its comment naming the proposed type:
``weight match: sharesWeightsWith``.

See also: :mod:`pitloom.assemble.spdx3._ai_weight_match` (the edges drawn)
and :mod:`pitloom.assemble.spdx3.model_derivations`.
"""

from __future__ import annotations

from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.relationship_edges import (
    PROPOSED,
    SPDX_3_0_1,
    EdgeSpec,
    EdgeTable,
    named_edge,
    table_edges,
)
from pitloom.core.internal_error import InternalError

__all__ = [
    "SHARES_WEIGHTS_WITH",
    "WEIGHT_MATCH_COMMENT_PREFIX",
    "WEIGHT_MATCH_EDGES",
    "weight_match_edge",
]

#: The start of the comment that names the type a weight match would be,
#: where the format has none: ``weight match: <type>``, so a tool can
#: prefix-match it.
WEIGHT_MATCH_COMMENT_PREFIX: Final = "weight match: "
#: The relationship type Pitloom proposes for two models whose weights
#: match, and the word of its row.
SHARES_WEIGHTS_WITH: Final = "sharesWeightsWith"


def _unlisted(word: str) -> EdgeSpec:
    """No word but the table's is stated: a programming error."""
    raise InternalError(f"weight match: not a row of the table: {word!r}")


#: (word, output format version) -> the edges to write. SPDX 3.0.1 has no
#: type for shared weights without a direction: ``other``, its comment
#: naming the proposed type.
WEIGHT_MATCH_EDGES: Final[EdgeTable] = {
    (SHARES_WEIGHTS_WITH, SPDX_3_0_1): (
        named_edge(
            spdx3.RelationshipType.other,
            WEIGHT_MATCH_COMMENT_PREFIX,
            SHARES_WEIGHTS_WITH,
        ),
    ),
    (SHARES_WEIGHTS_WITH, PROPOSED): (EdgeSpec(SHARES_WEIGHTS_WITH),),
}


def weight_match_edge(version: str = SPDX_3_0_1) -> EdgeSpec:
    """The one edge from a model to a model its weights match, in
    *version* (:data:`WEIGHT_MATCH_EDGES`); a row that would make it
    reversed, scoped or more than one edge is a programming error."""
    edges = table_edges(
        [SHARES_WEIGHTS_WITH],
        WEIGHT_MATCH_EDGES,
        version,
        WEIGHT_MATCH_COMMENT_PREFIX,
        _unlisted,
    )
    if len(edges) != 1 or edges[0].reverse or edges[0].scope is not None:
        raise InternalError("weight match: one edge from the model expected")
    return edges[0]
