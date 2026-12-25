# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What makes two relationships one statement, or two: under one id (two
SBOMs can number their relationships differently) and under two.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (one id) and
:mod:`pitloom.assemble.spdx3._fragments_relationships` (two ids).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from typing import Any, Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_props import (
    _SKIP_MERGE_PROPS,
    COMPLETENESS,
    _class_properties,
    _is_empty,
    _normalize_value,
    is_no_assertion,
)
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.core.relationship_class import LIFECYCLE_TYPES
from pitloom.export.spdx3_json import require_spdx_id

__all__ = [
    "IDENTITY_PROPS",
    "HeldEdges",
    "clashes",
    "differs_in",
    "edge_key",
    "first_clash",
    "moves_to_scope",
    "natural_id",
]

#: The properties of a relationship's identity: equal in two that are one, but
#: for a ``scope`` that one of them does not state.
IDENTITY_PROPS: Final = frozenset({"from_", "relationshipType", "scope", "to"})
#: What is said of a relationship as a whole, its ``scope`` included.
_OF_ITS_SCOPE: Final = (COMPLETENESS, "startTime", "endTime")
#: The types of which two of one id are folded only when their ends are the
#: same: folded, the ``to`` would be a union, and a licence, a base model or a
#: dependency stated of an element that no document states it of.
_NEVER_A_UNION: Final = LIFECYCLE_TYPES | {
    spdx3.RelationshipType.descendantOf,
    spdx3.RelationshipType.hasConcludedLicense,
    spdx3.RelationshipType.hasDeclaredLicense,
}
#: An id's trailing number, compared as a number (:func:`natural_id`).
_TRAILING_NUMBER: Final = re.compile(r"^(.*?)(\d+)$")


def natural_id(spdx_id: str) -> tuple[str, int, str]:
    """*spdx_id* in natural order: the text before a trailing number, the
    number as an ``int``, then the whole id (``-9`` before ``-10``)."""
    match = _TRAILING_NUMBER.match(spdx_id)
    if match is None:
        return spdx_id, -1, spdx_id
    return match.group(1), int(match.group(2)), spdx_id


def edge_key(
    rel: spdx3.Relationship, surviving: Callable[[str], str] = str
) -> tuple[Any, ...]:
    """What makes two relationships one statement; the ``scope`` last. Each
    end by its *surviving* id."""
    from_, *to = (surviving(str(_endpoint_id(end))) for end in (rel.from_, *rel.to))
    return (
        type(rel).__name__,
        from_,
        str(rel.relationshipType),
        frozenset(to),
        str(getattr(rel, "scope", None) or ""),
    )


def _weak(prop: str, value: Any) -> bool:
    """Whether *value* of *prop* states nothing: empty, or the
    ``noAssertion`` completeness."""
    return _is_empty(value) or (prop == COMPLETENESS and is_no_assertion(value))


def clashes(prop: str, a: Any, b: Any) -> bool:
    """Whether *a* and *b* are two single values of *prop*; a comment and a
    list never clash."""
    if prop == "comment":
        return False
    if isinstance(a, spdx3.ListProxy) or isinstance(b, spdx3.ListProxy):
        return False
    if _weak(prop, a) or _weak(prop, b):
        return False
    return bool(_normalize_value(a) != _normalize_value(b))


def moves_to_scope(one: spdx3.Relationship, other: spdx3.Relationship) -> str | None:
    """The first property that *one* and *other*, one edge, cannot have in one
    statement as only one of them states a ``scope``: what the other alone
    states, nobody states of that scope. ``None`` when nothing keeps the scope
    from being the edge's."""
    unscoped, scoped = one, other
    if getattr(one, "scope", None):
        unscoped, scoped = other, one
    for prop in _OF_ITS_SCOPE:
        value = getattr(unscoped, prop, None)
        if not _weak(prop, value) and _normalize_value(value) != _normalize_value(
            getattr(scoped, prop, None)
        ):
            return prop
    return None


def first_clash(
    kept: spdx3.Relationship, other: spdx3.Relationship, skip: frozenset[str]
) -> str | None:
    """The first property (by name), none of *skip*, of which the two state
    two single values (:func:`clashes`)."""
    for prop in sorted(_class_properties(kept)):
        if prop in _SKIP_MERGE_PROPS or prop in IDENTITY_PROPS or prop in skip:
            continue
        if clashes(prop, getattr(kept, prop, None), getattr(other, prop, None)):
            return prop
    return None


def differs_in(
    held: spdx3.SHACLObject,
    obj: spdx3.SHACLObject,
    id_map: Mapping[str, str],
    held_id: Callable[[str], str],
) -> str | None:
    """What makes *held* and *obj*, two elements of one id, two
    statements: another ``relationshipType``, and for two relationships of
    :data:`_NEVER_A_UNION` the first of ``from``, ``to`` (*obj*'s ends through
    *id_map*, *held*'s through *held_id*, as it may name an id dropped since)
    and ``scope`` that differs, or what :func:`moves_to_scope` finds where only
    one states a ``scope``. ``None`` for any others: a second ``from`` of a
    ``contains`` is a conflict of one relationship."""
    if not (
        isinstance(held, spdx3.Relationship) and isinstance(obj, spdx3.Relationship)
    ):
        return None
    _, held_from, held_type, held_to, held_scope = edge_key(held, held_id)
    _, from_, rel_type, to, scope = edge_key(obj, lambda i: id_map.get(i, i))
    if held_type != rel_type:
        return "relationshipType"
    if rel_type not in _NEVER_A_UNION:
        return None
    for prop, same in (
        ("from", held_from == from_),
        ("to", held_to == to),
        ("scope", held_scope == scope or not (held_scope and scope)),
    ):
        if not same:
            return prop
    return None if held_scope == scope else moves_to_scope(held, obj)


def _from(rel: spdx3.SHACLObject) -> str | None:
    return _endpoint_id(rel.from_) if isinstance(rel, spdx3.Relationship) else None


class HeldEdges:
    """The relationships of the merged document, for one of a fragment whose
    id another one holds (:func:`differs_in`). *held_id*: as for
    :func:`differs_in`. *is_ours*: whether Pitloom concluded the licence of a
    relationship."""

    def __init__(
        self,
        held_id: Callable[[str], str],
        is_ours: Callable[[spdx3.Relationship], bool],
    ) -> None:
        self._held_id = held_id
        self._is_ours = is_ours
        self._renamed: list[tuple[str, str, bool]] = []
        self.open_fragment((), (), {})

    def open_fragment(
        self,
        held: Iterable[spdx3.SHACLObject],
        objects: Iterable[spdx3.SHACLObject],
        id_map: Mapping[str, str],
    ) -> None:
        """Start a fragment of *objects* that finds the document as *held*.
        *id_map*: as for :func:`differs_in`, read when one is looked up."""
        self._held = tuple(held)
        self._id_map = id_map
        self._by_key: dict[tuple[Any, ...], list[spdx3.Relationship]] | None = None
        self._stated = {
            require_spdx_id(o): o for o in objects if isinstance(o, spdx3.Relationship)
        }
        self._restated: set[int] = set()

    def _is_free(self, held: spdx3.Relationship) -> bool:
        """Whether no other relationship of the fragment is folded into *held*,
        by its id or through :meth:`find`: two of them can conflict."""
        own = self._stated.get(require_spdx_id(held))
        return id(held) not in self._restated and (
            own is None
            or differs_in(held, own, self._id_map, self._held_id) is not None
        )

    def find(self, obj: spdx3.SHACLObject) -> spdx3.Relationship | None:
        """The held relationship that *obj*, whose id another one holds,
        restates: a merge gave it another id before. None for the type
        ``other``, which does not say what it is, and for one of the two that
        Pitloom concluded: only that one gives way to another conclusion."""
        if (
            not isinstance(obj, spdx3.Relationship)
            or obj.relationshipType == spdx3.RelationshipType.other
        ):
            return None
        if self._by_key is None:
            self._by_key = {}
            rels = [o for o in self._held if isinstance(o, spdx3.Relationship)]
            for rel in sorted(rels, key=lambda r: natural_id(require_spdx_id(r))):
                self._by_key.setdefault(edge_key(rel, self._held_id), []).append(rel)
        key = edge_key(obj, lambda i: self._id_map.get(i, i))
        for held in self._by_key.get(key, ()):
            if (
                first_clash(held, obj, frozenset()) is None
                and self._is_ours(held) == self._is_ours(obj)
                and self._is_free(held)
            ):
                return self.take(held)
        return None

    def take(self, held: spdx3.Relationship | None) -> spdx3.Relationship | None:
        """*held*, for one relationship of the fragment to be folded into; None
        for a second one: the two can conflict."""
        if held is None or id(held) in self._restated:
            return None
        self._restated.add(id(held))
        return held

    def renamed(self, old_id: str, new_id: str, *, of_two: bool = False) -> None:
        """Note that a relationship of *old_id*, another than the one that
        holds it, is kept as *new_id*; *of_two*: as the two are from two elements
        that had one id (:mod:`pitloom.assemble.spdx3._fragments_sources`)."""
        self._renamed.append((old_id, new_id, of_two))

    def said(
        self, folded: Mapping[str, str], document: Mapping[str, spdx3.SHACLObject]
    ) -> Iterator[tuple[str, str, str]]:
        """The two ids and the property that differs, of each pair of
        :meth:`renamed` that is still two in the finished *document* (its
        elements by id). *folded*: the ids folded since, each with the kept
        one's. Two that now differ in no more than a value are left to the
        fold that kept them apart, which says so."""
        for old_id, new_id, of_two in self._renamed:
            kept_id = folded.get(old_id, old_id)
            pair = document.get(kept_id), document.get(new_id)
            if pair[0] is None or pair[1] is None:
                continue
            prop = differs_in(pair[0], pair[1], {}, str)
            if prop is None and of_two and _from(pair[0]) != _from(pair[1]):
                prop = "from"
            if prop:
                yield kept_id, new_id, prop
