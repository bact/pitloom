# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One relationship stated twice in a merged document: amended, not dropped.

Two relationships are one statement when they share the class, ``from``,
``relationshipType``, the set of ``to`` and (a lifecycle-scoped one) the
``scope``: a build-time and a runtime ``dependsOn`` stay two. Of one
statement the document's own relationship survives (a project build's),
else the lowest id (the first by
:func:`~pitloom.assemble.spdx3._fragments_unify._canonical_merge_key`), so
the order the fragments merged in does not matter. It takes the other's
fields (:func:`~pitloom.assemble.spdx3._fragments_props._merge_properties`): the
comments joined as an element's are, lists unioned, a value one side lacks
filled in. Every reference to the other id then names the survivor. This is
how a fragment amends a relationship of the base document: it states the
same relationship with its comment.

A property both state with two values (``completeness`` ``complete`` and
``incomplete``, two ``startTime`` or ``endTime``, two names) makes two
statements: both are kept. ``completeness`` ``noAssertion`` is a
placeholder, not a value: an explicit one replaces it.

See also: :mod:`pitloom.assemble.spdx3.fragments` (the merge that calls
:func:`amend_relationships`).
"""

from __future__ import annotations

import logging
from typing import Any, Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_props import (
    _SKIP_MERGE_PROPS,
    _class_properties,
    _is_empty,
    _merge_properties,
    _normalize_value,
)
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._fragments_unify import _canonical_merge_key, _to_id_refs
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.messages.fragment_merges import (
    say_relationship_both_kept,
    say_relationship_comments_joined,
)

log = logging.getLogger(__name__)

#: The properties of a relationship's identity (equal within a group).
_IDENTITY_PROPS: Final = frozenset({"from_", "relationshipType", "scope", "to"})
_COMPLETENESS: Final = "completeness"
#: Not folded by :func:`_merge_properties`: the identity, and the
#: completeness, whose placeholder :func:`_fold` settles.
_FOLD_SKIP: Final = _IDENTITY_PROPS | {_COMPLETENESS}
_NO_ASSERTION: Final = str(spdx3.RelationshipCompleteness.noAssertion)


def _edge_key(rel: spdx3.Relationship) -> tuple[Any, ...]:
    """What makes two relationships one statement."""
    return (
        type(rel).__name__,
        _endpoint_id(rel.from_),
        str(rel.relationshipType),
        frozenset(_endpoint_id(t) for t in rel.to),
        str(getattr(rel, "scope", None) or ""),
    )


def _weak(prop: str, value: Any) -> bool:
    """Whether *value* of *prop* states nothing: empty, or the
    ``noAssertion`` completeness."""
    return _is_empty(value) or (prop == _COMPLETENESS and str(value) == _NO_ASSERTION)


def _first_conflict(kept: spdx3.Relationship, other: spdx3.Relationship) -> str | None:
    """The first property (by name) *kept* and *other* both state with two
    single values, or ``None``; a comment and a list never conflict."""
    for prop in sorted(_class_properties(kept)):
        if prop in _SKIP_MERGE_PROPS or prop in _IDENTITY_PROPS or prop == "comment":
            continue
        a, b = getattr(kept, prop, None), getattr(other, prop, None)
        if isinstance(a, spdx3.ListProxy) or isinstance(b, spdx3.ListProxy):
            continue
        if _weak(prop, a) or _weak(prop, b):
            continue
        if _normalize_value(a) != _normalize_value(b):
            return prop
    return None


def _fold(kept: spdx3.Relationship, other: spdx3.Relationship) -> None:
    """Fold *other* into *kept* (no conflict between them): its completeness
    where *kept* states none or only ``noAssertion``, then every other field;
    one ``INFO:`` when the two comments differ."""
    kept_id, other_id = require_spdx_id(kept), require_spdx_id(other)
    mine, theirs = kept.comment, other.comment
    if not _is_empty(mine) and not _is_empty(theirs) and mine != theirs:
        say_relationship_comments_joined(log, spdx_id=kept_id, other_id=other_id)
    else:
        log.debug("Merge: relationship %s restates %s; one kept.", other_id, kept_id)
    if _weak(_COMPLETENESS, kept.completeness) and not _is_empty(other.completeness):
        if _is_empty(kept.completeness) or not _weak(_COMPLETENESS, other.completeness):
            kept.completeness = other.completeness
    _merge_properties(kept, other, _FOLD_SKIP)


def _amend_group(rels: list[spdx3.Relationship], id_map: dict[str, str]) -> None:
    """Fold each of *rels* (one statement, in canonical order) into the first
    kept one it does not conflict with, noting its id in *id_map*; keep it
    apart, with one ``INFO:``, when it conflicts with every kept one."""
    kept: list[spdx3.Relationship] = [rels[0]]
    for rel in rels[1:]:
        target = next((k for k in kept if _first_conflict(k, rel) is None), None)
        if target is None:
            say_relationship_both_kept(
                log,
                spdx_id=require_spdx_id(kept[0]),
                other_id=require_spdx_id(rel),
                prop=_first_conflict(kept[0], rel) or "",
            )
            kept.append(rel)
            continue
        _fold(target, rel)
        id_map[require_spdx_id(rel)] = require_spdx_id(target)


def amend_relationships(
    exporter: Spdx3JsonExporter, own_ids: frozenset[str] = frozenset()
) -> None:
    """Fold every relationship of *exporter*'s document that restates another
    into it (see the module docstring), and point every reference to a
    folded one's id (an ``Annotation`` subject, another relationship's end,
    a root) at the one kept.

    Of one statement the document's own relationship (its id in *own_ids*,
    :attr:`~pitloom.assemble.spdx3._fragments_unify._MergeIndex.own_relationships`)
    is kept first, so a fragment amends
    the project's edge and its id stays; else the lowest id. Neither depends
    on the order the fragments merged in."""

    def order(obj: spdx3.SHACLObject) -> tuple[bool, tuple[Any, ...]]:
        return getattr(obj, "spdxId", None) not in own_ids, _canonical_merge_key(obj)

    groups: dict[tuple[Any, ...], list[spdx3.Relationship]] = {}
    for obj in sorted(exporter.object_set.objects, key=order):
        if isinstance(obj, spdx3.Relationship):
            groups.setdefault(_edge_key(obj), []).append(obj)
    id_map: dict[str, str] = {}
    for rels in groups.values():
        if len(rels) > 1:
            _amend_group(rels, id_map)
    if not id_map:
        return
    objects = exporter.object_set.objects
    for obj in [o for o in objects if getattr(o, "spdxId", None) in id_map]:
        objects.remove(obj)
    seen: set[int] = set()
    for obj in objects:
        _to_id_refs(obj, id_map, seen)
    exporter.object_set.create_index()
