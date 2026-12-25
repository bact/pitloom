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

from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._fragments_renamed import RenamedIds
from pitloom.assemble.spdx3._fragments_rewrite import references_of, rewrite_references
from pitloom.messages.fragment_merges import warn_ambiguous_reference

__all__ = ["IdOwners"]

log = logging.getLogger(__name__)

_ID: Final = "spdxId"
#: An element of the document, or the id of a licence kept.
_Kept: TypeAlias = "spdx3.SHACLObject | str"


class _Place(NamedTuple):
    """Where a reference is: the *field* of an element (or of an object nested
    in it), or the roots of an input's envelopes (*holder* is ``None``)."""

    holder: spdx3.Element | None
    field: str


_ROOTS: Final = _Place(None, "rootElement")


def _references(objects: Iterable[spdx3.SHACLObject]) -> list[tuple[str, _Place]]:
    """Each id the elements of *objects* refer to, with where. An object with
    no id is read in each element that holds it, not by itself: a
    ``CreationInfo`` no element holds is not written."""
    return [
        (spdx_id, _Place(obj, field))
        for obj in objects
        if isinstance(obj, spdx3.Element)
        for field, spdx_id in sorted(references_of(obj))
    ]


def _final(kept: _Kept, ids: RenamedIds) -> str:
    """The id in the finished document of *kept*, by *ids*, what those of the
    relationships and records folded since became."""
    spdx_id = kept if isinstance(kept, str) else str(getattr(kept, _ID))
    spdx_id = ids.relationships.get(spdx_id, spdx_id)
    return ids.replaced.get(spdx_id, spdx_id)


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
        #: Each id referred to, with where; and what each was taken as.
        self._open: dict[str, list[_Place]] = {}
        self._taken: dict[str, list[tuple[_Kept, _Place]]] = {}
        for obj in objects:
            self.hold(obj)

    def open_fragment(self) -> None:
        """Before a fragment is merged: the ids the base refers to, once."""
        base, self._base = self._base, ()
        for spdx_id, place in _references(base):
            if spdx_id not in self._first:
                self._open.setdefault(spdx_id, []).append(place)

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
        named = [(root, _ROOTS) for root in roots] + _references(elements)
        rewrite_references(elements, id_map)
        for spdx_id, place in named:
            if spdx_id in own_ids:
                continue
            if spdx_id in id_map:
                self._take(spdx_id, self._kept(id_map[spdx_id]), [place])
            else:
                self._open.setdefault(spdx_id, []).append(place)

    def settle(
        self, objects: Iterable[spdx3.SHACLObject], gone: dict[str, str]
    ) -> None:
        """Rewrite the references of *objects* of the document to an id of
        *gone*, dropped since they were made."""
        objects = list(objects)
        rewrite_references(objects, gone, mapped_only=True)
        self._settled({id(obj) for obj in objects}, gone)

    def settle_roots(self, gone: Mapping[str, str]) -> None:
        """The roots of the fragments are rewritten through *gone*."""
        self._settled({id(None)}, gone)

    def _settled(self, rewritten: set[int], gone: Mapping[str, str]) -> None:
        for spdx_id in gone.keys() & self._open.keys():
            left: list[_Place] = []
            for place in self._open.pop(spdx_id):
                if id(self._in_document(place.holder)) in rewritten:
                    self._take(spdx_id, self._kept(gone[spdx_id]), [place])
                else:
                    left.append(place)
            if left:
                self._open[spdx_id] = left

    def promoted(self, old_id: str, survivor: spdx3.SHACLObject) -> None:
        """Every reference to *old_id* follows *survivor*, given another id."""
        self._take(old_id, survivor, self._open.pop(old_id, ()))

    def _kept(self, spdx_id: str) -> _Kept:
        return self._find(spdx_id) or spdx_id

    def _in_document(self, holder: spdx3.Element | None) -> _Kept | None:
        """What *holder* is in the document: itself, or what it is folded into."""
        return self._into[id(holder)][1] if id(holder) in self._into else holder

    def about(self, obj: spdx3.SHACLObject, ids: RenamedIds) -> str:
        """The id in the finished document of what *obj*, of an input, tells
        of: the subject of an Annotation, else the element itself. *ids*: as
        for :meth:`say`."""
        kept = self._into[id(obj)][1] if id(obj) in self._into else obj
        if isinstance(kept, spdx3.Annotation):
            return _final(str(_endpoint_id(kept.subject)), ids)
        return _final(kept, ids)

    def _take(self, spdx_id: str, kept: _Kept, places: Iterable[_Place]) -> None:
        taken = self._taken.setdefault(spdx_id, [])
        taken.extend((kept, place) for place in places)

    def say(
        self,
        objects: Iterable[spdx3.SHACLObject],
        ids: RenamedIds,
        roots: Iterable[str],
    ) -> None:
        """One ``WARNING:`` for each id referred to that stands for two
        elements or more of the finished document: *objects*, rooting
        *roots*. *ids*: what the ids of the relationships and records folded
        since became. An element that went, and a reference that its field no
        longer holds, are not said."""
        ambiguous = self._others.keys() & {*self._open, *self._taken}
        if not ambiguous:
            return
        held = {str(o.spdxId): o for o in objects if isinstance(o, spdx3.Element)}
        read: dict[str, set[tuple[str, str]]] = {
            "": {(_ROOTS.field, root) for root in roots}
        }

        def final(kept: _Kept) -> str:
            return _final(kept, ids)

        def stands(kept_id: str, place: _Place) -> bool:
            holder = self._in_document(place.holder)
            holder_id = "" if holder is None else final(holder)
            if holder_id not in read:
                found = held.get(holder_id)
                read[holder_id] = references_of(found) if found else set()
            return kept_id in held and (place.field, kept_id) in read[holder_id]

        for spdx_id in sorted(ambiguous):
            references = [
                *((final(kept), at) for kept, at in self._taken.get(spdx_id, ())),
                *((final(spdx_id), at) for at in self._open.get(spdx_id, ())),
            ]
            taken = list(
                dict.fromkeys(one for one, at in references if stands(one, at))
            )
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
