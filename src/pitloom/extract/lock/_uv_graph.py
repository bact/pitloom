# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``uv.lock`` package table as a graph: scanning ``[[package]]`` entries,
finding the project's own entry, resolving a dependency reference to exactly
one entry and walking the transitive set (including the extras a dependency
requests).

See also: :mod:`pitloom.extract.lock.uv`, the extractor that reads the lock
file and calls these functions.
"""

from __future__ import annotations

import logging
from collections import deque
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from packaging.utils import canonicalize_name

from pitloom.core.value_strength import strength_of
from pitloom.extract.lock.common import (
    distinct_versions,
    find_first_present_key,
    is_same_version,
    is_usable_name,
    is_usable_version,
    note_several_versions,
    other_versions,
    stated_versions,
    warn_conflicting_versions,
    warn_malformed_entry_not_table,
    warn_missing_name,
    warn_missing_version,
    warn_non_registry_source,
)
from pitloom.messages.lock_files import (
    DEPENDENCIES_LIST_LINE,
    EXTRA_LIST_LINE,
    KEY_ITEMS_LINE,
    KEY_TABLE_LINE,
    KEY_TEXT_OR_LIST_LINE,
    NO_EXTRA_LINE,
    NO_MATCH_LINE,
    NO_NAME_LINE,
    NOT_IN_TABLE_LINE,
    REFERENCE_VERSION_LINE,
    Said,
    say_lock_entry,
    say_lock_file,
)

log = logging.getLogger(__name__)

#: How a line names this lock.
_LOCK_NAME = "uv.lock"

#: ``source`` keys of a package with no registry version to pin (``url`` is a
#: direct wheel/sdist source).
_NON_REGISTRY_SOURCE_KEYS = ("git", "url", "path", "directory", "editable", "virtual")

#: ``source`` keys of the project's own entry (a local or workspace member).
_ROOT_SOURCE_KEYS = ("editable", "virtual")

#: The entries of each package (by its PEP 503 name) that a project's
#: references name.
Reached = dict[str, list[dict[str, Any]]]


def scan_packages(
    packages: Iterable[object], *, warn: bool = True
) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    """One pass over the ``[[package]]`` list: the canonical-name index for
    :func:`collect_transitive_dependencies` and the root candidates for
    :func:`find_root_package`.

    A non-table entry or one with a missing or invalid ``name`` is skipped,
    with a ``WARNING:`` unless *warn* is false.
    """
    by_name: dict[str, list[dict[str, Any]]] = {}
    root_candidates: list[dict[str, Any]] = []
    for pkg in packages:
        if not isinstance(pkg, dict):
            if warn:
                warn_malformed_entry_not_table(_LOCK_NAME, "package", pkg)
            continue
        name = pkg.get("name")
        if not is_usable_name(name):
            if warn:
                warn_missing_name(_LOCK_NAME, "package", name)
            continue
        # Canonical names: a reference and an entry may differ in
        # case/separators only.
        by_name.setdefault(canonicalize_name(name), []).append(pkg)
        source = pkg.get("source")
        if (
            isinstance(source, dict)
            and find_first_present_key(source, _ROOT_SOURCE_KEYS) is not None
        ):
            root_candidates.append(pkg)
    return by_name, root_candidates


def find_root_package(
    candidates: list[dict[str, Any]],
    expected_name: str | None,
    lock_path: Path | None = None,
) -> dict[str, Any] | None:
    """The project's own entry among *candidates* (the ``editable``/
    ``virtual`` entries from :func:`scan_packages`), else ``None``.

    *expected_name* picks the match among a workspace's members. Without a
    name only a sole candidate is taken; with no match, or several
    candidates and no name, ``None`` after a ``WARNING:``.
    """
    # Never take the first of several: it could be another member's entry,
    # attributing its dependencies to this project.
    if not candidates:
        return None

    if expected_name:
        expected = canonicalize_name(expected_name)
        for pkg in candidates:
            name = pkg.get("name")
            if isinstance(name, str) and canonicalize_name(name) == expected:
                return pkg
    elif len(candidates) == 1:
        return candidates[0]

    file = _LOCK_NAME if lock_path is None else lock_path
    if expected_name:
        say_lock_file(
            log,
            NO_MATCH_LINE,
            file=file,
            number=len(candidates),
            package=expected_name,
        )
    else:
        say_lock_file(log, NO_NAME_LINE, file=file, number=len(candidates))
    return None


def _note_several(name: str, versions: list[object], entries: object) -> None:
    """Note *name* as pinned at the several *versions* its entries state
    (:func:`~pitloom.extract.lock.common.note_several_versions`). An entry
    with no version, or an empty one, is absent and no candidate (step 8
    Q16, ruled 2026-12-21), so fewer than two releases stated notes
    nothing; a version that is not text notes nothing either. *entries*: all of
    the package in the lock, whether or not the project refers to them."""
    stated = [v for v in versions if strength_of("version", v) is not None]
    texts = [version for version in stated if isinstance(version, str)]
    if len(texts) != len(stated):
        return
    releases = distinct_versions((name, v) for v in texts)
    if len(releases) > 1:
        held = stated_versions(entries).get(canonicalize_name(name), [])
        others = other_versions(releases, held)
        note_several_versions(name, releases, others)


def entries_for_reference(
    dep_ref: object, by_name: dict[str, list[dict[str, Any]]]
) -> list[dict[str, Any]]:
    """The ``[[package]]`` entries *dep_ref* names, in the table's order,
    silently. Its ``version``, then its ``source``, which uv writes for a
    package with several entries, pick among them; a ``source`` that no entry
    of that version has picks none out."""
    name = dep_ref.get("name") if isinstance(dep_ref, dict) else None
    if not isinstance(dep_ref, dict) or not is_usable_name(name):
        return []
    entries = by_name.get(canonicalize_name(name), [])
    if "version" in dep_ref:
        entries = [e for e in entries if _one_version([dep_ref, e])]
    if "source" not in dep_ref:
        return entries
    return [e for e in entries if e.get("source") == dep_ref["source"]] or entries


def _one_version(tables: list[dict[str, Any]]) -> bool:
    """Whether every one of *tables* states one ``version``, of one release."""
    versions = [table.get("version") for table in tables]
    first = versions[0]
    return isinstance(first, str) and all(
        isinstance(v, str) and is_same_version(v, first) for v in versions
    )


def reach_entries(
    root: dict[str, Any], by_name: dict[str, list[dict[str, Any]]]
) -> Reached:
    """The entries of each package (by its PEP 503 name) that the project's
    entry *root* names in its ``dependencies`` and its own extras and, in
    turn, the dependencies and requested extras of those entries, in the
    order met, silently. The two count together: a base and its extra never
    hold two versions in one environment, so two mean a fork."""
    optional = root.get("optional-dependencies")
    extras = sorted(optional) if isinstance(optional, dict) else []
    refs = [ref for extra in (None, *extras) for ref in _stated_refs(root, extra)]
    reached: Reached = {}
    seen: set[tuple[int, str | None]] = set()
    queue: deque[object] = deque(refs)
    while queue:
        dep_ref = queue.popleft()
        for entry in entries_for_reference(dep_ref, by_name):
            for extra in (None, *_requested_extras(dep_ref)):
                if (id(entry), extra) in seen:
                    continue
                seen.add((id(entry), extra))
                queue.extend(_stated_refs(entry, extra))
            known = reached.setdefault(canonicalize_name(entry["name"]), [])
            if not any(entry is other for other in known):
                known.append(entry)
    return reached


def _requested_extras(dep_ref: Any) -> list[str]:
    """The extras that *dep_ref*, a reference table, requests; none for a value
    of the wrong type (:func:`_enqueue_requested_extras` says it)."""
    value = dep_ref.get("extra") or dep_ref.get("extras")
    names = value if isinstance(value, list) else [value]
    return [name for name in names if isinstance(name, str)]


def _stated_refs(entry: dict[str, Any], extra: str | None) -> list[object]:
    """The references *entry* states in its ``dependencies``, or those of its
    *extra*; none for a value of the wrong type."""
    refs = entry.get("dependencies")
    if extra is not None:
        extras = entry.get("optional-dependencies")
        refs = _of_extra(extras, extra) if isinstance(extras, dict) else None
    return refs if isinstance(refs, list) else []


def _of_extra(extras: dict[str, Any], extra: str) -> object:
    """The value of *extra* in an entry's ``optional-dependencies``: of the
    key spelt so, else of the first of that PEP 503 name, else ``None``."""
    canonical = canonicalize_name(extra)
    same = (v for k, v in extras.items() if canonicalize_name(k) == canonical)
    return extras[extra] if extra in extras else next(same, None)


def resolved_entries(
    dep_ref: dict[str, Any],
    by_name: dict[str, list[dict[str, Any]]],
    reached: Reached,
    said: Said,
) -> list[dict[str, Any]]:
    """The ``[[package]]`` entries a dependency reference resolves to, all of
    one version; none after a ``WARNING:`` for a malformed reference, a
    package that *reached* (the entries the project's references name) holds
    at several versions, or one not in the table, at all or at the stated
    version. Markers are never evaluated. *said*: the memo of the walk, so a
    package is said once however many references name it."""
    name = dep_ref.get("name")
    if not is_usable_name(name):
        warn_missing_name(_LOCK_NAME, "dependencies", name)
        return []
    canonical = canonicalize_name(name)
    if canonical not in by_name:
        say_lock_entry(log, NOT_IN_TABLE_LINE, file=_LOCK_NAME, package=name, said=said)
        return []
    entries = entries_for_reference(dep_ref, by_name)
    if not entries:
        say_lock_entry(
            log,
            REFERENCE_VERSION_LINE,
            file=_LOCK_NAME,
            package=name,
            lock_value=dep_ref["version"],
            said=said,
        )
        return []
    met = reached[canonical]
    if len(met) > 1 and not _one_version(met):
        versions = [entry.get("version") for entry in met]
        warn_conflicting_versions(
            _LOCK_NAME,
            name,
            {"no version" if v is None else str(v) for v in versions},
            said=said,
        )
        _note_several(name, versions, by_name[canonical])
        return []
    return entries


def collect_transitive_dependencies(
    root_dependencies: list[object],
    by_name: dict[str, list[dict[str, Any]]],
    reached: Reached,
    said: Said | None = None,
) -> list[str]:
    """Every package reachable from the root's ``dependencies``, as exact
    pins (breadth-first).

    A reference that does not resolve (:func:`resolved_entries`) is skipped
    and not walked into. *reached*: :func:`reach_entries` of the project.
    """
    # The installed set is the closure of the graph, not its first layer;
    # canonical names guard against diamonds and cycles.
    dependencies: dict[str, str | None] = {}
    visited: set[int] = set()
    visited_extras: set[tuple[int, str]] = set()
    if said is None:
        said = set()
    queue: deque[object] = deque(root_dependencies)
    while queue:
        dep_ref = queue.popleft()
        if not isinstance(dep_ref, dict):
            warn_malformed_entry_not_table(_LOCK_NAME, "dependencies", dep_ref)
            continue
        for pkg in resolved_entries(dep_ref, by_name, reached, said):
            canonical_name = canonicalize_name(pkg["name"])
            if canonical_name not in dependencies:
                dependencies[canonical_name] = pinned_dep_for_entries(
                    reached[canonical_name], said
                )
            if id(pkg) not in visited:
                visited.add(id(pkg))
                _enqueue_dependencies(pkg, queue, said)
            _enqueue_requested_extras(dep_ref, pkg, visited_extras, queue, said)
    return [pin for pin in dependencies.values() if pin is not None]


def _enqueue_dependencies(
    pkg: dict[str, Any], queue: deque[object], said: Said
) -> None:
    """Enqueue *pkg*'s own ``dependencies``."""
    nested = pkg.get("dependencies")
    if isinstance(nested, list):
        queue.extend(nested)
    elif nested is not None:
        say_lock_entry(
            log,
            DEPENDENCIES_LIST_LINE,
            file=_LOCK_NAME,
            package=pkg["name"],
            lock_key="dependencies",
            value_type=nested,
            said=said,
        )


def _enqueue_requested_extras(
    dep_ref: dict[str, Any],
    pkg: dict[str, Any],
    visited_extras: set[tuple[int, str]],
    queue: deque[object],
    said: Said,
) -> None:
    """Enqueue dependencies from *pkg*'s ``optional-dependencies`` table
    for any extra requested by *dep_ref*, skipping already-visited extras
    to guard against cycles."""
    request_key = "extra" if dep_ref.get("extra") else "extras"
    extra_val = dep_ref.get(request_key)
    if not extra_val:
        return
    package = pkg["name"]
    if isinstance(extra_val, str):
        requested_extras = [extra_val]
    elif isinstance(extra_val, list):
        requested_extras = [e for e in extra_val if isinstance(e, str)]
        if len(requested_extras) != len(extra_val):
            say_lock_entry(
                log,
                KEY_ITEMS_LINE,
                file=_LOCK_NAME,
                package=package,
                lock_key=request_key,
                said=said,
            )
    else:
        say_lock_entry(
            log,
            KEY_TEXT_OR_LIST_LINE,
            file=_LOCK_NAME,
            package=package,
            lock_key=request_key,
            value_type=extra_val,
            said=said,
        )
        return
    opt_deps_map = pkg.get("optional-dependencies", {})
    if not isinstance(opt_deps_map, dict):
        say_lock_entry(
            log,
            KEY_TABLE_LINE,
            file=_LOCK_NAME,
            package=package,
            lock_key="optional-dependencies",
            value_type=opt_deps_map,
            said=said,
        )
        return

    for extra_name in requested_extras:
        extra_canon = canonicalize_name(extra_name)
        extra_key = (id(pkg), extra_canon)
        if extra_key in visited_extras:
            continue
        visited_extras.add(extra_key)
        extra_deps = _of_extra(opt_deps_map, extra_name)
        if extra_deps is None:
            # Stale or hand-edited lock: warn, do not skip silently.
            say_lock_entry(
                log,
                NO_EXTRA_LINE,
                file=_LOCK_NAME,
                package=package,
                extra_name=extra_name,
                lock_key="optional-dependencies",
                said=said,
            )
            continue
        if isinstance(extra_deps, list):
            queue.extend(extra_deps)
        else:
            say_lock_entry(
                log,
                EXTRA_LIST_LINE,
                file=_LOCK_NAME,
                package=package,
                lock_key="optional-dependencies",
                extra_name=extra_name,
                value_type=extra_deps,
                said=said,
            )


def pinned_dep_for_entries(entries: list[dict[str, Any]], said: Said) -> str | None:
    """:func:`pinned_dep_for_package` of a package's *entries*, all of one
    version from several sources: of the first that is not a registry's, since
    the pin would then not name what every environment installs."""
    other = next((e for e in entries if _non_registry_source(e) is not None), None)
    return pinned_dep_for_package(entries[0] if other is None else other, said)


def _non_registry_source(pkg: dict[str, Any]) -> str | None:
    """The key of *pkg*'s source when it is no registry, else ``None``."""
    source = pkg.get("source")
    if not isinstance(source, dict):
        return None
    return find_first_present_key(source, _NON_REGISTRY_SOURCE_KEYS)


def pinned_dep_for_package(pkg: dict[str, Any], said: Said | None = None) -> str | None:
    """``name==version`` for one ``[[package]]`` entry; ``None`` when it is
    non-registry-sourced or lacks a usable version (each with a
    ``WARNING:``, said once when *said* is shared)."""
    name = pkg["name"]
    non_registry_source = _non_registry_source(pkg)
    if non_registry_source is not None:
        warn_non_registry_source(_LOCK_NAME, name, non_registry_source, said)
        return None
    version = pkg.get("version")
    if not is_usable_version(version):
        warn_missing_version(_LOCK_NAME, name, said)
        return None
    return f"{name}=={version}"
