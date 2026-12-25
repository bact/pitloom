# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The relationships of a merge whose ``from`` had one id in two inputs, and is
two elements in the document.

Folded by their own id, what one states of its element would be stated of the
other's, and lost for its own.

See also: :mod:`pitloom.assemble.spdx3._fragments_refs` (the ends of a
relationship) and :mod:`pitloom.assemble.spdx3._fragments_unify` (the merge).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_one_edge import differs_in
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id

__all__ = ["RelationshipSources"]


class RelationshipSources:
    """The id each relationship's input gives its ``from``. *held_id*: the id
    of the element the document names by an id."""

    def __init__(
        self, objects: Iterable[spdx3.SHACLObject], held_id: Callable[[str], str]
    ) -> None:
        self._held_id = held_id
        self._id_map: Mapping[str, str] = {}
        #: Of the current fragment's relationships, by object id.
        self._own: dict[int, str] = {}
        #: Of the document's, by object id: of each folded into it too.
        self._stated: dict[int, set[str]] = {}
        #: The relationships given another id, by the one they had.
        self._renamed: dict[str, list[spdx3.Relationship]] = {}
        self.open_fragment(objects, {})
        for obj, source in self._own.items():
            self._stated[obj] = {source}

    def open_fragment(
        self, objects: Iterable[spdx3.SHACLObject], id_map: Mapping[str, str]
    ) -> None:
        """Read *objects*, before any is renamed; *id_map*: what each id of
        theirs that is dropped becomes."""
        self._id_map = id_map
        self._own = {
            id(obj): _endpoint_id(obj.from_) or ""
            for obj in objects
            if isinstance(obj, spdx3.Relationship)
        }

    def _same_source(self, held: spdx3.Relationship, obj: spdx3.Relationship) -> bool:
        source = _endpoint_id(obj.from_) or ""
        return self._id_map.get(source, source) == self._held_id(
            _endpoint_id(held.from_) or ""
        )

    def differ(self, held: spdx3.SHACLObject, obj: spdx3.SHACLObject) -> bool:
        """Whether *held*, of the document, and the fragment's *obj* are
        relationships from two elements their inputs give one id."""
        return (
            isinstance(held, spdx3.Relationship)
            and isinstance(obj, spdx3.Relationship)
            and self._own.get(id(obj)) in self._stated.get(id(held), ())
            and not self._same_source(held, obj)
        )

    def find_renamed(self, obj: spdx3.SHACLObject) -> spdx3.Relationship | None:
        """The relationship of the document that had *obj*'s id and class and is
        from the same element: *obj* once more."""
        if not isinstance(obj, spdx3.Relationship):
            return None
        renamed = self._renamed.get(str(obj.spdxId), ())
        for one in renamed:
            if (
                type(one) is type(obj)
                and self._same_source(one, obj)
                and not differs_in(one, obj, self._id_map, self._held_id)
            ):
                return one
        return None

    def note(self, survivor: spdx3.SHACLObject, obj: spdx3.SHACLObject) -> None:
        """Record that *obj* is folded into *survivor*, or kept (itself)."""
        if id(obj) in self._own:
            self._stated.setdefault(id(survivor), set()).add(self._own[id(obj)])

    def renamed(self, old_id: str, obj: spdx3.SHACLObject) -> None:
        """Record that *obj*, kept, had *old_id*."""
        if isinstance(obj, spdx3.Relationship):
            self._renamed.setdefault(old_id, []).append(obj)
