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
from collections.abc import Hashable, Iterable
from typing import Final, cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_hashes import (
    Digest,
    digests_of,
    hash_conflict,
)
from pitloom.assemble.spdx3._fragments_package_groups import (
    PackageGroups,
    is_grouped,
)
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


class NamedDigests:
    """The SHA-256 digests of the elements of a document, by type and name."""

    def __init__(self) -> None:
        #: By what they are of, the two smallest: the smallest that is not a
        #: given one is in them.
        self._held: dict[tuple[type, str], dict[str, list[str]]] = {}

    def note(self, obj: spdx3.Element, digests: Iterable[Digest]) -> None:
        """Add the *digests* of *obj*, an element of the document."""
        if obj.name:
            held = self._held.setdefault((type(obj), str(obj.name)), {})
            for digest in digests:
                of_it = held.get(digest.of, ())
                held[digest.of] = sorted({*of_it, digest.value})[:2]

    def warn_if_other(self, obj: spdx3.Element, digests: Iterable[Digest]) -> None:
        """Log a warning when an element noted shares the type and ``name`` of
        *obj*, and has another digest of what one of *obj*'s *digests* is of: of
        several, the smallest is named, as the elements of a document have no
        order."""
        held = self._held.get((type(obj), str(obj.name or "")), {})
        for digest in digests:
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
    """The elements of the merged document by content, and their names: a
    package by its group (:class:`PackageGroups`), a file or a dataset by its
    first SHA-256."""

    def __init__(self, groups: PackageGroups) -> None:
        self._groups = groups
        #: The group of each package held, by object id; and the first of each.
        self._group_of: dict[int, Hashable] = {}
        self._held: dict[Hashable, spdx3.Element] = {}
        self._names = NamedDigests()

    def _key(self, obj: spdx3.SHACLObject) -> Hashable | None:
        """What an element of *obj*'s content has too; ``None``: no digest."""
        if is_grouped(obj):
            return self._groups.of(obj)
        digest = sha256_of(cast(spdx3.Element, obj))
        return (type(obj).__name__, digest) if digest else None

    def add(self, obj: spdx3.SHACLObject) -> None:
        """Index *obj*, an element of the document, by what it states now."""
        if isinstance(obj, HASHABLE_TYPES):
            self._hold(cast(spdx3.Element, obj), obj)

    def _hold(self, element: spdx3.Element, stated: spdx3.SHACLObject) -> None:
        """Index *element* by the content of *stated*, itself or one folded
        into it."""
        key = self._key(stated)
        if key is not None:
            self._group_of.setdefault(id(element), key)
            self._held.setdefault(key, element)
        self._names.note(element, self._digests(stated))

    def fold(self, survivor: spdx3.SHACLObject, obj: spdx3.SHACLObject) -> None:
        """Index *survivor* again, which *obj* was folded into."""
        if is_grouped(survivor):
            self._hold(cast(spdx3.Element, survivor), obj)
        else:
            self.add(survivor)

    def is_one(self, held: spdx3.SHACLObject, obj: spdx3.SHACLObject) -> bool:
        """Whether *held*, an element of the document, and *obj*, both of one id
        and type, are of one content, as far as their digests tell."""
        if not is_grouped(obj):
            return hash_conflict(held, obj) is None
        theirs, ours = self._group_of.get(id(held)), self._key(obj)
        return theirs is None or ours is None or theirs == ours

    def find(self, obj: spdx3.Element) -> spdx3.Element | None:
        """The element of the document that is of *obj*'s content."""
        key = self._key(obj)
        return None if key is None else self._held.get(key)

    def warn_if_other(self, obj: spdx3.Element) -> None:
        """:meth:`NamedDigests.warn_if_other`, of the digests of *obj*'s group:
        whether it is said does not depend on which of them come first."""
        self._names.warn_if_other(obj, self._digests(obj))

    def _digests(self, obj: spdx3.SHACLObject) -> list[Digest]:
        if is_grouped(obj):
            return self._groups.digests(obj)
        return [d for d in digests_of(obj) if d.algorithm == "sha256"]
