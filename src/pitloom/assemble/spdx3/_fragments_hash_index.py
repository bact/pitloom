# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The elements of the document a merge makes, looked up by content, and the
warning of two of one name with different digests.

See also: :mod:`pitloom.assemble.spdx3._fragments_package_groups` (which
packages are one), :mod:`pitloom.assemble.spdx3._fragments_hashes` (what a
digest is of) and :mod:`pitloom.assemble.spdx3._fragments_unify` (the merge).
"""

from __future__ import annotations

import logging
from collections.abc import Hashable, Iterable, Sequence
from typing import Final, cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_hashes import (
    Digest,
    digests_of,
    hash_conflict,
    is_grouped,
)
from pitloom.assemble.spdx3._fragments_package_groups import PackageGroups
from pitloom.export.hashes import sha256_of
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


#: A digest, the name of the element that states it, and its input, if known.
StatedDigest = tuple[str, "int | None", Digest]


class NamedDigests:
    """The SHA-256 digests of the elements of a document, by type and name, and
    by the input that states each."""

    def __init__(self) -> None:
        #: By what they are of and by input, the two smallest: the smallest that
        #: is not a given one is in them.
        self._held: dict[tuple[type, str, str], dict[int | None, list[str]]] = {}

    def note(self, obj: spdx3.Element, digests: Iterable[StatedDigest]) -> None:
        """Add the *digests* of *obj*, an element of the document."""
        for name, number, digest in digests:
            held = self._held.setdefault((type(obj), name, digest.of), {})
            of_it = held.get(number, ())
            held[number] = sorted({*of_it, digest.value})[:2]

    def warn_if_other(
        self, obj: spdx3.Element, digests: Iterable[StatedDigest]
    ) -> None:
        """Log a warning when an element noted, of the type of *obj*, has one of
        the *digests*' names, and another digest of what that one is of, both not
        of one input: an input may list two of a name. Of several, the first of
        *digests* and the smallest other are named, as the elements of a document
        have no order."""
        for name, number, digest in digests:
            held = self._held.get((type(obj), name, digest.of), {})
            others = [
                one
                for source, values in held.items()
                if name and (source is None or source != number)
                for one in values
                if one != digest.value
            ]
            if others:
                warn_hash_conflict(
                    log,
                    spdx_id=require_spdx_id(obj),
                    element_type=type(obj).__name__,
                    name=name,
                    digest=digest.value,
                    other_digest=min(others),
                )
                return


class HashIndex:
    """The elements of the merged document by content, and their names: a
    package by its group (:class:`PackageGroups`), a file or a dataset by its
    first SHA-256."""

    def __init__(self, groups: PackageGroups) -> None:
        self._groups = groups
        #: The first held of each content.
        self._held: dict[Hashable, spdx3.Element] = {}
        self._names = NamedDigests()
        #: The groups noted: each once, whole.
        self._noted: set[Hashable] = set()

    def _key(self, obj: spdx3.SHACLObject) -> Hashable | None:
        """What an element of *obj*'s content has too; ``None``: no digest."""
        if is_grouped(obj):
            return self._groups.of(obj)
        digest = sha256_of(cast(spdx3.Element, obj))
        return (type(obj).__name__, digest) if digest else None

    def add(self, obj: spdx3.SHACLObject) -> None:
        """Index *obj*, an element of the document, by what it states now: again
        after another was folded into it."""
        if not isinstance(obj, HASHABLE_TYPES):
            return
        element = cast(spdx3.Element, obj)
        key = self._key(obj)
        if key is not None:
            self._held.setdefault(key, element)
        self._note(element)

    def is_one(self, held: spdx3.SHACLObject, obj: spdx3.SHACLObject) -> bool:
        """Whether *held*, an element of the document, and *obj*, both of one id
        and type, are of one content, as far as their digests tell."""
        if not is_grouped(obj):
            return hash_conflict(held, obj) is None
        return self._key(held) == self._key(obj)

    def algorithm(self, *packages: spdx3.SHACLObject) -> str | None:
        """The first algorithm, by name, that those one with each of *packages*
        state a digest of; ``None``: none, or they are no packages."""
        return self._groups.algorithm(*packages)

    def find(self, obj: spdx3.Element) -> spdx3.Element | None:
        """The element of the document that is of *obj*'s content."""
        key = self._key(obj)
        return None if key is None else self._held.get(key)

    def warn_if_other(self, obj: spdx3.Element) -> None:
        """:meth:`NamedDigests.warn_if_other`, of each package of *obj*'s group,
        as each input states it, unless one of them was met: whether it is said
        does not depend on which of them come first, nor, as the group is noted
        now, on which fragments bring two new ones together."""
        if is_grouped(obj) and self._groups.of(obj) in self._noted:
            return
        self._names.warn_if_other(obj, self._digests(obj))
        if is_grouped(obj):
            self._note(obj)

    def _note(self, obj: spdx3.Element) -> None:
        group = self._groups.of(obj)
        if group is None or group not in self._noted:
            self._noted.add(group)
            self._names.note(obj, self._digests(obj))

    def _digests(self, obj: spdx3.Element) -> Sequence[StatedDigest]:
        if is_grouped(obj):
            return self._groups.digests(obj)
        name = str(obj.name or "")
        return [(name, None, d) for d in digests_of(obj) if d.algorithm == "sha256"]
