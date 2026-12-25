# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which packages of the inputs of a merge are one, by id and by digest.

Decided for all the inputs before the first merges, from what they state alone,
so the order they merge in does not matter to it. (The merge keeps two of one
group that one input lists apart when no earlier input has the group, as it
does two files of one digest.) Two packages are never one when

- each states the digest of a payload, or of an sdist, and none is shared, or
- one is of a wheel and the other of an sdist, unless they have one id (of an
  ID registry): what else joins them is a package of another tool that lists
  the hashes of a release's files, or
- one input lists both, and they share only a digest beside others.

The packages of one id are grouped first, then those that share a digest of one
thing, those that state the same digests, and those that share any.

See also: :mod:`pitloom.assemble.spdx3._fragments_hashes` (what a digest is of)
and :mod:`pitloom.assemble.spdx3._fragments_hash_index` (the lookup).
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Final, TypeGuard

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_hashes import (
    CONTENT,
    ROOT,
    SDIST,
    WHEEL,
    Digest,
    digests_of,
    hash_conflict,
)

__all__ = ["PackageGroups", "is_grouped"]

#: How many groups that share a digest, but cannot be one, a further one is
#: compared with: a bound on the time a hostile input takes.
_MAX_APART: Final = 64

#: What a digest is of, the surest last.
_KINDS: Final = (CONTENT, SDIST, WHEEL, ROOT)


def is_grouped(obj: spdx3.SHACLObject) -> TypeGuard[spdx3.software_Package]:
    """Whether *obj* is a package: not of a subclass, as a model or a dataset
    is, whose digest is of its file."""
    # pylint: disable-next=unidiomatic-typecheck
    return type(obj) is spdx3.software_Package


@dataclass(eq=False)
class _Group:
    """Packages that are one: the inputs they are of, their SHA-256 digests by
    what each is of, and their smallest sort key."""

    key: tuple[Hashable, ...]
    inputs: set[int]
    values: dict[str, set[str]]
    into: _Group | None = field(default=None, repr=False)
    _told: tuple[dict[str, str], list[str]] | None = field(default=None, repr=False)

    def last(self) -> _Group:
        """The group this one is part of now."""
        group = self
        while group.into is not None:
            group = group.into
        if group is not self:
            self.into = group
        return group

    def told(self) -> tuple[dict[str, str], list[str]]:
        """What each digest is of, once nothing more joins, and the two smallest
        of each kind."""
        if self._told is None:
            kinds = {v: kind for kind in _KINDS for v in self.values[kind]}
            some: list[str] = []
            for kind in reversed(_KINDS):
                some += sorted(v for v, of in kinds.items() if of == kind)[:2]
            self._told = kinds, some
        return self._told

    def shares(self, other: _Group, kind: str) -> bool:
        """Whether both state one digest of *kind*."""
        return not self.values[kind].isdisjoint(other.values[kind])

    def _differs(self, other: _Group, kind: str) -> bool:
        both = self.values[kind] and other.values[kind]
        return bool(both) and not self.shares(other, kind)

    def may_join(self, other: _Group) -> bool:
        """Whether the two, which share a digest, can be one (see the module)."""
        if not self.archives().isdisjoint(other.archives()):
            return True
        if self._differs(other, ROOT) or self._differs(other, SDIST):
            return False
        if self._differs(other, WHEEL) and not self.shares(other, ROOT):
            return False
        kinds = [
            {kind for kind in (WHEEL, SDIST) if group.values[kind]}
            for group in (self, other)
        ]
        return not all(kinds) or not kinds[0].isdisjoint(kinds[1])

    def archives(self) -> set[str]:
        """The digests of archives: one is of one file, whichever of the two
        its package says it is."""
        return self.values[WHEEL] | self.values[SDIST]

    def join(self, other: _Group) -> None:
        """Make *other* part of this one."""
        self.key = min(self.key, other.key)
        self.inputs |= other.inputs
        for kind, values in other.values.items():
            self.values[kind] |= values
        other.into = self


def _new_group(package: spdx3.software_Package, number: int) -> _Group:
    values: dict[str, set[str]] = {kind: set() for kind in _KINDS}
    digests = digests_of(package)
    for digest in digests:
        if digest.algorithm == "sha256":
            values[digest.of].add(digest.value)
    # One that says what a digest is of comes first; never the input's number.
    key = (
        all(digest.of == CONTENT for digest in digests),
        len(digests),
        tuple(sorted(digests)),
        str(package.spdxId),
        str(package.name or ""),
        str(package.software_packageVersion or ""),
    )
    return _Group(key, {number}, values)


# One question, one answer.
# pylint: disable-next=too-few-public-methods
class PackageGroups:
    """The group of each package of *inputs* that states a digest: the elements
    of the base document, then of each fragment."""

    def __init__(self, inputs: Sequence[Iterable[spdx3.SHACLObject]]) -> None:
        #: By object id, each with its package: that keeps the object alive.
        self._of: dict[int, tuple[spdx3.SHACLObject, _Group]] = {}
        by_id: dict[str, list[spdx3.software_Package]] = {}
        for number, objects in enumerate(inputs):
            for obj in objects:
                if is_grouped(obj) and digests_of(obj):
                    self._of[id(obj)] = obj, _new_group(obj, number)
                    by_id.setdefault(str(obj.spdxId), []).append(obj)
        for spdx_id in sorted(by_id):
            self._join_one_id(by_id[spdx_id])
        self._join_by_digest()

    def of(self, obj: spdx3.SHACLObject) -> Hashable | None:
        """What stands for the group of the package *obj*, if it has one."""
        found = self._of.get(id(obj))
        return None if found is None else found[1].last()

    def digests(self, obj: spdx3.SHACLObject) -> list[Digest]:
        """The SHA-256 digests *obj*, a package, states, then the two smallest
        of each kind its group has: one is of what any of the group says."""
        found = self._of.get(id(obj))
        if found is None:
            return []
        group = found[1].last()
        kinds, some = group.told()
        own = [d.value for d in digests_of(obj) if d.value in kinds]
        ordered = dict.fromkeys([*own, *some])
        return [Digest("sha256", value, kinds[value]) for value in ordered]

    def _join_one_id(self, packages: list[spdx3.software_Package]) -> None:
        """Join the *packages* of one id, but for those whose digests conflict
        with one joined."""
        joined: list[tuple[_Group, list[spdx3.software_Package]]] = []
        for package in sorted(packages, key=lambda one: self._of[id(one)][1].key):
            own = self._of[id(package)][1]
            for group, members in joined:
                if all(hash_conflict(one, package) is None for one in members):
                    group.join(own)
                    members.append(package)
                    break
            else:
                joined.append((own, [package]))

    def _join_by_digest(self) -> None:
        """Join the groups that share a digest, the surest first."""
        alike: dict[tuple[str, ...], list[_Group]] = {}
        same: dict[tuple[str, ...], list[_Group]] = {}
        shared: dict[tuple[str, ...], list[_Group]] = {}
        for _, group in self._of.values():
            top = group.last()
            values = sorted({v for one in group.values.values() for v in one})
            same.setdefault(tuple(values), []).append(top)
            for value in values:
                shared.setdefault((value,), []).append(top)
            for kind, of_kind in (
                ("archive", group.archives()),
                (ROOT, group.values[ROOT]),
            ):
                for value in of_kind:
                    alike.setdefault((kind, value), []).append(top)
        for buckets in (alike, same, shared):
            for bucket in sorted(buckets):
                _join_bucket(buckets[bucket], across=buckets is shared)


def _join_bucket(groups: list[_Group], *, across: bool) -> None:
    """Join those of *groups*, which share a digest, that can be one; with
    *across*, not two of one input."""
    apart: list[_Group] = []
    for group in sorted({one.last() for one in groups}, key=lambda one: one.key):
        for held in apart[:_MAX_APART]:
            if across and not held.inputs.isdisjoint(group.inputs):
                continue
            if held.may_join(group):
                held.join(group)
                break
        else:
            apart.append(group)
