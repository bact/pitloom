# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One relationship stated twice in a document: amended, not dropped.

Two relationships are one statement when they share the class, ``from``,
``relationshipType``, the set of ``to`` and (a lifecycle-scoped one) the
``scope``: a build-time and a runtime ``dependsOn`` stay two. Once those are
folded, one of a lifecycle type (:mod:`pitloom.core.relationship_class`) that
states no ``scope`` is the statement of the one that states one, and has its
``scope``, when only these two are left and they do not conflict (a completeness that it
alone states is of no scope, so a conflict): else nothing says which it is, and
all stay. Of one
statement the document's own relationship survives (a project build's),
else the lowest id (:func:`_natural_id`: ``Relationship-9`` before
``Relationship-10``), so the order the fragments merged in does not
matter. It takes the other's
fields (:func:`~pitloom.assemble.spdx3._fragments_props._merge_properties`): the
comments joined as an element's are (a part already there not again), lists
unioned, a value one side lacks filled in. Every reference to the other id
then names the survivor; the other's ``creationInfo`` (who stated it, when)
is not kept. This is how a fragment amends a relationship of the base
document: it states the same relationship with its comment. One build
that states a relationship twice (a library caller's model listing one
member file under two roles, two ``contains``, or using one file with two
accesses, two ``hasDataFile``; an environment naming one requirement twice,
two ``dependsOn``) is folded by the same rule, said without the ``Merge:``
prefix.

A property both state with two values (``completeness`` ``complete`` and
``incomplete``, two ``startTime`` or ``endTime``, two names) makes two
statements: both are kept. ``completeness`` ``noAssertion`` is a
placeholder, not a value: an explicit one replaces it.

The type ``other`` says nothing about what the relationship is, so two of
them are one statement only when they say what they are and say the same
(:mod:`~pitloom.assemble.spdx3._fragments_relationships_other`); this fold
never joins their comments. (Under one ``spdxId`` they are one element, not
two relationships, and the element merge joins.) An ``Annotation`` is an
element of its own, and moves to the relationship kept.

See also: :mod:`pitloom.assemble.spdx3.fragments` (the merge) and
:func:`pitloom.assemble.spdx3._document_finish.finish_built_document`
(every builder's last step), which both call :func:`amend_relationships`.
"""

from __future__ import annotations

import logging
import re
from bisect import insort
from collections.abc import Sequence
from functools import partial
from operator import itemgetter
from typing import Any, Final, TypeAlias

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_flip import one_comment_form
from pitloom.assemble.spdx3._fragments_props import (
    _SKIP_MERGE_PROPS,
    COMPLETENESS,
    _class_properties,
    _is_empty,
    _merge_properties,
    _normalize_value,
    is_no_assertion,
)
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._fragments_relationships_other import (
    OTHER_LISTS,
    OTHER_TEXTS,
    Notes,
    other_differs,
    said_value,
)
from pitloom.assemble.spdx3._fragments_rewrite import rewrite_references
from pitloom.assemble.spdx3._fragments_unify import (
    _canonical_merge_key,
)
from pitloom.core.relationship_class import LIFECYCLE_TYPES
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.messages.fragment_merges import (
    say_relationship_both_kept,
    say_relationship_comments_joined,
)

log = logging.getLogger(__name__)

#: The properties of a relationship's identity (equal within a group).
_IDENTITY_PROPS: Final = frozenset({"from_", "relationshipType", "scope", "to"})
#: An id's trailing number, compared as a number (:func:`_natural_id`).
_TRAILING_NUMBER: Final = re.compile(r"^(.*?)(\d+)$")
#: The pairs of ids (kept, other) one pass kept apart, each with the
#: property that differs.
_Apart: TypeAlias = dict[tuple[str, str], str]


def _natural_id(spdx_id: str) -> tuple[str, int, str]:
    """*spdx_id* in natural order: the text before a trailing number, the
    number as an ``int``, then the whole id (``-9`` before ``-10``)."""
    match = _TRAILING_NUMBER.match(spdx_id)
    if match is None:
        return spdx_id, -1, spdx_id
    return match.group(1), int(match.group(2)), spdx_id


def _edge_key(rel: spdx3.Relationship) -> tuple[Any, ...]:
    """What makes two relationships one statement; the ``scope`` last."""
    return (
        type(rel).__name__,
        _endpoint_id(rel.from_),
        str(rel.relationshipType),
        frozenset(_endpoint_id(t) for t in rel.to),
        str(getattr(rel, "scope", None) or ""),
    )


def _relationships(
    exporter: Spdx3JsonExporter, own_ids: frozenset[str]
) -> list[spdx3.Relationship]:
    """The relationships of *exporter*'s document, the one to keep of two
    first: the document's own (*own_ids*), then the lowest id."""

    def order(rel: spdx3.Relationship) -> tuple[Any, ...]:
        spdx_id = require_spdx_id(rel)
        return spdx_id not in own_ids, _natural_id(spdx_id), _canonical_merge_key(rel)

    rels = [o for o in exporter.object_set.objects if isinstance(o, spdx3.Relationship)]
    return sorted(rels, key=order)


def _weak(prop: str, value: Any) -> bool:
    """Whether *value* of *prop* states nothing: empty, or the
    ``noAssertion`` completeness."""
    return _is_empty(value) or (prop == COMPLETENESS and is_no_assertion(value))


def _clashes(prop: str, a: Any, b: Any) -> bool:
    """Whether *a* and *b* are two single values of *prop*; a comment and a
    list never clash."""
    if prop == "comment":
        return False
    if isinstance(a, spdx3.ListProxy) or isinstance(b, spdx3.ListProxy):
        return False
    if _weak(prop, a) or _weak(prop, b):
        return False
    return bool(_normalize_value(a) != _normalize_value(b))


def _first_conflict(
    kept: spdx3.Relationship, other: spdx3.Relationship, notes: Notes
) -> str | None:
    """The first property (by name) that makes *kept* and *other* (one
    identity) two statements, or ``None``: one both state with two single
    values (:func:`_clashes`); for the type ``other`` also one of
    ``OTHER_TEXTS`` or ``OTHER_LISTS`` that differs, stated by one side
    only included, else what :func:`other_differs` finds."""
    is_other = kept.relationshipType == spdx3.RelationshipType.other
    says = OTHER_TEXTS | OTHER_LISTS if is_other else frozenset()
    for prop in sorted(_class_properties(kept)):
        if prop in _SKIP_MERGE_PROPS or prop in _IDENTITY_PROPS:
            continue
        a, b = getattr(kept, prop, None), getattr(other, prop, None)
        if prop in says:
            if said_value(prop, a) != said_value(prop, b):
                return prop
        elif _clashes(prop, a, b):
            return prop
    return other_differs(kept, other, notes) if is_other else None


def _fold(kept: spdx3.Relationship, other: spdx3.Relationship, merge: bool) -> None:
    """Fold *other* into *kept* (no conflict between them); one ``INFO:``
    when *kept*'s comment gains a part of *other*'s."""
    mine = one_comment_form(str(kept.comment or ""))
    _merge_properties(kept, other, _IDENTITY_PROPS)
    kept_id, other_id = require_spdx_id(kept), require_spdx_id(other)
    if mine and kept.comment != mine:
        say_relationship_comments_joined(
            log, spdx_id=kept_id, other_id=other_id, merge=merge
        )
    else:
        log.debug("Relationship %s restates %s; one kept.", other_id, kept_id)


def _amend_group(
    rels: list[spdx3.Relationship],
    id_map: dict[str, str],
    apart: _Apart,
    notes: Notes,
    merge: bool,
) -> None:
    """Fold each of *rels* (one statement, kept first) into the first kept
    one it does not conflict with, noting its id in *id_map*; keep it, noted
    in *apart*, when it conflicts with every kept one. *notes*: what the
    document's annotations say."""
    first = rels[0]
    # Only those that say the same are compared with each other: edges of the
    # type other that differ take linear time. Each with its place in *rels*.
    alike: dict[Any, list[tuple[int, spdx3.Relationship]]] = {
        notes.said_by(first): [(0, first)]
    }
    for place, rel in enumerate(rels[1:], start=1):
        said = notes.said_by(rel)
        # One nothing is said of is no other's restatement.
        same = [] if notes.unsaid(rel) else alike.setdefault(said, [])
        clash = partial(_first_conflict, other=rel, notes=notes)
        target = next((k for k in same if clash(k[1]) is None), None)
        if target is None:
            apart[require_spdx_id(first), require_spdx_id(rel)] = clash(first) or ""
            same.append((place, rel))
            continue
        _fold(target[1], rel, merge)
        id_map[require_spdx_id(rel)] = require_spdx_id(target[1])
        if (now := notes.said_by(target[1])) != said:
            # The fold wrote its comment in another form: later ones have that.
            same.remove(target)
            insort(alike.setdefault(now, []), target, key=itemgetter(0))


def _amend_once(
    exporter: Spdx3JsonExporter, own_ids: frozenset[str], merge: bool
) -> tuple[dict[str, str], _Apart]:
    """One pass of :func:`amend_relationships`: each folded id mapped to
    the id of the one kept, and the pairs kept apart; the folded ones
    removed and every reference re-pointed."""
    groups: dict[tuple[Any, ...], list[spdx3.Relationship]] = {}
    for rel in _relationships(exporter, own_ids):
        groups.setdefault(_edge_key(rel), []).append(rel)
    id_map: dict[str, str] = {}
    apart: _Apart = {}
    notes = Notes(exporter.object_set.objects)
    for group in groups.values():
        if len(group) > 1:
            _amend_group(group, id_map, apart, notes, merge)
    _drop_folded(exporter, id_map)
    return id_map, apart


def _drop_folded(exporter: Spdx3JsonExporter, id_map: dict[str, str]) -> None:
    """Remove each relationship folded in *id_map*, and re-point every
    reference to it."""
    if not id_map:
        return
    objects = exporter.object_set.objects
    for obj in [o for o in objects if getattr(o, "spdxId", None) in id_map]:
        objects.remove(obj)
    rewrite_references(objects, id_map)
    exporter.object_set.create_index()


def _is_one_statement(group: Sequence[spdx3.Relationship], notes: Notes) -> bool:
    """Whether *group*, what is left of one type and ends, is one relationship
    that states no ``scope`` and one that does, with no conflict. A
    completeness that only the first states is one: nobody states it of the
    scope."""
    unscoped = [rel for rel in group if not getattr(rel, "scope", None)]
    if len(group) != 2 or len(unscoped) != 1:
        return False
    (scoped,) = (rel for rel in group if rel is not unscoped[0])
    stated = unscoped[0].completeness
    return (
        stated is None or _weak(COMPLETENESS, stated) or stated == scoped.completeness
    ) and _first_conflict(group[0], group[1], notes) is None


def _join_unscoped(
    exporter: Spdx3JsonExporter, own_ids: frozenset[str], merge: bool
) -> dict[str, str]:
    """Fold a relationship of a lifecycle type that states no ``scope`` and
    the one that states one, each the only one left of its ends and type
    (:func:`_is_one_statement`): each folded id mapped to the id of the one
    kept, as :func:`_amend_once` does. One whose end is folded here is left to
    the next pass, which sees every relationship of its settled ends."""
    groups: dict[tuple[Any, ...], list[spdx3.Relationship]] = {}
    for rel in _relationships(exporter, own_ids):
        if str(rel.relationshipType) in LIFECYCLE_TYPES:
            groups.setdefault(_edge_key(rel)[:-1], []).append(rel)
    notes = Notes(())
    pairs = [group for group in groups.values() if _is_one_statement(group, notes)]
    unsettled = {require_spdx_id(rel) for pair in pairs for rel in pair}
    id_map: dict[str, str] = {}
    for kept, other in pairs:
        if unsettled.intersection(map(_endpoint_id, (kept.from_, *kept.to))):
            continue
        _fold(kept, other, merge)
        scope = getattr(other, "scope", None)
        if scope and isinstance(kept, spdx3.LifecycleScopedRelationship):
            kept.scope = scope
        id_map[require_spdx_id(other)] = require_spdx_id(kept)
    _drop_folded(exporter, id_map)
    return id_map


def amend_relationships(
    exporter: Spdx3JsonExporter,
    *,
    merge: bool,
    own_ids: frozenset[str] = frozenset(),
) -> dict[str, str]:
    """Fold every relationship of *exporter*'s document that restates another
    into it (see the module docstring), point every reference to a folded
    one's id (an ``Annotation`` subject, another relationship's end, a
    root) at the one kept, and return each folded id mapped to that id.
    *merge*: the document is a fragment merge's (its lines start
    ``Merge:``), else one build's.

    Of one statement the document's own relationship (its id in *own_ids*,
    :attr:`~pitloom.assemble.spdx3._fragments_unify._MergeIndex.own_relationships`)
    is kept first, so a fragment amends the project's edge and its id
    stays; else the lowest id. Neither depends on the order the fragments
    merged in. Repeated until nothing folds: a relationship whose end was a
    folded one can restate another once re-pointed. The pairs the last pass
    kept apart, all in the document, are said, one ``INFO:`` each."""
    id_map: dict[str, str] = {}
    while True:
        folded, apart = _amend_once(exporter, own_ids, merge)
        folded = folded or _join_unscoped(exporter, own_ids, merge)
        if not folded:
            break
        id_map = {old: folded.get(new, new) for old, new in id_map.items()}
        id_map.update(folded)
    for (kept_id, other_id), prop in apart.items():
        say_relationship_both_kept(
            log, spdx_id=kept_id, other_id=other_id, prop=prop, merge=merge
        )
    return id_map
