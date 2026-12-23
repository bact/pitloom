# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One relationship stated twice in a document: amended, not dropped.

Two relationships are one statement when they share the class, ``from``,
``relationshipType``, the set of ``to`` and (a lifecycle-scoped one) the
``scope``: a build-time and a runtime ``dependsOn`` stay two. Of one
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

The type ``other`` says nothing about what the relationship is; its
``comment``, ``name``, ``description`` and ``summary`` do. Two ``other``
relationships are one statement only when all four are equal (an absent or
empty one differs from a stated one), so their comments are never joined.
(Under one ``spdxId`` they are one element, not two relationships.)

See also: :mod:`pitloom.assemble.spdx3.fragments` (the merge) and
:func:`pitloom.assemble.spdx3._document_finish.finish_built_document`
(every builder's last step), which both call :func:`amend_relationships`.
"""

from __future__ import annotations

import logging
import re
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
from pitloom.assemble.spdx3._fragments_unify import (
    _canonical_merge_key,
    rewrite_references,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.messages.fragment_merges import (
    say_relationship_both_kept,
    say_relationship_comments_joined,
)

log = logging.getLogger(__name__)

#: The properties of a relationship's identity (equal within a group).
_IDENTITY_PROPS: Final = frozenset({"from_", "relationshipType", "scope", "to"})
#: The properties that say what an ``other`` relationship is.
_OTHER_SAYS: Final = frozenset({"comment", "description", "name", "summary"})
#: An id's trailing number, compared as a number (:func:`_natural_id`).
_TRAILING_NUMBER: Final = re.compile(r"^(.*?)(\d+)$")
#: The pairs of ids (kept, other) whose ``INFO:`` is said, so a pass that
#: groups them again does not say it twice.
_Said: TypeAlias = set[tuple[str, str]]


def _natural_id(spdx_id: str) -> tuple[str, int, str]:
    """*spdx_id* in natural order: the text before a trailing number, the
    number as an ``int``, then the whole id (``-9`` before ``-10``)."""
    match = _TRAILING_NUMBER.match(spdx_id)
    if match is None:
        return spdx_id, -1, spdx_id
    return match.group(1), int(match.group(2)), spdx_id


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
    return _is_empty(value) or (prop == COMPLETENESS and is_no_assertion(value))


def _said_value(prop: str, value: Any) -> str:
    """*value* of one of :data:`_OTHER_SAYS`, absent as empty, a comment in
    the form a fold would leave it
    (:func:`~pitloom.assemble.spdx3._fragments_flip.one_comment_form`)."""
    text = str(value or "")
    return one_comment_form(text) if prop == "comment" else text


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


def _first_conflict(kept: spdx3.Relationship, other: spdx3.Relationship) -> str | None:
    """The first property (by name) that makes *kept* and *other* (one
    identity) two statements, or ``None``: one both state with two single
    values (:func:`_clashes`); for the type ``other`` also one of
    :data:`_OTHER_SAYS` that differs, stated by one side only included."""
    says = (
        _OTHER_SAYS
        if kept.relationshipType == spdx3.RelationshipType.other
        else frozenset()
    )
    for prop in sorted(_class_properties(kept)):
        if prop in _SKIP_MERGE_PROPS or prop in _IDENTITY_PROPS:
            continue
        a, b = getattr(kept, prop, None), getattr(other, prop, None)
        if prop in says:
            if _said_value(prop, a) != _said_value(prop, b):
                return prop
        elif _clashes(prop, a, b):
            return prop
    return None


def _fold(kept: spdx3.Relationship, other: spdx3.Relationship, merge: bool) -> None:
    """Fold *other* into *kept* (no conflict between them); one ``INFO:``
    when *kept*'s comment gains a part of *other*'s."""
    mine = kept.comment
    _merge_properties(kept, other, _IDENTITY_PROPS)
    kept_id, other_id = require_spdx_id(kept), require_spdx_id(other)
    if not _is_empty(mine) and kept.comment != mine:
        say_relationship_comments_joined(
            log, spdx_id=kept_id, other_id=other_id, merge=merge
        )
    else:
        log.debug("Relationship %s restates %s; one kept.", other_id, kept_id)


def _amend_group(
    rels: list[spdx3.Relationship], id_map: dict[str, str], said: _Said, merge: bool
) -> None:
    """Fold each of *rels* (one statement, kept first) into the first kept
    one it does not conflict with, noting its id in *id_map*; keep it
    apart, with one ``INFO:`` per pair in *said*, when it conflicts with
    every kept one."""
    kept: list[spdx3.Relationship] = [rels[0]]
    for rel in rels[1:]:
        clashes = [(k, _first_conflict(k, rel)) for k in kept]
        target = next((k for k, prop in clashes if prop is None), None)
        if target is None:
            first, prop = clashes[0]  # rel clashes with every kept one
            pair = require_spdx_id(first), require_spdx_id(rel)
            if pair not in said:
                said.add(pair)
                say_relationship_both_kept(
                    log,
                    spdx_id=pair[0],
                    other_id=pair[1],
                    prop=prop or "",
                    merge=merge,
                )
            kept.append(rel)
            continue
        _fold(target, rel, merge)
        id_map[require_spdx_id(rel)] = require_spdx_id(target)


def _amend_once(
    exporter: Spdx3JsonExporter, own_ids: frozenset[str], said: _Said, merge: bool
) -> dict[str, str]:
    """One pass of :func:`amend_relationships`: each folded id mapped to
    the id of the one kept; the folded ones removed and every reference
    re-pointed."""

    def order(rel: spdx3.Relationship) -> tuple[Any, ...]:
        spdx_id = require_spdx_id(rel)
        return spdx_id not in own_ids, _natural_id(spdx_id), _canonical_merge_key(rel)

    rels = [o for o in exporter.object_set.objects if isinstance(o, spdx3.Relationship)]
    groups: dict[tuple[Any, ...], list[spdx3.Relationship]] = {}
    for rel in sorted(rels, key=order):
        groups.setdefault(_edge_key(rel), []).append(rel)
    id_map: dict[str, str] = {}
    for group in groups.values():
        if len(group) > 1:
            _amend_group(group, id_map, said, merge)
    if id_map:
        objects = exporter.object_set.objects
        for obj in [o for o in objects if getattr(o, "spdxId", None) in id_map]:
            objects.remove(obj)
        rewrite_references(objects, id_map)
        exporter.object_set.create_index()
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
    folded one can restate another once re-pointed; each pair kept apart
    is said once."""
    id_map: dict[str, str] = {}
    said: _Said = set()
    while folded := _amend_once(exporter, own_ids, said, merge):
        id_map = {old: folded.get(new, new) for old, new in id_map.items()}
        id_map.update(folded)
    return id_map
