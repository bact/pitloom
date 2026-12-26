# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""SHA-256 digest extraction from a ``uv.lock``, alongside
:mod:`pitloom.extract.lock.uv`'s ``name==version`` pin extraction.

Split into its own module (rather than growing :mod:`pitloom.extract.lock.uv`
further) purely for this repo's file-size discipline.

Takes the pin extractor's own already-resolved winning dependency strings
as input (never re-derives which packages qualify): this both avoids
duplicating :mod:`pitloom.extract.lock.uv`'s workspace-root
disambiguation and transitive-dependency-graph walk here, and sidesteps
having to reproduce it correctly a second time. A ``uv.lock``'s flat
``[[package]]`` table can legitimately list the same name at two
genuinely different versions (one per marker/Python-version branch) --
indexing by ``(name, version)`` together, not name alone, is what keeps
that from being ambiguous here. A version with entries from several sources
(two indexes) gets no hash: a pin does not say which of them it is.
"""

from __future__ import annotations

from pathlib import Path, PureWindowsPath
from typing import Any

from pitloom.core.locked_hash import HashCandidate, KeyPath, LockedHash
from pitloom.extract._extract_utils import filename_from_url
from pitloom.extract.lock._hash import (
    index_packages_by_name_and_version,
    package_artifacts,
    resolve_locked_hashes,
)
from pitloom.extract.lock.common import (
    is_format_version_number,
    load_lock_toml,
    version_key,
)

__all__ = ["extract_uv_lock_hashes"]


def _artifact_hash_candidates(
    pkg: dict[str, Any], where: KeyPath
) -> list[HashCandidate]:
    """Return the SHA-256 candidates of the package at *where*, one ``[[package]]``
    entry's ``sdist`` table and each of its ``wheels`` entries. Each
    artifact's ``hash`` is a single ``"sha256:<hex>"`` string (unlike
    ``pylock.toml``'s multi-algorithm table) -- a non-sha256-prefixed
    value is simply not a candidate, not an error.
    """
    candidates: list[HashCandidate] = []
    for place, artifact in package_artifacts(pkg, where):
        raw_hash = artifact.get("hash")
        if not isinstance(raw_hash, str) or not raw_hash.startswith("sha256:"):
            continue
        raw_url = artifact.get("url")
        raw_path = artifact.get("path")
        filename: str | None = None
        if isinstance(raw_url, str) and raw_url:
            filename = filename_from_url(raw_url)
        elif isinstance(raw_path, str) and raw_path:
            filename = PureWindowsPath(raw_path).name or None
        digest = raw_hash.removeprefix("sha256:")
        candidates.append(HashCandidate(filename, digest, (*place, "hash")))
    return candidates


def extract_uv_lock_hashes(
    project_dir: Path, locked_dependencies: list[str]
) -> dict[str, LockedHash] | None:
    """Read ``uv.lock`` next to ``pyproject.toml`` and return a hex SHA-256
    digest per PEP 503-canonicalized package name, for exactly the entries
    of *locked_dependencies* (the already-resolved output of
    :func:`pitloom.extract.lock.uv.extract_uv_lock_dependencies` for the
    same *project_dir*).

    Returns ``None`` when no ``uv.lock`` is present, it can't be parsed,
    or it doesn't look genuine (missing the int ``version`` marker every
    real ``uv.lock`` has). A dependency with no ``sha256``-prefixed hash
    on any of its artifacts is simply omitted, not an error.
    """
    lock_path = project_dir / "uv.lock"
    data = load_lock_toml(lock_path)
    if data is None:
        return None
    if not is_format_version_number(data.get("version")):
        return None

    packages = data.get("package", [])
    if not isinstance(packages, list):
        return None

    index = index_packages_by_name_and_version(packages)

    def candidates(name: str, version: str) -> list[HashCandidate]:
        entries = index.get((name, version_key(version)), [])
        if any(pkg.get("source") != entries[0][1].get("source") for _, pkg in entries):
            return []
        return [
            candidate
            for place, pkg in entries
            for candidate in _artifact_hash_candidates(pkg, ("package", place))
        ]

    return resolve_locked_hashes(locked_dependencies, candidates, "uv.lock")
