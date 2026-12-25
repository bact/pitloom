# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The elements of a merged SPDX 3 document by their SHA-256 digests.

An element is found by any of its digests, and by one that another element of
the merge states beside it: a lock file's hash of a wheel and the Merkle root
of its files are of one wheel when a third SBOM states both. All the inputs
are read for that before the first merges (:meth:`HashIndex.join`), so the
order they merge in does not matter.

See also: :mod:`pitloom.assemble.spdx3._fragments_hashes` (what two digests
say of two elements) and :mod:`pitloom.assemble.spdx3._fragments_unify` (the
merge).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import Final, cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_hashes import (
    Digest,
    digests_of,
    one_content,
)
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.messages.fragment_merges import warn_hash_conflict

__all__ = ["HASHABLE_TYPES", "HashIndex", "NamedDigests"]

log = logging.getLogger(__name__)

#: The types unified by digest.
HASHABLE_TYPES: Final[tuple[type, ...]] = (
    spdx3.software_File,
    spdx3.dataset_DatasetPackage,
    spdx3.software_Package,
)


def _sha256s(obj: spdx3.SHACLObject) -> list[Digest]:
    return [d for d in digests_of(obj) if d.algorithm == "sha256"]


class NamedDigests:
    """The SHA-256 digests of the elements of a document, by type and name."""

    def __init__(self) -> None:
        #: By what they are of, the two smallest: the smallest that is not a
        #: given one is in them.
        self._held: dict[tuple[type, str], dict[str, list[str]]] = {}

    def note(self, obj: spdx3.Element) -> None:
        """Add the digests of *obj*, an element of the document."""
        if obj.name:
            held = self._held.setdefault((type(obj), str(obj.name)), {})
            for digest in _sha256s(obj):
                of_it = held.get(digest.of, ())
                held[digest.of] = sorted({*of_it, digest.value})[:2]

    def warn_if_other(self, obj: spdx3.Element) -> None:
        """Log a warning when an element noted shares the type and ``name`` of
        *obj*, and states another digest of what one of *obj*'s is of: of
        several, the smallest is named, as the elements of a document have no
        order."""
        held = self._held.get((type(obj), str(obj.name or "")), {})
        for digest in _sha256s(obj):
            others = [one for one in held.get(digest.of, ()) if one != digest.value]
            if others:
                warn_hash_conflict(
                    log,
                    spdx_id=require_spdx_id(obj),
                    element_type=type(obj).__name__,
                    name=str(obj.name),
                    digest=digest.value,
                    other_digest=others[0],
                )
                return


class HashIndex:
    """The elements of the merged document by SHA-256, and their names."""

    def __init__(self) -> None:
        #: Each digest an element states beside another, with the one that
        #: stands for the group (:meth:`_group`), by type.
        self._joined: dict[tuple[str, str], str] = {}
        #: The elements of a group: more than one only when they are not of
        #: one content.
        self._held: dict[tuple[str, str], list[spdx3.Element]] = {}
        self._names = NamedDigests()

    def _group(self, type_name: str, value: str) -> tuple[str, str]:
        first = value
        while (into := self._joined.get((type_name, value), value)) != value:
            value = into
        if first != value:
            self._joined[type_name, first] = value
        return type_name, value

    def join(self, objects: Iterable[spdx3.SHACLObject]) -> None:
        """Read which digests each of *objects*, the elements of an input,
        states of one content. Before the first element is added."""
        for obj in objects:
            if not isinstance(obj, HASHABLE_TYPES):
                continue
            name = type(obj).__name__
            groups = sorted({self._group(name, d.value) for d in _sha256s(obj)})
            for group in groups[1:]:
                self._joined[group] = groups[0][1]

    def add(self, obj: spdx3.SHACLObject) -> None:
        """Index *obj*, an element of the document, by the digests it has now."""
        if not isinstance(obj, HASHABLE_TYPES):
            return
        element = cast(spdx3.Element, obj)
        for digest in _sha256s(obj):
            group = self._group(type(obj).__name__, digest.value)
            held = self._held.setdefault(group, [])
            if not any(one is obj or one_content(one, obj) for one in held):
                held.append(element)
        self._names.note(element)

    def find(self, obj: spdx3.Element) -> spdx3.Element | None:
        """The element of the document that is of *obj*'s content, by the
        first digest of *obj* that tells."""
        for digest in _sha256s(obj):
            for held in self._held.get(
                self._group(type(obj).__name__, digest.value), ()
            ):
                if one_content(held, obj):
                    return held
        return None

    def warn_if_other(self, obj: spdx3.Element) -> None:
        """:meth:`NamedDigests.warn_if_other`."""
        self._names.warn_if_other(obj)
