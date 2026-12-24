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
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_rewrite import rewrite_references
from pitloom.messages.fragment_merges import warn_ambiguous_reference

__all__ = ["IdOwners"]

log = logging.getLogger(__name__)

_ID: Final = "spdxId"


class IdOwners:
    """The elements the inputs of a merge give each id, and what a reference
    of an input that does not hold the id is taken as.

    An element is followed as the object it is folded into, whatever id that
    has in the end. A reference is taken when its input is merged, if the id
    was dropped before (:meth:`point`); else it stays the id, *open*, until
    the element that has the id takes another (:meth:`promoted`), an element
    of the id is folded away (:meth:`settled`) or the merge ends."""

    def __init__(
        self,
        objects: Sequence[spdx3.SHACLObject],
        find: Callable[[str], spdx3.SHACLObject | None],
    ) -> None:
        self._find = find
        self._base = objects
        #: Each id with the element it was first given to, and the others: an
        #: object of the document, or the id of a licence kept.
        self._first: dict[str, spdx3.SHACLObject | str] = {}
        self._others: dict[str, list[spdx3.SHACLObject | str]] = {}
        self._open: set[str] = set()
        self._taken: dict[str, list[spdx3.SHACLObject | str]] = {}
        for obj in objects:
            self.hold(obj)

    def open_fragment(self) -> None:
        """Before a fragment is merged: the ids the base refers to, once."""
        if self._base:
            named: set[str] = set()
            rewrite_references(self._base, {}, mapped_only=True, named=named)
            self._base = ()
            self._open.update(named - self._first.keys())

    def hold(self, obj: spdx3.SHACLObject) -> None:
        """*obj*, with the id its input gives it, is kept in the document."""
        if isinstance(obj, spdx3.Element) and obj.spdxId:
            self.note(str(obj.spdxId), obj)

    def note(self, spdx_id: str, kept: spdx3.SHACLObject | str) -> None:
        """An input's element *spdx_id* is, in the document, *kept*."""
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
        named = set(roots)
        rewrite_references(elements, id_map, named=named)
        foreign = named - own_ids
        self.settled(foreign, id_map)
        self._open.update(foreign - id_map.keys())

    def settled(self, named: Iterable[str], id_map: Mapping[str, str]) -> None:
        """References to the ids *named* are rewritten through *id_map*."""
        for spdx_id in named:
            if spdx_id in id_map:
                kept_id = id_map[spdx_id]
                self._take(spdx_id, self._find(kept_id) or kept_id)

    def promoted(self, old_id: str, survivor: spdx3.SHACLObject) -> None:
        """Every reference to *old_id* follows *survivor*, given another id."""
        if old_id in self._open:
            self._open.remove(old_id)
            self._take(old_id, survivor)

    def _take(self, spdx_id: str, kept: spdx3.SHACLObject | str) -> None:
        self._taken.setdefault(spdx_id, []).append(kept)

    def say(self, folded: Mapping[str, str]) -> None:
        """One ``WARNING:`` for each id referred to that stands for two
        elements or more of the merged document. *folded*: a relationship's
        id with that of the one it is folded into."""

        def final(kept: spdx3.SHACLObject | str) -> str:
            spdx_id = kept if isinstance(kept, str) else str(getattr(kept, _ID))
            return folded.get(spdx_id, spdx_id)

        for spdx_id in sorted(self._others.keys() & {*self._open, *self._taken}):
            taken = [final(one) for one in self._taken.get(spdx_id, ())]
            if spdx_id in self._open and self._find(folded.get(spdx_id, spdx_id)):
                taken.append(final(spdx_id))
            taken = list(dict.fromkeys(taken))
            owners = (self._first[spdx_id], *self._others[spdx_id])
            others = {final(owner) for owner in owners} - {*taken}
            if len(taken) + len(others) > 1:
                warn_ambiguous_reference(
                    log,
                    spdx_id=spdx_id,
                    taken=taken[0],
                    other=taken[1] if len(taken) > 1 else min(others),
                    number=len(taken) + len(others),
                    both=len(taken) > 1,
                )
