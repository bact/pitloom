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
- one input lists both, and they share only a digest beside others, or none in
  that input, or one of them has the id, and the other only the digest, of a
  third.

The packages of one id are grouped first, then those that share a digest of one
thing, those that state the same digests, and those that share any.

See also: :mod:`pitloom.assemble.spdx3._fragments_hashes` (what a digest is of)
and :mod:`pitloom.assemble.spdx3._fragments_hash_index` (the lookup).
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_hashes import (
    ARCHIVE,
    CONTENT,
    ROOT,
    SDIST,
    WHEEL,
    Digest,
    digests_of,
    hash_conflict,
    is_grouped,
)

__all__ = ["PackageGroups"]

#: How many groups that share a digest, but cannot be one, a further one is
#: compared with: a bound on the time a hostile input takes.
_MAX_APART: Final = 64

#: What a digest is of, the surest last.
_KINDS: Final = (CONTENT, ARCHIVE, SDIST, WHEEL, ROOT)


@dataclass(eq=False)
class _Group:
    """Packages that are one: the inputs they are of, each with the SHA-256
    digests stated in it, all those by what each is of, and their smallest sort
    key."""

    key: tuple[Hashable, ...]
    inputs: dict[int, set[str]]
    values: dict[str, set[str]]
    into: _Group | None = field(default=None, repr=False)
    #: Those it cannot be one with, and how many digests the two had then.
    _refused: dict[int, int] = field(default_factory=dict, repr=False)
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

    def refuses(self, other: _Group) -> bool:
        """Whether the two, which share a digest, cannot be one: worked out once
        till one of them gains a digest."""
        size = sum(map(len, (*self.values.values(), *other.values.values())))
        if self._refused.get(id(other)) == size:
            return True
        if self.may_join(other):
            return False
        self._refused[id(other)] = size
        return True

    def may_join(self, other: _Group) -> bool:
        """Whether the two, which share a digest, can be one (see the module)."""
        if any(
            self.inputs[number].isdisjoint(other.inputs[number])
            for number in self.inputs.keys() & other.inputs.keys()
        ):
            return False
        if not self.archives().isdisjoint(other.archives()):
            return True
        if self._differs(other, ROOT) or self._differs(other, SDIST):
            return False
        # Two wheels of one payload, else a wheel or an sdist and another.
        return self.shares(other, ROOT) or not (self.archives() and other.archives())

    def all_values(self) -> set[str]:
        """The digests of every kind."""
        return set().union(*self.values.values())

    def archives(self) -> set[str]:
        """The digests of archives: one is of one file, whichever of the two
        its package says it is."""
        return self.values[WHEEL] | self.values[SDIST] | self.values[ARCHIVE]

    def join(self, other: _Group) -> None:
        """Make *other*, of a greater key, part of this one."""
        for number, stated in other.inputs.items():
            self.inputs.setdefault(number, set()).update(stated)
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
    )
    return _Group(key, {number: set().union(*values.values())}, values)


# One question, one answer.
# pylint: disable-next=too-few-public-methods
class PackageGroups:
    """The group of each package of *inputs*: the elements of the base document,
    then of each fragment."""

    def __init__(self, inputs: Sequence[Iterable[spdx3.SHACLObject]]) -> None:
        #: By object id, each with its package: that keeps the object alive.
        self._of: dict[int, tuple[spdx3.SHACLObject, _Group]] = {}
        by_id: dict[str, list[spdx3.software_Package]] = {}
        #: The ids of the packages an input lists with a digest.
        self._listed: dict[tuple[int, str], set[str]] = {}
        for number, objects in enumerate(inputs):
            for obj in objects:
                if is_grouped(obj):
                    group = _new_group(obj, number)
                    self._of[id(obj)] = obj, group
                    by_id.setdefault(str(obj.spdxId), []).append(obj)
                    for value in group.all_values():
                        ids = self._listed.setdefault((number, value), set())
                        ids.add(str(obj.spdxId))
        for packages in by_id.values():
            self._join_one_id(packages)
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
        with one joined, or are of another package an input lists beside one."""
        spdx_id = str(packages[0].spdxId)
        joined: list[tuple[_Group, list[spdx3.software_Package]]] = []
        for package in sorted(packages, key=lambda one: self._of[id(one)][1].key):
            own = self._of[id(package)][1]
            for group, members in joined[:_MAX_APART]:
                if self._listed_apart(spdx_id, group, own):
                    continue
                if all(hash_conflict(one, package) is None for one in members):
                    group.join(own)
                    members.append(package)
                    break
            else:
                joined.append((own, [package]))

    def _listed_apart(self, spdx_id: str, one: _Group, other: _Group) -> bool:
        """Whether an input of either, both of *spdx_id*, lists a package of
        another id with a digest of the other: a merged SBOM that gave one of
        two of an id a new one. Not when the two share a digest, or one states
        none."""
        values = one.all_values(), other.all_values()
        return (
            all(values)
            and values[0].isdisjoint(values[1])
            and any(
                self._listed.get((number, value), set()) - {spdx_id}
                for group, stated in ((one, values[1]), (other, values[0]))
                for number in group.inputs
                for value in stated
            )
        )

    def _join_by_digest(self) -> None:
        """Join the groups that share a digest, the surest first."""
        alike: dict[tuple[str, ...], list[_Group]] = {}
        same: dict[tuple[str, ...], list[_Group]] = {}
        shared: dict[tuple[str, ...], list[_Group]] = {}
        for _, group in self._of.values():
            top = group.last()
            values = sorted(group.all_values())
            if not values:  # none is a SHA-256: one by id alone
                continue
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
            if across and held.inputs.keys() & group.inputs.keys():
                continue
            if not held.refuses(group):
                held.join(group)
                break
        else:
            apart.append(group)
