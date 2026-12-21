# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The relationships a model has to a dataset for the roles the dataset
served, per output format version, with the comment naming a role the
type does not say: ``dataset role: <role>[, <role>...]``.

One rule for every route that relates a model to a dataset: a model's
:class:`~pitloom.core.dataset_metadata.DatasetReference` list
(:mod:`pitloom.assemble.spdx3.dataset`) and the ``loom`` SDK
(:mod:`pitloom._loom_active_run`), on the table shape of
:mod:`pitloom.assemble.spdx3.relationship_edges`, which the derivation
table shares.

See also: :mod:`pitloom.assemble.spdx3.dataset` and
:mod:`pitloom.assemble.spdx3.model_derivations`.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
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
    "DATASET_ROLE_EDGES",
    "DATASET_ROLE_COMMENT_PREFIX",
    "NO_ROLE_COMMENT",
    "dataset_edges",
    "is_blank_role",
    "role_relationships",
]

#: The start of the comment that names a role the type does not say:
#: ``dataset role: <role>[, ...]``, so a tool can prefix-match it.
DATASET_ROLE_COMMENT_PREFIX: Final = "dataset role: "

_TRAINED: Final = spdx3.RelationshipType.trainedOn
_TESTED: Final = spdx3.RelationshipType.testedOn
_OTHER: Final = spdx3.RelationshipType.other


def _named(rel_type: str, role: str) -> tuple[EdgeSpec]:
    return (named_edge(rel_type, DATASET_ROLE_COMMENT_PREFIX, role),)


#: (role, output format version) -> the edges to write. SPDX 3.0.1 has
#: trainedOn and testedOn; a role it has no type for is written as the
#: nearest true one, its comment naming the role: fine-tuning and
#: pretraining are training, validation and evaluation are testing. The
#: proposed column holds SPDX 3.1's exact type for each (3.1 has
#: finetunedOn, pretrainedOn, validatedOn and evaluatedOn; a 3.1 output
#: adds its column here, one exact edge per role). Any other role is
#: ``other``, named. The order is the order of the roles in a comment.
#: Every edge runs from the model to the dataset, unscoped.
DATASET_ROLE_EDGES: Final[EdgeTable] = {
    ("trainedOn", SPDX_3_0_1): (EdgeSpec(_TRAINED),),
    ("testedOn", SPDX_3_0_1): (EdgeSpec(_TESTED),),
    ("finetunedOn", SPDX_3_0_1): _named(_TRAINED, "finetunedOn"),
    ("finetunedOn", PROPOSED): (EdgeSpec("finetunedOn"),),
    ("pretrainedOn", SPDX_3_0_1): _named(_TRAINED, "pretrainedOn"),
    ("pretrainedOn", PROPOSED): (EdgeSpec("pretrainedOn"),),
    ("validatedOn", SPDX_3_0_1): _named(_TESTED, "validatedOn"),
    ("validatedOn", PROPOSED): (EdgeSpec("validatedOn"),),
    ("evaluatedOn", SPDX_3_0_1): _named(_TESTED, "evaluatedOn"),
    ("evaluatedOn", PROPOSED): (EdgeSpec("evaluatedOn"),),
}

#: The order of the relationships one dataset gets.
_TYPE_ORDER: Final = (_TRAINED, _TESTED, _OTHER)

#: The comment of an ``other`` relationship for a role that names nothing.
NO_ROLE_COMMENT: Final = "no role stated"


def _other(role: str) -> EdgeSpec:
    """``other``, its comment naming *role*."""
    return named_edge(_OTHER, DATASET_ROLE_COMMENT_PREFIX, role)


def is_blank_role(role: str) -> bool:
    """Whether *role* names no role: it is empty or white space only."""
    return not role.strip()


def role_relationships(
    roles: Iterable[object], version: str = SPDX_3_0_1
) -> list[tuple[str, str | None]]:
    """The relationships, ``(RelationshipType, comment)``, a model has to
    one dataset that served *roles*, in *version*: one per type,
    ``trainedOn``, ``testedOn``, then ``other``, whatever the order of
    *roles*
    (:func:`~pitloom.assemble.spdx3.relationship_edges.table_edges` of
    :data:`DATASET_ROLE_EDGES`; another role: ``other``, named). A type an
    exact role alone maps to has no comment. A blank role, or one that is
    not text, names nothing (:data:`NO_ROLE_COMMENT` when no other role is
    ``other``). An edge of the table that runs from the dataset, or is
    scoped, is a programming error: a dataset edge has neither."""
    held = list(roles)
    words = [role for role in held if isinstance(role, str) and role.strip()]
    blank = len(words) < len(held)
    edges = table_edges(
        words, DATASET_ROLE_EDGES, version, DATASET_ROLE_COMMENT_PREFIX, _other
    )
    if any(edge.reverse or edge.scope is not None for edge in edges):
        raise InternalError("dataset role edges: a reversed or scoped edge")
    found = sorted(
        ((edge.rel_type, edge.comment) for edge in edges),
        key=lambda edge: _TYPE_ORDER.index(edge[0]),
    )
    if blank and all(rel_type != _OTHER for rel_type, _ in found):
        found.append((_OTHER, NO_ROLE_COMMENT))
    return found


def dataset_edges(
    roles: Mapping[str, Iterable[str]],
) -> list[tuple[str, str, str | None]]:
    """The relationships ``(RelationshipType, dataset id, comment)`` a model
    has to each dataset id of *roles* for the roles it maps to
    (:func:`role_relationships`): the ``trainedOn`` ones first, then the
    others, each in the order of *roles*."""
    edges = [
        (rel_type, dataset_id, comment)
        for dataset_id, stated in roles.items()
        for rel_type, comment in role_relationships(stated)
    ]
    # A stable sort keeps the order of *roles* within each group.
    edges.sort(key=lambda edge: edge[0] != spdx3.RelationshipType.trainedOn)
    return edges
