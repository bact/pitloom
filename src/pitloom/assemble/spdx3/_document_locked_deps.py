# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Locked (e.g. ``poetry.lock``-resolved) dependency handling for
:func:`pitloom.assemble.spdx3.document.build` -- deduplication, conflict
detection, the exact-locked-version map, and the combined PyPI release-info
prefetch.

Every name that is also public from :mod:`pitloom.assemble.spdx3.document`
is listed in this module's ``__all__`` and re-exported from there, so
importing those names from ``pitloom.assemble.spdx3.document`` keeps
working. ``_dedup_and_locked_versions`` and ``_canon_names_and_pins`` are
internal to this module -- ``document.py`` imports the former for its own
use in :func:`build` but omits it from ``__all__``, and never imports the
latter at all.

See also: :mod:`pitloom.extract.lock.common` for the shared
canonical-name-grouping and version-equality helpers this module builds on.
"""

from __future__ import annotations

import logging
from typing import Any

from packaging.utils import canonicalize_name

from pitloom.assemble.spdx3._dep_declared_pin import _extract_exact_pin
from pitloom.assemble.spdx3._dep_groups import ProjectDependencies
from pitloom.assemble.spdx3._dep_local_fields import seems_filled_locally
from pitloom.assemble.spdx3._dep_name import dependency_name
from pitloom.assemble.spdx3.deps_pypi import _prefetch_pypi_release_infos
from pitloom.core.locked_conflict import SeveralVersions
from pitloom.core.locked_hash import LockedHash
from pitloom.core.project import ProjectMetadata
from pitloom.extract.lock.common import (
    distinct_versions,
    group_by_canonical_name,
    is_same_version,
)
from pitloom.messages.lock_files import LOCKED_VERSIONS_LINE, say_lock_entry

log = logging.getLogger(__name__)


def _canonical_name(dep: str) -> str:
    """The PEP 503 name of the package *dep* names, ``""`` for none
    (:func:`~pitloom.assemble.spdx3._dep_name.dependency_name`): no
    package's name, so such text matches nothing."""
    return canonicalize_name(dependency_name(dep) or "")


def _canon_names_and_pins(
    locked_dependencies: list[str] | None,
) -> tuple[dict[str, str], list[tuple[str, str, str]]]:
    """Parse every entry in *locked_dependencies* via ``Requirement()``
    at most once each (twice only for a dep string ``Requirement()``
    itself can't parse, where
    :func:`~pitloom.assemble.spdx3._dep_name.dependency_name` re-attempts
    it), returning each dep string's PEP 503-canonicalized name
    (``canon_by_dep``, keyed by the original dep string) alongside the
    ``(name, dep, pinned)`` triples for entries that carry an exact pin.
    """
    canon_by_dep: dict[str, str] = {}
    pinned_triples: list[tuple[str, str, str]] = []
    for dep in locked_dependencies or []:
        req, pinned = _extract_exact_pin(dep)
        # req.name is already resolved by _extract_exact_pin's own parse --
        # only fall back to dependency_name for a dep string
        # that Requirement() itself couldn't parse (req is None).
        name = req.name if req is not None else dependency_name(dep) or ""
        canon_by_dep[dep] = canonicalize_name(name)
        if pinned is not None:
            pinned_triples.append((name, dep, pinned))
    return canon_by_dep, pinned_triples


def _dedup_and_locked_versions(
    locked_dependencies: list[str] | None,
) -> tuple[list[str], dict[str, str], tuple[SeveralVersions, ...]]:
    """Collapse *locked_dependencies* to one entry per PEP 503-canonicalized
    name among its exact-pinned entries (preserving order), map each
    surviving canonical name to its pinned version, and list each name
    excluded for several versions with them, one per release
    (:func:`~pitloom.extract.lock.common.distinct_versions`; the facts of its
    held conflict record) -- computed together so
    each entry is parsed via :func:`_extract_exact_pin` only once, and its
    canonical name derived from that same parse rather than re-parsed.

    A canonical name whose *pinned* entries disagree on PEP 440 version is
    a genuine conflict (e.g. two lock formats layered by hand into the
    same ``ProjectMetadata``, or a future extractor that forgets to
    dedupe before returning) -- warned (``lock-entry-conflict``)
    and excluded entirely, the same "skip the ambiguous name, don't guess"
    policy every extractor already applies to its own duplicate entries.
    Neither of this function's callers (:func:`_extract_locked_version_map`,
    :func:`_locked_transitive_only_dependencies`) could otherwise safely
    pick a winner between two conflicting entries on its own -- and picking
    different winners in each would silently emit the ambiguous package
    twice, once per winner, into the assembled SPDX graph.

    An entry with no exact pin at all (unpinned, ranged, or unparseable --
    every shipped extractor always emits an exact pin, but this guards a
    future one that doesn't) has no version to compare and passes through
    the returned list unfiltered, but contributes nothing to the version
    map: only :func:`_extract_locked_version_map` needs a pin, and it
    already discards a pin-less entry on its own via
    :func:`_extract_exact_pin`'s own ``None`` return. A passthrough entry
    is dropped from the list, though, when its canonical name also has a
    pinned entry elsewhere in *locked_dependencies* -- the pin is strictly
    more informative, and keeping both would double-emit the same package
    (one from the pinned entry, one from the passthrough one).
    """
    canon_by_dep, pinned_triples = _canon_names_and_pins(locked_dependencies)
    by_canonical = group_by_canonical_name(pinned_triples)

    excluded: set[str] = set()
    several: list[SeveralVersions] = []
    resolved: dict[str, str] = {}
    resolved_versions: dict[str, str] = {}
    for group_canon, group in by_canonical.items():
        name, dep, version = group[0]
        conflicting_versions = {
            v for _, _, v in group if not is_same_version(v, version)
        }
        if conflicting_versions:
            say_lock_entry(
                log,
                LOCKED_VERSIONS_LINE,
                package=name,
                dropped=frozenset(v for _, _, v in group),
            )
            excluded.add(group_canon)
            several.append(
                SeveralVersions(name, distinct_versions((n, v) for n, _, v in group))
            )
        else:
            resolved[group_canon] = dep
            resolved_versions[group_canon] = version

    deduplicated: list[str] = []
    emitted: set[str] = set()
    for dep in locked_dependencies or []:
        canon = canon_by_dep[dep]
        if canon in excluded:
            continue
        if canon in resolved:
            if canon in emitted:
                continue
            emitted.add(canon)
            deduplicated.append(resolved[canon])
            continue
        # No pinned entry anywhere for this canonical name -- pass
        # through as-is, at its own original position.
        deduplicated.append(dep)
    return deduplicated, resolved_versions, tuple(several)


def _deduplicated_locked_dependencies(
    locked_dependencies: list[str] | None,
) -> list[str]:
    """Collapse *locked_dependencies* to one entry per PEP 503-canonicalized
    name among its exact-pinned entries, preserving order -- see
    :func:`_dedup_and_locked_versions`, which this delegates to.
    """
    return _dedup_and_locked_versions(locked_dependencies)[0]


def _locked_transitive_only_dependencies(
    metadata: ProjectMetadata,
    *,
    deduplicated_locked: list[str] | None = None,
) -> list[str]:
    """Return *metadata*'s locked (e.g. ``poetry.lock``-resolved) dependencies
    that aren't already a direct dependency, so a package declared both
    directly and in the lock gets one edge, not two: the direct one. An
    extras-only package so keeps its ``hasOptionalDependency`` edge when
    locked: a flat ``name==version`` lock list does not show a package is
    required (``poetry.lock`` puts extras-only packages in ``main``).

    Names are compared PEP 503-canonicalized (lowercased, ``-``/``_``/``.``
    folded to ``-``) since a lock file's resolved package names are
    normalised while the author's ``pyproject.toml`` spelling (e.g.
    ``"Django"``) may not be -- comparing raw, unnormalised names would
    treat those as different packages and double-emit the edge this
    function exists to avoid. See ``_try_read_poetry()`` in
    ``pitloom.extract.project.pyproject`` for why this is source-stage-only.

    *deduplicated_locked*, when given, is used as-is instead of calling
    :func:`_deduplicated_locked_dependencies` again -- :func:`build` computes
    both it and the locked version map once via :func:`_dedup_and_locked_versions`
    so a genuine name/version conflict in ``locked_dependencies`` only logs
    its ``lock-entry-conflict`` warning once per document, not once
    per caller.
    """
    direct_names = {_canonical_name(dep) for dep in metadata.dependencies}
    locked = (
        deduplicated_locked
        if deduplicated_locked is not None
        else _deduplicated_locked_dependencies(metadata.locked_dependencies)
    )
    return [dep for dep in locked if _canonical_name(dep) not in direct_names]


# pylint: disable-next=useless-return
def _locked_dependencies_completeness(metadata: ProjectMetadata) -> str | None:
    """Return the `RelationshipCompleteness` value for the locked-only
    `dependsOn` edges :func:`_locked_transitive_only_dependencies`
    produces, or `None` to leave it unset.

    Conservatively returns ``None`` (unset): while a resolver lock represents
    a resolved dependency graph, extractors may legitimately omit
    unrepresentable dependencies (such as VCS/path sources, non-default groups,
    or marker-ambiguous variants). Asserting ``complete`` would overstate
    completeness for partial closures, so leaving it unset makes no
    unverifiable claim.
    """
    del metadata
    return None


def _extract_locked_version_map(
    locked_dependencies: list[str] | None,
) -> dict[str, str]:
    """Map canonical package names to their exact locked version string.

    Enables direct dependencies declared as ranges (e.g. ``requests>=2.0``)
    to resolve to their authoritative locked version rather than falling back
    to introspecting Pitloom's host environment. See
    :func:`_dedup_and_locked_versions`, which this delegates to -- :func:`build`
    calls that shared helper directly instead of this function, so a
    dependency's pin is parsed once per document, not once per caller.
    """
    return _dedup_and_locked_versions(locked_dependencies)[1]


def _prefetch_combined_release_info(
    groups: ProjectDependencies,
    locked_versions: dict[str, str] | None = None,
    locked_hashes: dict[str, LockedHash] | None = None,
    *,
    offline: bool = False,
) -> dict[tuple[str, str | None], dict[str, Any] | None] | None:
    """Prefetch PyPI release info once for every dependency a document will
    emit -- direct and lock-resolved-transitive alike -- so the result can
    be shared across both :func:`add_dependencies` calls in :func:`build`
    instead of each call paying for its own network round-trip; ``None`` when
    *offline*.

    Fetches the versions *groups* resolved
    (:func:`~pitloom.assemble.spdx3._dep_groups.project_dependencies`), so
    a version is resolved, and a conflict warned of, once; a direct
    reference (``name @ URL``) is not fetched, nor a package that *locked_hashes*,
    the lock's (*locked_versions* its versions of the direct ones), and its
    installed copy seem to fill
    (:func:`~pitloom.assemble.spdx3._dep_local_fields.seems_filled_locally`)."""
    if offline:
        return None
    hashes = locked_hashes or {}
    return _prefetch_pypi_release_infos(
        (group.name, group.version)
        for listed, versions in (
            (groups.direct, locked_versions or {}),
            (groups.transitive, None),
        )
        for group in listed.groups
        if group.on_pypi and not seems_filled_locally(group, hashes, versions)
    )
