# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Deterministic SHA-256 selection among an artifact's multiple hash
candidates.

Shared by :mod:`pitloom.assemble.spdx3.deps_pypi` (a PyPI JSON API
release's several ``urls[]`` entries) and every per-format lock-hash
extractor (:mod:`pitloom.extract.lock.pylock_hash`,
:mod:`pitloom.extract.lock.uv_hash`,
:mod:`pitloom.extract.lock.poetry_hash`,
:mod:`pitloom.extract.lock.pdm_hash`,
:mod:`pitloom.extract.lock.pipfile_hash`) so a package's selected
``verifiedUsing`` hash follows one tie-break rule regardless of which
source supplied it.
"""

from __future__ import annotations

from collections.abc import Iterable

from pitloom.core.locked_hash import HashCandidate, KeyPath

__all__ = ["is_sha256", "select_sha256_hash"]

_SHA256_HEX_LEN = 64
_HEX_DIGITS = frozenset("0123456789abcdefABCDEF")


def is_sha256(digest: object) -> bool:
    """Whether *digest* is a SHA-256 in hexadecimal, of either letter case."""
    return (
        isinstance(digest, str)
        and len(digest) == _SHA256_HEX_LEN
        and all(c in _HEX_DIGITS for c in digest)
    )


def select_sha256_hash(candidates: Iterable[HashCandidate]) -> HashCandidate | None:
    """Deterministically select one of *candidates*, its digest in lowercase.

    Its ``file`` is ``None`` when the source format doesn't associate one
    with its hash (e.g. ``Pipfile.lock``'s bare ``hashes`` list); a
    malformed (wrong-length or non-hex) digest is no candidate, and not
    said here: a lock's is said where its package is known
    (:func:`~pitloom.extract.lock._hash.resolve_locked_hashes`).

    A wheel artifact (filename ending ``.whl``) is preferred over any
    other artifact (typically an sdist); ties within a category are
    broken by sorting filenames, and a candidate with no filename at all
    is only used when no filenamed candidate exists, broken by sorting the raw
    digest strings themselves. Two entries of one file and one digest differ
    only by their place, which the claim's ``Location`` names: the lowest is
    taken, a list by index and a table by the text of its key. This is a
    *stable, deterministic* tie-break, not a claim that the chosen artifact is
    somehow more correct than the others -- relying on whatever order a
    JSON/TOML source happens to list candidates in would make the choice depend on
    an ordering this repo has no contract with, violating the "SBOMs
    must be bit-for-bit identical" requirement.
    """
    valid = [
        HashCandidate(
            name if isinstance(name, str) and name else None, digest.lower(), where
        )
        for name, digest, where in candidates
        if is_sha256(digest)
    ]
    return min(valid, key=_preference, default=None)


def _preference(candidate: HashCandidate) -> tuple[bool, bool, str, str, KeyPath]:
    """The order *candidate* is chosen by, the lowest first."""
    name = candidate.file or ""
    is_wheel = name.lower().endswith(".whl")
    return not is_wheel, not name, name, candidate.digest, candidate.where
