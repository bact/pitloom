# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One relationship per edge: the fold of the ``Relationship`` elements of
a document that state one edge, run by every build
(:func:`pitloom.assemble.spdx3.document.build`) and by every fragment merge
(:func:`pitloom.assemble.spdx3.fragments.merge_fragments`).

An edge is what :func:`edge_key` reads: the class, ``from``, the type, the
set of ``to``, and ``scope``, ``completeness``, ``startTime`` and
``endTime``. Two relationships that differ in any of these are two
statements and are both kept: a runtime and a development ``dependsOn``,
a scoped and an unscoped one, a ``complete`` and a ``noAssertion`` one.

The other properties are folded into the one kept, in content order, so
that which relationship had which id does not matter: the comments are
joined, list properties united, and a single-valued property with two
values keeps the one first in content order, with a ``fragment-conflict``
``WARNING:``. The relationship kept is the one of the lowest ``spdxId``;
every reference to a dropped one (an ``Annotation``'s subject) follows it.

See also: :mod:`pitloom.assemble.spdx3._fragments_props` (the fold of one
property) and :mod:`pitloom.assemble.spdx3._fragments_unify` (the reference
rewrite).
"""

from __future__ import annotations

import logging
from typing import Any, Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom._log_text import loggable
from pitloom.assemble.spdx3._fragments_props import (
    _class_properties,
    _is_empty,
    _merge_properties,
    _signature,
)
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._fragments_unify import rewrite_references
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

# Logged as the merge's own lines are.
log = logging.getLogger("pitloom.assemble.spdx3.fragments")

__all__ = ["EDGE_PROPERTIES", "edge_key", "fold_duplicate_relationships"]

#: The properties, besides the class, that make one edge: two relationships
#: that differ in one of them are two statements.
EDGE_PROPERTIES: Final = (
    "from_",
    "relationshipType",
    "to",
    "scope",
    "completeness",
    "startTime",
    "endTime",
)
#: Never folded: the edge itself, and what is the kept element's own.
_NOT_FOLDED: Final = frozenset({*EDGE_PROPERTIES, "creationInfo", "_id"})


def edge_key(rel: spdx3.Relationship) -> tuple[Any, ...]:
    """The edge *rel* states (see the module docstring): its class name,
    ``from`` and ``to`` by id (``to`` as a set), and the other
    :data:`EDGE_PROPERTIES` as they are (``None`` when absent, or not a
    property of the class)."""
    return (
        type(rel).__name__,
        _endpoint_id(rel.from_),
        rel.relationshipType,
        frozenset(_endpoint_id(t) for t in rel.to),
        getattr(rel, "scope", None),
        rel.completeness,
        rel.startTime,
        rel.endTime,
    )


def _folded(survivor: spdx3.Relationship, rels: list[spdx3.Relationship]) -> None:
    """Set *survivor*'s folded properties to those of every one of *rels*
    (*survivor* among them) folded in content order, into a blank of its
    class: the result does not depend on which of them is *survivor*."""
    blank = type(survivor)(spdxId=require_spdx_id(survivor))
    for rel in sorted(rels, key=lambda r: (_signature(r), require_spdx_id(r))):
        _merge_properties(blank, rel, _NOT_FOLDED)
    for pyname in _class_properties(survivor):
        if pyname in _NOT_FOLDED:
            continue
        value = getattr(blank, pyname, None)
        if _is_empty(value):
            delattr(survivor, pyname)
        else:
            if isinstance(value, spdx3.ListProxy):
                value = list(value)
            setattr(survivor, pyname, value)


def fold_duplicate_relationships(exporter: Spdx3JsonExporter) -> None:
    """Keep one ``Relationship`` of *exporter*'s per edge
    (:func:`edge_key`), the one of the lowest ``spdxId``, the others folded
    into it (see the module docstring) and removed; every reference to a
    removed one is rewritten to the one kept."""
    edges: dict[tuple[Any, ...], list[spdx3.Relationship]] = {}
    for obj in exporter.object_set.objects:
        if isinstance(obj, spdx3.Relationship):
            edges.setdefault(edge_key(obj), []).append(obj)
    groups = sorted(
        (sorted(rels, key=require_spdx_id) for rels in edges.values() if len(rels) > 1),
        key=lambda rels: require_spdx_id(rels[0]),
    )
    id_map: dict[str, str] = {}
    for rels in groups:
        survivor, *dropped = rels
        _folded(survivor, rels)
        survivor_id = require_spdx_id(survivor)
        for rel in dropped:
            id_map[require_spdx_id(rel)] = survivor_id
            exporter.object_set.objects.remove(rel)
        log.debug(
            "Merge: %s states the edge of %s; folded into it.",
            loggable(survivor_id),
            loggable(", ".join(sorted(require_spdx_id(r) for r in dropped))),
        )
    if id_map:
        rewrite_references(exporter.object_set.objects, id_map)
        exporter.object_set.create_index()
