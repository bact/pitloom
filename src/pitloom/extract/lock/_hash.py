# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Shared helpers for lockfile SHA-256 digest extraction.

Consolidates candidate-artifact extraction, indexing, and deterministic
hash resolution across every per-format hash extractor companion
(:mod:`pitloom.extract.lock.poetry_hash`,
:mod:`pitloom.extract.lock.pdm_hash`,
:mod:`pitloom.extract.lock.uv_hash`,
:mod:`pitloom.extract.lock.pylock_hash`, and
:mod:`pitloom.extract.lock.pipfile_hash`).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from packaging.utils import canonicalize_name
from packaging.version import Version

from pitloom.core.field_origin import toml_path
from pitloom.core.locked_hash import HashCandidate, KeyPath, LockedHash
from pitloom.extract.lock._hash_selection import is_sha256, select_sha256_hash
from pitloom.extract.lock.common import (
    canonical_name_and_pinned_version,
    version_key,
)
from pitloom.messages.lock_files import HASH_LINE, Said, say_lock_entry

log = logging.getLogger(__name__)

__all__ = [
    "index_packages_by_name_and_version",
    "package_artifacts",
    "resolve_locked_hashes",
    "sha256_file_entry_candidates",
]


def index_packages_by_name_and_version(
    packages: Iterable[object],
) -> dict[tuple[str, Version | str], list[tuple[int, dict[str, Any]]]]:
    """Group every well-formed ``[[package]]``-style entry by
    ``(canonicalize_name(name), version_key(version))``, each with its place in
    the lock's list, preserving every entry seen for a given key --
    multiple marker-branch entries can legitimately share the same resolved
    name and version, each contributing its own artifact set.

    Using :func:`~pitloom.extract.lock.common.version_key` ensures PEP 440
    equivalences (e.g. ``"1.0"`` and ``"1.0.0"`` across branches) index
    together into the same bucket, matching the pin extractor's own
    :func:`~pitloom.extract.lock.common.is_same_version` agreement.
    """
    index: dict[tuple[str, Version | str], list[tuple[int, dict[str, Any]]]] = {}
    for place, pkg in enumerate(packages):
        if not isinstance(pkg, dict):
            continue
        name, version = pkg.get("name"), pkg.get("version")
        if isinstance(name, str) and isinstance(version, str):
            key = (canonicalize_name(name), version_key(version))
            index.setdefault(key, []).append((place, pkg))
    return index


def sha256_file_entry_candidates(
    file_entries: object, where: KeyPath
) -> list[HashCandidate]:
    """Return the SHA-256 candidates of a ``[{file, hash}, ...]``-shaped
    list -- the ``poetry.lock``/``pdm.lock`` per-package ``files`` shape --
    found at *where*. A ``hash`` value without a ``sha256:`` prefix (a
    different digest algorithm) is simply not a candidate, not an error.
    """
    if not isinstance(file_entries, list):
        return []
    candidates: list[HashCandidate] = []
    for place, entry in enumerate(file_entries):
        if not isinstance(entry, dict):
            continue
        raw_hash = entry.get("hash")
        if not isinstance(raw_hash, str) or not raw_hash.startswith("sha256:"):
            continue
        file_name = entry.get("file")
        candidates.append(
            HashCandidate(
                file_name if isinstance(file_name, str) else None,
                raw_hash.removeprefix("sha256:"),
                (*where, place, "hash"),
            )
        )
    return candidates


def package_artifacts(
    pkg: Mapping[str, Any], where: KeyPath
) -> list[tuple[KeyPath, dict[str, Any]]]:
    """Return a flat list of artifact tables from a package dictionary
    containing optional ``sdist`` (table) and ``wheels`` (list of tables)
    keys, each with the keys to it, *where* being the package's -- shared
    by ``uv.lock`` and PEP 751 ``pylock.toml`` artifact structures.
    """
    artifacts: list[tuple[KeyPath, dict[str, Any]]] = []
    sdist = pkg.get("sdist")
    if isinstance(sdist, dict):
        artifacts.append(((*where, "sdist"), sdist))
    wheels = pkg.get("wheels")
    if isinstance(wheels, list):
        artifacts.extend(
            ((*where, "wheels", place), wheel)
            for place, wheel in enumerate(wheels)
            if isinstance(wheel, dict)
        )
    return artifacts


def resolve_locked_hashes(
    locked_dependencies: Iterable[str],
    candidate_lookup: Callable[[str, str], Iterable[HashCandidate]],
    lock_file: str,
    location: Callable[[KeyPath], str] = toml_path,
) -> dict[str, LockedHash]:
    """Resolve a hex SHA-256 digest per canonicalized package name for each
    exact-pin dependency in *locked_dependencies*.

    Calls *candidate_lookup(canon_name, version)* to retrieve the
    candidates, and selects the winning one via
    :func:`~pitloom.extract.lock._hash_selection.select_sha256_hash`; its
    keys are written by *location*, the notation of the lock's format. A dependency
    with no selectable candidate is omitted from the return mapping. A
    ``sha256`` value of *lock_file* that is not a SHA-256 is no candidate:
    one ``WARNING:`` for each distinct one of a package.
    """
    said: Said = set()
    hashes: dict[str, LockedHash] = {}
    for dep in locked_dependencies:
        parsed = canonical_name_and_pinned_version(dep)
        if parsed is None:
            continue
        canon_name, version = parsed
        candidates = list(candidate_lookup(canon_name, version))
        for candidate in candidates:
            if not is_sha256(candidate.digest):
                say_lock_entry(
                    log,
                    HASH_LINE,
                    file=lock_file,
                    said=said,
                    package=canon_name,
                    lock_value=f"sha256:{candidate.digest}",
                )
        chosen = select_sha256_hash(candidates)
        if chosen is not None:
            hashes[canon_name] = LockedHash(chosen.digest, location(chosen.where))
    return hashes
