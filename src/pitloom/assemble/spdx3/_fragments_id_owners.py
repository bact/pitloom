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
from collections.abc import Callable, Container, Iterable, Mapping, Sequence

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_rewrite import rewrite_references
from pitloom.messages.fragment_merges import warn_ambiguous_reference

__all__ = ["IdOwners"]

log = logging.getLogger(__name__)


class IdOwners:
    """The elements the inputs of a merge give each id, and the ids an input
    refers to without holding them. An element is followed as the object it
    is folded into, so what is said does not depend on the order."""

    def __init__(self, objects: Sequence[spdx3.SHACLObject]) -> None:
        #: Each id with the element it was first given to, and the others: an
        #: object of the document, or the id of a licence kept.
        self._first: dict[str, spdx3.SHACLObject | str] = {}
        self._others: dict[str, list[spdx3.SHACLObject | str]] = {}
        self._cited: set[str] = set()
        self._base = objects
        for obj in objects:
            if isinstance(obj, spdx3.Element) and obj.spdxId:
                self.note(str(obj.spdxId), obj)

    def open_fragment(self) -> None:
        """Before a fragment is merged: the ids the base refers to, once."""
        if self._base:
            named: set[str] = set()
            rewrite_references(self._base, {}, mapped_only=True, named=named)
            self._base = ()
            self.cite(named, self._first.keys())

    def note(self, spdx_id: str, kept: spdx3.SHACLObject | str) -> None:
        """An input's element *spdx_id* is, in the document, *kept*."""
        if self._first.setdefault(spdx_id, kept) is not kept:
            self._others.setdefault(spdx_id, []).append(kept)

    def cite(self, named: Iterable[str], own_ids: Container[str]) -> None:
        """An input that holds *own_ids* refers to the ids *named*."""
        self._cited.update(one for one in named if one not in own_ids)

    def say(self, taken_as: Callable[[str], str], folded: Mapping[str, str]) -> None:
        """One ``WARNING:`` for each id referred to that stands for two
        elements or more of the merged document. *taken_as*: the id of the
        element a reference to an id is taken as; *folded*: a relationship's
        id with that of the one it is folded into."""

        def final(kept: spdx3.SHACLObject | str) -> str:
            spdx_id = kept if isinstance(kept, str) else str(kept.spdxId)
            return folded.get(spdx_id, spdx_id)

        for spdx_id in sorted(self._cited & self._others.keys()):
            owners = (self._first[spdx_id], *self._others[spdx_id])
            taken = final(taken_as(spdx_id))
            others = dict.fromkeys(final(owner) for owner in owners)
            others.pop(taken, None)
            if others:
                warn_ambiguous_reference(
                    log,
                    spdx_id=spdx_id,
                    taken=taken,
                    other=min(others),
                    number=len(others) + 1,
                )
