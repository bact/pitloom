# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What follows an element of the document that takes the id of a later
fragment's. A merge may do this for each element, so each step here takes the
time of what names that one, not of the whole document.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify`
(``_MergeIndex.promote``, which does it),
:mod:`pitloom.assemble.spdx3._fragments_rewrite` (the references of many
elements at once).
"""

from __future__ import annotations

from collections.abc import Iterable

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_rewrite import references_of, rewrite_references
from pitloom.export.spdx3_json import Spdx3JsonExporter

__all__ = ["DroppedFor", "Referrers", "move_registry_records"]


# pylint: disable-next=too-few-public-methods
class Referrers:
    """Which of *objects*, and which places of *roots*, name each id. Read at
    the first :meth:`rename`; it holds while nothing else changes a reference
    of *objects*, or *roots*: the first pass over one fragment."""

    def __init__(self, objects: Iterable[spdx3.SHACLObject], roots: list[str]) -> None:
        self._objects = objects
        self._roots = roots
        self._by_id: dict[str, list[spdx3.SHACLObject]] | None = None
        self._root_at: dict[str, list[int]] = {}

    def rename(self, old_id: str, new_id: str) -> None:
        """Point each reference and root of *old_id* at *new_id*."""
        if self._by_id is None:
            # All of them once: every reference is an id string after it.
            rewrite_references(self._objects, {old_id: new_id})
            self._by_id = {}
            for obj in self._objects:
                for named in {spdx_id for _, spdx_id in references_of(obj)}:
                    self._by_id.setdefault(named, []).append(obj)
            for place, root in enumerate(self._roots):
                self._root_at.setdefault(root, []).append(place)
        else:
            referring = self._by_id.pop(old_id, [])
            rewrite_references(referring, {old_id: new_id})
            self._by_id.setdefault(new_id, []).extend(referring)
        places = self._root_at.pop(old_id, [])
        for place in places:
            self._roots[place] = new_id
        self._root_at.setdefault(new_id, []).extend(places)


class DroppedFor:
    """The ids dropped for each id kept: the maps of a merge from a dropped id
    to the kept one's, read the other way."""

    def __init__(self) -> None:
        self._dropped: dict[str, set[str]] = {}

    def note(self, dropped_id: str, kept_id: str) -> None:
        """A map has, or may have, *dropped_id* -> *kept_id*."""
        self._dropped.setdefault(kept_id, set()).add(dropped_id)

    def follow(self, old_id: str, new_id: str, *maps: dict[str, str]) -> None:
        """Each id that one of *maps* maps to *old_id* is mapped to *new_id*."""
        moved = self._dropped.pop(old_id, set())
        for ids in maps:
            for dropped_id in moved:
                if ids.get(dropped_id) == old_id:
                    ids[dropped_id] = new_id
        self._dropped.setdefault(new_id, set()).update(moved)


def move_registry_records(
    exporter: Spdx3JsonExporter, old_id: str, new_id: str
) -> None:
    """What *exporter* keeps for the ID registry of the element *old_id* is of
    *new_id*, unless *new_id* has a record of its own."""
    non_readers = exporter.registry_non_readers
    if old_id in non_readers:
        non_readers.discard(old_id)
        non_readers.add(new_id)
    keys = exporter.registry_keys
    if old_id in keys:
        keys.setdefault(new_id, keys.pop(old_id))
    hashes = exporter.registry_hashes
    if old_id in hashes:
        hashes.setdefault(new_id, hashes.pop(old_id))
