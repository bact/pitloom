# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An id that two inputs of a merge give two elements, and that another input
refers to: which of the two it means cannot be told.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (which element a
reference is taken as) and :mod:`pitloom.assemble.spdx3._fragments_ids` (the
new id of an element whose id another holds).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Final, NamedTuple, TypeAlias

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_renamed import RenamedIds
from pitloom.assemble.spdx3._fragments_rewrite import references_of, rewrite_references
from pitloom.messages.fragment_merges import warn_ambiguous_reference

__all__ = ["IdOwners"]

log = logging.getLogger(__name__)

_ID: Final = "spdxId"
#: An element of the document, or the id of a licence kept.
_Kept: TypeAlias = "spdx3.SHACLObject | str"


class _Reference(NamedTuple):
    """A reference of *holder* (``None``: of an envelope's roots) that was
    taken as the element *kept*."""

    kept: _Kept
    holder: spdx3.SHACLObject | None


class IdOwners:
    """The elements the inputs of a merge give each id, and what a reference
    of an input that does not hold the id is taken as.

    An element is followed as the object it is folded into, whatever id that
    has in the end. A reference is taken when its input is merged, if the id
    was dropped before (:meth:`point`); else it stays the id, *open*, until
    the element that has the id takes another (:meth:`promoted`), an element
    of the id is folded away (:meth:`settled`) or the merge ends. What is
    said of it is what the finished document holds (:meth:`say`)."""

    def __init__(
        self,
        objects: Sequence[spdx3.SHACLObject],
        find: Callable[[str], spdx3.SHACLObject | None],
    ) -> None:
        self._find = find
        self._base = objects
        #: Each id with the element it was first given to, and the others: an
        #: object of the document, or the id of a licence kept.
        self._first: dict[str, _Kept] = {}
        self._others: dict[str, list[_Kept]] = {}
        #: Each element folded away, by object id, with the one kept.
        self._into: dict[int, tuple[spdx3.SHACLObject, _Kept]] = {}
        #: Each id referred to, with what holds the reference; and taken.
        self._open: dict[str, list[spdx3.SHACLObject | None]] = {}
        self._taken: dict[str, list[_Reference]] = {}
        for obj in objects:
            self.hold(obj)

    def open_fragment(self) -> None:
        """Before a fragment is merged: the ids the base refers to, once."""
        base, self._base = self._base, ()
        for obj in base:
            for spdx_id in references_of(obj) - self._first.keys():
                self._open.setdefault(spdx_id, []).append(obj)

    def hold(self, obj: spdx3.SHACLObject) -> None:
        """*obj*, with the id its input gives it, is kept in the document."""
        if isinstance(obj, spdx3.Element) and obj.spdxId:
            self._note(str(obj.spdxId), obj)

    def fold(self, spdx_id: str, obj: spdx3.SHACLObject, kept: _Kept) -> None:
        """*obj*, *spdx_id* in its input, is *kept* in the document."""
        self._into[id(obj)] = (obj, kept)
        self._note(spdx_id, kept)

    def _note(self, spdx_id: str, kept: _Kept) -> None:
        if self._first.setdefault(spdx_id, kept) is not kept:
            self._others.setdefault(spdx_id, []).append(kept)

    def point(
        self,
        elements: Iterable[spdx3.SHACLObject],
        roots: Iterable[str],
        own_ids: set[str],
        id_map: dict[str, str],
    ) -> None:
        """Point the references of *elements*, of an input that holds
        *own_ids*, at the elements kept (*id_map*), and note the others it
        refers to; *roots*: those its envelopes name, not rewritten here."""
        elements = list(elements)
        named: list[tuple[spdx3.SHACLObject | None, set[str]]] = [(None, set(roots))]
        named += [(obj, references_of(obj)) for obj in elements]
        rewrite_references(elements, id_map)
        for holder, ids in named:
            for spdx_id in ids - own_ids:
                if spdx_id in id_map:
                    self._take(spdx_id, self._kept(id_map[spdx_id]), [holder])
                else:
                    self._open.setdefault(spdx_id, []).append(holder)

    def settled(
        self, objects: Iterable[spdx3.SHACLObject], gone: Mapping[str, str]
    ) -> None:
        """The references of *objects* are rewritten through *gone*."""
        waiting = gone.keys() & self._open.keys()
        rewritten = {id(obj) for obj in objects} if waiting else set()
        for spdx_id in waiting:
            left: list[spdx3.SHACLObject | None] = []
            for holder in self._open.pop(spdx_id):
                if id(self._in_document(holder)) in rewritten:
                    self._take(spdx_id, self._kept(gone[spdx_id]), [holder])
                else:
                    left.append(holder)
            if left:
                self._open[spdx_id] = left

    def promoted(self, old_id: str, survivor: spdx3.SHACLObject) -> None:
        """Every reference to *old_id* follows *survivor*, given another id."""
        self._take(old_id, survivor, self._open.pop(old_id, ()))

    def _kept(self, spdx_id: str) -> _Kept:
        return self._find(spdx_id) or spdx_id

    def _in_document(self, holder: spdx3.SHACLObject | None) -> _Kept | None:
        """What *holder* is in the document: itself, or what it is folded into."""
        return self._into[id(holder)][1] if id(holder) in self._into else holder

    def _take(
        self,
        spdx_id: str,
        kept: _Kept,
        holders: Iterable[spdx3.SHACLObject | None],
    ) -> None:
        taken = self._taken.setdefault(spdx_id, [])
        taken.extend(_Reference(kept, holder) for holder in holders)

    def say(
        self,
        objects: Iterable[spdx3.SHACLObject],
        ids: RenamedIds,
        roots: Iterable[str],
    ) -> None:
        """One ``WARNING:`` for each id referred to that stands for two
        elements or more of the finished document: *objects*, rooting
        *roots*. *ids*: what the ids of the relationships and records folded
        since became. An element that went, and a reference that no more is
        where it was made, are not said."""
        ambiguous = self._others.keys() & {*self._open, *self._taken}
        if not ambiguous:
            return
        held = {str(o.spdxId): o for o in objects if isinstance(o, spdx3.Element)}
        rooted = {*roots}

        def final(kept: _Kept) -> str:
            spdx_id = kept if isinstance(kept, str) else str(getattr(kept, _ID))
            spdx_id = ids.relationships.get(spdx_id, spdx_id)
            return ids.replaced.get(spdx_id, spdx_id)

        def stands(reference: _Reference) -> bool:
            holder = self._in_document(reference.holder)
            obj = None if holder is None else held.get(final(holder))
            named = references_of(obj) if obj else rooted if holder is None else set()
            return final(reference.kept) in named & held.keys()

        for spdx_id in sorted(ambiguous):
            references = [
                *self._taken.get(spdx_id, ()),
                *(_Reference(spdx_id, one) for one in self._open.get(spdx_id, ())),
            ]
            taken = list(dict.fromkeys(final(r.kept) for r in references if stands(r)))
            owners = (self._first[spdx_id], *self._others[spdx_id])
            others = {final(owner) for owner in owners} & held.keys() - {*taken}
            if taken and len(taken) + len(others) > 1:
                warn_ambiguous_reference(
                    log,
                    spdx_id=spdx_id,
                    taken=taken[0],
                    other=taken[1] if len(taken) > 1 else min(others),
                    number=len(taken) + len(others),
                    both=len(taken) > 1,
                )
