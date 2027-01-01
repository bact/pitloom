# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Extractor for resolved dependencies from a ``uv.lock``.

Source-stage only, like ``poetry.lock`` and ``pylock.toml``: used by
``loom project``/``loom generate``, never by ``loom wheel``/``embed-wheel``
or ``loom env``.

The project's own entry (``source.editable`` or ``source.virtual``)
supplies the main ``dependencies``, each resolved only when exactly one
candidate exists; an ambiguous or marker-conditional name is skipped with a
``WARNING:``. The project's own extras and dev groups are excluded, but an
extra a dependency itself requests (``uvicorn[standard]``) is walked. The
project's own extras are pinned separately, direct references only:
:func:`extract_uv_lock_extra_pins`.

See also: :mod:`pitloom.extract.lock._uv_graph` (the package-table walk),
:mod:`pitloom.extract.lock.poetry` and :mod:`pitloom.extract.lock.pylock`
(siblings of the same shape) and :mod:`pitloom.extract.lock.cascade`
(which calls this and ranks it against the other formats).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from packaging.utils import canonicalize_name

from pitloom.extract.lock._uv_graph import (
    collect_transitive_dependencies,
    find_root_package,
    pinned_dep_for_entries,
    reach_entries,
    resolved_entries,
    scan_packages,
)
from pitloom.extract.lock.common import (
    is_format_version_number,
    load_lock_toml,
    load_pyproject_beside,
    note_unpinned_versions,
    warn_not_genuine_lock_file,
    warn_top_level_key_wrong_type,
)
from pitloom.messages.lock_files import (
    NO_ROOT_LINE,
    OWN_EXTRA_LIST_LINE,
    OWN_EXTRAS_TABLE_LINE,
    ROOT_KEY_LINE,
    Said,
    say_lock_entry,
    say_lock_file,
)

log = logging.getLogger(__name__)

#: How a line names this lock.
_LOCK_NAME = "uv.lock"

__all__ = ["extract_uv_lock_dependencies", "extract_uv_lock_extra_pins"]


def _expected_project_name(project_dir: Path) -> str | None:
    """The bare ``[project].name`` from *project_dir*'s ``pyproject.toml``,
    else ``None``; only disambiguates a workspace lock's local entries."""
    data = load_pyproject_beside(project_dir)
    if data is None:
        return None
    project_table = data.get("project", {})
    if not isinstance(project_table, dict):
        return None
    name = project_table.get("name")
    return name if isinstance(name, str) and name else None


def _read_root_package(
    project_dir: Path, expected_name: str | None, *, warn_entries: bool = True
) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]]] | None:
    """Return the project's own ``[[package]]`` entry in *project_dir*'s
    ``uv.lock`` and the lock's canonical-name package index, or ``None``
    (after a ``WARNING:`` for anything but an absent file) when the lock or
    its root entry is unusable -- see :func:`extract_uv_lock_dependencies`.
    *warn_entries* false: a malformed package entry is skipped silently
    (a second read of a lock whose first read warned of it)."""
    lock_path = project_dir / _LOCK_NAME
    data = load_lock_toml(lock_path)
    if data is None:
        return None
    # The format marker is a flat top-level int ``version``.
    if not is_format_version_number(data.get("version")):
        warn_not_genuine_lock_file(lock_path, "version")
        return None

    packages = data.get("package", [])
    if not isinstance(packages, list):
        warn_top_level_key_wrong_type(lock_path, "package", packages, "list")
        return None
    by_name, root_candidates = scan_packages(packages, warn=warn_entries)

    if not expected_name:
        # An unresolved name arrives as ``""``, not ``None``: both fall back.
        expected_name = _expected_project_name(project_dir)
    if not root_candidates:
        say_lock_file(log, NO_ROOT_LINE, file=lock_path)
        return None
    # No match among candidates: find_root_package has warned.
    root = find_root_package(root_candidates, expected_name, lock_path=lock_path)
    return None if root is None else (root, by_name)


def extract_uv_lock_dependencies(
    project_dir: Path, expected_name: str | None = None, said: Said | None = None
) -> list[str] | None:
    """The project's transitive main/runtime dependencies from the
    ``uv.lock`` beside ``pyproject.toml``, as exact-pin strings.

    *expected_name* disambiguates a workspace lock's local entries (see
    :func:`~pitloom.extract.lock._uv_graph.find_root_package`); omitted, it
    is read from ``pyproject.toml``. ``None`` means no usable lock or root
    entry; ``[]`` is a real lock whose root has no runtime dependencies. A
    package that the project's extras reach at another version is a fork: a
    ``WARNING:`` and no pin.
    *said*: the memo of the run (the cascade's), so a line is said once
    between this walk and :func:`extract_uv_lock_extra_pins`; omitted, one
    per call.
    """
    loaded = _read_root_package(project_dir, expected_name)
    if loaded is None:
        return None
    root, by_name = loaded

    root_dependencies = root.get("dependencies", [])
    if not isinstance(root_dependencies, list):
        say_lock_file(
            log,
            ROOT_KEY_LINE,
            file=project_dir / _LOCK_NAME,
            lock_key="dependencies",
            value_type=root_dependencies,
        )
        return None

    reached = reach_entries(root, by_name)
    pins = collect_transitive_dependencies(root_dependencies, by_name, reached, said)
    note_unpinned_versions([one for held in by_name.values() for one in held], pins)
    return pins


def extract_uv_lock_extra_pins(
    project_dir: Path,
    expected_name: str | None,
    wanted: frozenset[str],
    said: Said | None = None,
) -> list[str]:
    """Exact pins for the requirements the project's own extras list
    directly (the root entry's ``optional-dependencies`` table), limited
    to the PEP 503 names in *wanted*; no transitive walk.

    A table or an extra of the wrong type is left out with a ``WARNING:``. A
    reference resolves as in the runtime walk: a package that the project's
    references, runtime and extras alike, name at several versions, or a
    non-registry one, is skipped with its
    ``WARNING:``, said once between this pass and the runtime walk when both
    share *said*.
    """
    if not wanted:
        return []
    # Read after the runtime pass accepted this same file and warned of its
    # malformed entries.
    root, by_name = _read_root_package(
        project_dir, expected_name, warn_entries=False
    ) or ({}, {})
    said = set() if said is None else said
    reached = reach_entries(root, by_name)
    pins: dict[str, str | None] = {}
    for ref in _wanted_refs(root, wanted):
        name = canonicalize_name(ref["name"])
        if resolved_entries(ref, by_name, reached, said) and name not in pins:
            pins[name] = pinned_dep_for_entries(reached[name], said)
    return [pin for pin in pins.values() if pin is not None]


def _own_extras(root: dict[str, Any]) -> Iterator[list[Any]]:
    """The references of each of the project's own extras in its entry
    *root*'s ``optional-dependencies``, extras in sorted order;
    a table or an extra of the wrong type is left out with a ``WARNING:``."""
    optional = root.get("optional-dependencies", {})
    if not isinstance(optional, dict):
        say_lock_entry(
            log,
            OWN_EXTRAS_TABLE_LINE,
            file=_LOCK_NAME,
            package=root["name"],
            lock_key="optional-dependencies",
            value_type=optional,
        )
        return
    for extra in sorted(optional):
        refs = optional[extra]
        if isinstance(refs, list):
            yield refs
            continue
        say_lock_entry(
            log,
            OWN_EXTRA_LIST_LINE,
            file=_LOCK_NAME,
            package=root["name"],
            lock_key="optional-dependencies",
            extra_name=extra,
            value_type=refs,
        )


def _wanted_refs(
    root: dict[str, Any], wanted: frozenset[str]
) -> Iterator[dict[str, Any]]:
    """The references to a name in *wanted* among the project's own extras
    (:func:`_own_extras`); anything else is skipped silently."""
    for refs in _own_extras(root):
        for ref in refs:
            name = ref.get("name") if isinstance(ref, dict) else None
            if isinstance(name, str) and canonicalize_name(name) in wanted:
                yield ref
