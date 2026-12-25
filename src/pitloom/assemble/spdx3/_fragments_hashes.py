# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether two elements of a fragment merge are of the same content, by
their digests.

A digest says that two elements differ only against one of the same thing
(:attr:`Digest.of`):

- the Merkle root Pitloom writes on a main package, told by its comment;
- the hash of the archive a package was read from, told by its comment: of a
  wheel or of an sdist, as one release has both;
- any other digest (a file's, a dataset's, a lock file's, another tool's),
  which does not say which archive it is of.

Two elements that share none, and state two of one thing and algorithm, are
two artefacts (:func:`hash_conflict`). Of two that state none of one thing
nothing is known: their ids decide.

See also: :mod:`pitloom.assemble.spdx3._fragments_package_groups` (which
packages are one), :mod:`pitloom.assemble.spdx3._fragments_hash_index` (the
lookup by digest), :mod:`pitloom.assemble.spdx3._fragments_unify` (the merge) and
:mod:`pitloom.assemble.spdx3._fragments_ids` (the rename a conflict causes).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final, NamedTuple, TypeGuard

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.hash_comments import (
    ARCHIVE_HASH_COMMENT,
    PAYLOAD_ROOT_COMMENT,
)

__all__ = [
    "ARCHIVE",
    "CONTENT",
    "ROOT",
    "SDIST",
    "WHEEL",
    "Digest",
    "digests_conflict",
    "digests_of",
    "hash_conflict",
    "is_grouped",
]

#: What a digest is of.
ROOT: Final = "root"
WHEEL: Final = "wheel"
SDIST: Final = "sdist"
#: A wheel's or an sdist's: which, a package merged of several does not say.
ARCHIVE: Final = "archive"
CONTENT: Final = "content"


class Digest(NamedTuple):
    """One ``Hash`` of an element: the last part of its algorithm's IRI, the
    lowercase value, and what it is *of*."""

    algorithm: str
    value: str
    of: str


def is_grouped(obj: spdx3.SHACLObject) -> TypeGuard[spdx3.software_Package]:
    """Whether *obj* is a package: not of a subclass, as a model or a dataset
    is, whose digest is of its file."""
    # pylint: disable-next=unidiomatic-typecheck
    return type(obj) is spdx3.software_Package


def _archive_kind(
    obj: spdx3.SHACLObject, held: list[tuple[str, str, str | None]]
) -> str:
    """Which archive the package *obj*, of the hashes *held*, was read from: a
    wheel's has a Merkle root too. With several, a merge made it. Without a
    root, a download location that names a wheel tells, which
    is the project's own statement for a file not downloaded."""
    archives = {v for a, v, c in held if a == "sha256" and c == ARCHIVE_HASH_COMMENT}
    if len(archives) > 1:
        return ARCHIVE
    if any(comment == PAYLOAD_ROOT_COMMENT for _, _, comment in held):
        return WHEEL
    location = str(getattr(obj, "software_downloadLocation", None) or "")
    name = location.partition("#")[0].partition("?")[0].lower()
    return WHEEL if name.endswith(".whl") else SDIST


def digests_of(obj: spdx3.SHACLObject) -> list[Digest]:
    """The digests in *obj*'s ``verifiedUsing``, in its order. One stated twice,
    once without a comment (a lock file's hash and the archive's own, after a
    merge), is of what the comment says. Of an element that is not a package
    (:func:`is_grouped`), each is of its content."""
    held = [
        (
            str(algorithm).rpartition("/")[2],
            str(value).lower(),
            h.comment if is_grouped(obj) else None,
        )
        for h in getattr(obj, "verifiedUsing", None) or []
        if (value := getattr(h, "hashValue", None))
        and (algorithm := getattr(h, "algorithm", None))
    ]
    kinds = {PAYLOAD_ROOT_COMMENT: ROOT}
    if any(comment == ARCHIVE_HASH_COMMENT for _, _, comment in held):
        kinds[ARCHIVE_HASH_COMMENT] = _archive_kind(obj, held)
    told = {
        (algorithm, value): kinds[str(comment)]
        for algorithm, value, comment in held
        if str(comment) in kinds
    }
    return [
        Digest(algorithm, value, told.get((algorithm, value), CONTENT))
        for algorithm, value, _ in held
    ]


def _values(digests: list[Digest], *kinds: str) -> set[str]:
    return {digest.value for digest in digests if digest.of in kinds}


def _two_archives(ours: list[Digest], theirs: list[Digest]) -> bool:
    """Whether *ours* and *theirs* share no hash of an archive Pitloom read."""
    kinds = (WHEEL, SDIST, ARCHIVE)
    return _values(ours, *kinds).isdisjoint(_values(theirs, *kinds))


def _roots_differ(ours: list[Digest], theirs: list[Digest]) -> bool:
    """Whether each states a Merkle root, none shared, and the archives do not
    say otherwise: two payloads."""
    roots = _values(ours, ROOT), _values(theirs, ROOT)
    return all(roots) and roots[0].isdisjoint(roots[1]) and _two_archives(ours, theirs)


def _one_thing(ours: list[Digest], theirs: list[Digest]) -> bool:
    """Whether each states a digest of one thing: an archive's of an unknown
    kind may be of either."""
    kinds = {d.of for d in ours}, {d.of for d in theirs}
    if kinds[0] & kinds[1]:
        return True
    archives = [kind & {WHEEL, SDIST, ARCHIVE} for kind in kinds]
    return all(archives) and ARCHIVE in archives[0] | archives[1]


def hash_conflict(a: spdx3.SHACLObject, b: spdx3.SHACLObject) -> str | None:
    """The first algorithm (by name) whose digests say that *a* and *b* are
    two artefacts, else ``None``: they share none, and state two of one thing.
    Case and other algorithms do not conflict; an element with no digest never
    does."""
    return digests_conflict(digests_of(a), digests_of(b))


def digests_conflict(ours: Sequence[Digest], theirs: Sequence[Digest]) -> str | None:
    """:func:`hash_conflict`, of the digests of the two."""
    for algorithm in sorted(
        {d.algorithm for d in ours} & {d.algorithm for d in theirs}
    ):
        mine = [d for d in ours if d.algorithm == algorithm]
        other = [d for d in theirs if d.algorithm == algorithm]
        if _roots_differ(mine, other):
            return algorithm
        shared = {d.value for d in mine} & {d.value for d in other}
        if not shared and _one_thing(mine, other):
            return algorithm
    return None
