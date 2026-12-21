# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The SPDX 3.0.1 relationship a model has to a dataset for the roles the
dataset served, with the comment naming a role the type does not say.

One rule for every route that relates a model to a dataset: a model's
:class:`~pitloom.core.dataset_metadata.DatasetReference` list
(:mod:`pitloom.assemble.spdx3.dataset`) and the ``loom`` SDK
(:mod:`pitloom._loom_active_run`).

See also: :mod:`pitloom.assemble.spdx3.dataset`.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

#: A role (``DatasetReference.relationship_type``) -> the SPDX 3.0.1
#: RelationshipType written for it and whether that type only approximates
#: the role. An approximate type is the nearest true one: fine-tuning and
#: pretraining are training, validation is testing. SPDX 3.1 has
#: finetunedOn, pretrainedOn and validatedOn natively; a 3.1 output adds
#: its column here. The order is the order of the roles in a comment.
#: RelationshipType members are plain str NamedIndividual IRIs.
ROLE_TO_RELATIONSHIP: Final[dict[str, tuple[str, bool]]] = {
    "trainedOn": (spdx3.RelationshipType.trainedOn, False),
    "testedOn": (spdx3.RelationshipType.testedOn, False),
    "finetunedOn": (spdx3.RelationshipType.trainedOn, True),
    "pretrainedOn": (spdx3.RelationshipType.trainedOn, True),
    "validatedOn": (spdx3.RelationshipType.testedOn, True),
}

#: The order of the relationships one dataset gets.
_TYPE_ORDER: Final = (
    spdx3.RelationshipType.trainedOn,
    spdx3.RelationshipType.testedOn,
    spdx3.RelationshipType.other,
)

#: The comment of an ``other`` relationship for a role that names nothing.
NO_ROLE_COMMENT: Final = "no role stated"


def is_blank_role(role: object) -> bool:
    """Whether *role* names no role: it is not text, or it is empty or white
    space only."""
    return not isinstance(role, str) or not role.strip()


def _role_comment(roles: list[str], nearest: str | None) -> str:
    """The comment naming *roles* that SPDX 3.0.1 has no type for, then,
    when given, the *nearest* true type written instead. It starts with the
    roles and a colon, so a tool can prefix-match it."""
    plural = "types" if len(roles) > 1 else "type"
    text = f"{', '.join(roles)}: SPDX 3.0.1 has no such {plural}"
    return text if nearest is None else f"{text}; {nearest} is the nearest true one"


def role_relationships(roles: Iterable[object]) -> list[tuple[str, str | None]]:
    """The SPDX 3.0.1 relationships, ``(RelationshipType, comment)``, a model
    has to one dataset that served *roles*: one per type, ``trainedOn``,
    ``testedOn``, then ``other``, whatever the order of *roles*.

    A type no approximated role maps to has no comment (the type says the
    role). Otherwise the comment names each approximated role, in the
    order of :data:`ROLE_TO_RELATIONSHIP` (an exact role beside them is
    said by the type). Any other role is ``other``, named in sorted order;
    a blank one, or one that is not text, names nothing
    (:data:`NO_ROLE_COMMENT` when it is alone).
    """
    approximated: dict[str, list[str]] = {}
    exact: set[str] = set()
    stated: set[str] = set()
    blank = False
    for role in roles:
        if isinstance(role, str) and not is_blank_role(role):
            stated.add(role)
        else:
            blank = True
    for role, (rel_type, approximate) in ROLE_TO_RELATIONSHIP.items():
        if role in stated:
            if approximate:
                approximated.setdefault(rel_type, []).append(role)
            else:
                exact.add(rel_type)
    unknown = stated.difference(ROLE_TO_RELATIONSHIP)
    edges: list[tuple[str, str | None]] = []
    for rel_type in _TYPE_ORDER[:2]:
        if rel_type in approximated:
            nearest = rel_type.rsplit("/", 1)[-1]
            edges.append((rel_type, _role_comment(approximated[rel_type], nearest)))
        elif rel_type in exact:
            edges.append((rel_type, None))
    if unknown:
        edges.append((_TYPE_ORDER[2], _role_comment(sorted(unknown), None)))
    elif blank:
        edges.append((_TYPE_ORDER[2], NO_ROLE_COMMENT))
    return edges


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
