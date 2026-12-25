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

Two elements that share a digest are of one content, but for the two cases of
:func:`one_content`. Two that share none, and state two of one thing and
algorithm, are two artefacts (:func:`hash_conflict`). Of two that state none
of one thing nothing is known: their ids decide.

See also: :mod:`pitloom.assemble.spdx3._fragments_hash_index` (the lookup by
digest), :mod:`pitloom.assemble.spdx3._fragments_unify` (the merge) and
:mod:`pitloom.assemble.spdx3._fragments_ids` (the rename a conflict causes).
"""

from __future__ import annotations

from typing import Final, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._hash_comments import (
    ARCHIVE_HASH_COMMENT,
    PAYLOAD_ROOT_COMMENT,
)

__all__ = ["Digest", "digests_of", "hash_conflict", "one_content"]

#: What a digest is of.
_ROOT: Final = "root"
_WHEEL: Final = "wheel"
_SDIST: Final = "sdist"
_CONTENT: Final = "content"


class Digest(NamedTuple):
    """One ``Hash`` of an element: the last part of its algorithm's IRI, the
    lowercase value, and what it is *of*."""

    algorithm: str
    value: str
    of: str


def _archive_kind(obj: spdx3.SHACLObject, comments: set[str]) -> str:
    """Which archive the package *obj* was read from: a wheel's has a Merkle
    root too. Without one, a download location that names a wheel tells, which
    is the project's own statement for a file not downloaded."""
    if PAYLOAD_ROOT_COMMENT in comments:
        return _WHEEL
    location = str(getattr(obj, "software_downloadLocation", None) or "")
    name = location.partition("#")[0].partition("?")[0].lower()
    return _WHEEL if name.endswith(".whl") else _SDIST


def digests_of(obj: spdx3.SHACLObject) -> list[Digest]:
    """The digests in *obj*'s ``verifiedUsing``, in its order. One stated twice,
    once without a comment (a lock file's hash and the archive's own, after a
    merge), is of what the comment says."""
    held = [
        (str(algorithm).rpartition("/")[2], str(value).lower(), h.comment)
        for h in getattr(obj, "verifiedUsing", None) or []
        if (value := getattr(h, "hashValue", None))
        and (algorithm := getattr(h, "algorithm", None))
    ]
    comments = {str(comment) for _, _, comment in held}
    kinds = {PAYLOAD_ROOT_COMMENT: _ROOT}
    if ARCHIVE_HASH_COMMENT in comments:
        kinds[ARCHIVE_HASH_COMMENT] = _archive_kind(obj, comments)
    told = {
        (algorithm, value): kinds[str(comment)]
        for algorithm, value, comment in held
        if str(comment) in kinds
    }
    return [
        Digest(algorithm, value, told.get((algorithm, value), _CONTENT))
        for algorithm, value, _ in held
    ]


def _values(digests: list[Digest], *kinds: str) -> set[str]:
    return {digest.value for digest in digests if digest.of in kinds}


def _two_archives(ours: list[Digest], theirs: list[Digest]) -> bool:
    """Whether *ours* and *theirs* share no hash of an archive Pitloom read."""
    kinds = (_WHEEL, _SDIST)
    return _values(ours, *kinds).isdisjoint(_values(theirs, *kinds))


def _roots_differ(ours: list[Digest], theirs: list[Digest]) -> bool:
    """Whether each states a Merkle root, none shared, and the archives do not
    say otherwise: two payloads."""
    roots = _values(ours, _ROOT), _values(theirs, _ROOT)
    return all(roots) and roots[0].isdisjoint(roots[1]) and _two_archives(ours, theirs)


def one_content(a: spdx3.SHACLObject, b: spdx3.SHACLObject) -> bool:
    """Whether *a* and *b*, which a digest joins, can be of one content. Two
    payloads are not, nor a wheel and an sdist: what joins them is then a
    package of another tool that lists the hashes of a release's files."""
    ours, theirs = digests_of(a), digests_of(b)
    if _roots_differ(ours, theirs):
        return False
    archives = [{d.of for d in ds} & {_WHEEL, _SDIST} for ds in (ours, theirs)]
    return (
        not all(archives)
        or archives[0] == archives[1]
        or not _two_archives(ours, theirs)
    )


def hash_conflict(a: spdx3.SHACLObject, b: spdx3.SHACLObject) -> str | None:
    """The first algorithm (by name) whose digests say that *a* and *b* are
    two artefacts, else ``None``: they share none, and state two of one thing.
    Case and other algorithms do not conflict; an element with no digest never
    does."""
    ours, theirs = digests_of(a), digests_of(b)
    for algorithm in sorted(
        {d.algorithm for d in ours} & {d.algorithm for d in theirs}
    ):
        mine = [d for d in ours if d.algorithm == algorithm]
        other = [d for d in theirs if d.algorithm == algorithm]
        if _roots_differ(mine, other):
            return algorithm
        shared = {d.value for d in mine} & {d.value for d in other}
        if not shared and {d.of for d in mine} & {d.of for d in other}:
            return algorithm
    return None
