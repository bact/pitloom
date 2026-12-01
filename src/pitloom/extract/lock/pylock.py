# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Extractor for resolved dependencies from a PEP 751 ``pylock.toml``.

See also: :mod:`pitloom.extract.lock.poetry` (the ``poetry.lock``
extractor this module mirrors in shape -- same source-stage-only scoping,
same ``name==version`` output, same "no silent deviations" warning
policy) and :mod:`pitloom.extract.lock.cascade` (the cascade
module that calls this extractor and overlays its output onto
``ProjectMetadata.locked_dependencies``, in priority order against every
other lock format).

``pylock.toml`` (PEP 751) is the build-backend-agnostic Python
interoperability standard for recording a fully resolved dependency set --
produced by tools like ``uv``, ``pdm``, and ``poetry`` (via ``export``),
consumed only by installers, never by a PEP 517 build backend. That makes
it a **source-stage-only** artifact, the same class as ``poetry.lock``:
appropriate for ``loom project``/``loom generate`` (a static file sitting
next to ``pyproject.toml``), never for ``loom wheel``/``embed-wheel`` (the
real wheel's own metadata is ground truth and never consults a lock) or
``loom env`` (live introspection of what's actually installed is strictly
more authoritative than a lock that may be stale relative to it).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from packaging.markers import InvalidMarker
from packaging.utils import canonicalize_name

from pitloom.core.internal_error import reraise_internal
from pitloom.core.pep508 import parse_marker
from pitloom.extract.lock.common import (
    find_first_present_key,
    is_usable_name,
    is_usable_version,
    load_lock_toml,
    resolve_pinned_dependencies,
    warn_malformed_entry_not_table,
    warn_missing_name,
    warn_missing_version,
    warn_non_registry_source,
    warn_top_level_key_wrong_type,
)
from pitloom.messages.lock_files import (
    FORMAT_MARKER_LINE,
    KEY_TEXT_LINE,
    MARKER_LINE,
    TOP_GROUPS_LINE,
    TOP_KEY_MISSING_LINE,
    TOP_KEY_TEXT_LINE,
    VERSION_MAJOR_LINE,
    VERSION_MINOR_LINE,
    VERSION_SHAPE_LINE,
    say_lock_entry,
    say_lock_file,
)

log = logging.getLogger(__name__)

__all__ = ["extract_pylock_dependencies"]

#: How a line names this lock.
_LOCK_NAME = "pylock.toml"

_NON_REGISTRY_SOURCE_KEYS = ("vcs", "directory", "archive")

#: PEP 751 and PEP 508 marker variables naming which extras/
#: dependency-groups are active for a given consumption -- the only ones
#: this extractor's marker handling understands (see
#: :func:`_group_marker_excludes`). Every other PEP 508 marker variable
#: (``python_version``, ``sys_platform``, etc.) is deliberately left
#: unevaluated, the same "no marker evaluation" limitation this format
#: shares with every sibling lock format -- evaluating those against
#: Pitloom's own running interpreter/platform would make the SBOM's
#: contents depend on which machine generated it, violating this repo's
#: determinism requirement.
_GROUP_MARKER_VARIABLES = frozenset({"extra", "extras", "dependency_groups"})

#: The highest ``lock-version`` this extractor understands, as
#: ``(major, minor)``. PEP 751 defines only ``"1.0"`` to date. A
#: consumer must reject a different *major* version outright (a future
#: 2.x could change the schema incompatibly) but may still read a newer
#: *minor* version within the same major (additive, backward-compatible
#: fields only, per PEP 751) -- with a warning that some of its content
#: may go unrecognised.
_SUPPORTED_LOCK_FILE_VERSION = (1, 0)


def _parse_lock_version(lock_version: str) -> tuple[int, int] | None:
    """Parse a ``lock-version`` string as ``(major, minor)``, or
    ``None`` if it isn't a plain ``major.minor`` pair of non-negative
    integers -- PEP 751's own grammar for this field, rejecting a value
    like ``"2"``, ``"1.0.0"``, or ``"garbage"`` that isn't shaped like a
    version at all."""
    parts = lock_version.split(".")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        return None
    return int(parts[0]), int(parts[1])


def _extract_validated_packages(
    lock_path: Path, data: dict[str, Any]
) -> list[object] | None:
    """Validate top-level PEP 751 keys and return the packages list, or None."""
    raw_lock_version = data.get("lock-version")
    parsed_version = (
        _parse_lock_version(raw_lock_version)
        if isinstance(raw_lock_version, str)
        else None
    )
    if parsed_version is None:
        if isinstance(raw_lock_version, str):
            say_lock_file(
                log,
                VERSION_SHAPE_LINE,
                file=lock_path,
                lock_key="lock-version",
                lock_value=raw_lock_version,
            )
        else:
            say_lock_file(
                log, FORMAT_MARKER_LINE, file=lock_path, lock_key="lock-version"
            )
        return None
    major, minor = parsed_version
    supported_major, supported_minor = _SUPPORTED_LOCK_FILE_VERSION
    if major != supported_major:
        say_lock_file(
            log,
            VERSION_MAJOR_LINE,
            file=lock_path,
            lock_key="lock-version",
            lock_value=raw_lock_version,
            number=supported_major,
        )
        return None
    if minor > supported_minor:
        say_lock_file(
            log,
            VERSION_MINOR_LINE,
            file=lock_path,
            lock_key="lock-version",
            lock_value=raw_lock_version,
        )

    created_by = data.get("created-by")
    if not isinstance(created_by, str) or not created_by.strip():
        if "created-by" in data:
            say_lock_file(
                log,
                TOP_KEY_TEXT_LINE,
                file=lock_path,
                lock_key="created-by",
                value_type=created_by,
            )
        else:
            say_lock_file(
                log, TOP_KEY_MISSING_LINE, file=lock_path, lock_key="created-by"
            )
        return None

    if "packages" not in data:
        say_lock_file(log, TOP_KEY_MISSING_LINE, file=lock_path, lock_key="packages")
        return None

    packages = data["packages"]
    if not isinstance(packages, list):
        warn_top_level_key_wrong_type(lock_path, "packages", packages, "list")
        return None
    return packages


def extract_pylock_dependencies(project_dir: Path) -> list[str] | None:
    """Read ``pylock.toml`` next to ``pyproject.toml`` and return its
    resolved packages as exact-pin PEP 508 strings.

    Returns ``None`` when no ``pylock.toml`` is present, it can't be
    parsed, or its declared ``lock-version`` is unsupported -- this is
    optional enrichment, never a requirement, and ``None`` (as opposed
    to a valid-but-empty ``[]``) tells :mod:`pitloom.extract.lock.cascade`'s
    cascade this source doesn't apply here, so a lower-priority source
    can still be tried, rather than a genuinely dependency-free lock
    file being confused with an absent/unusable one.

    Unlike ``poetry.lock``, PEP 751 has no ``groups``-style per-package
    membership *field*: a ``pylock.toml`` can bundle more than one
    dependency-group's packages in a single flattened ``[[packages]]``
    list, distinguished only by an optional per-package ``marker`` string
    referencing the pseudo-environment variables ``extras``/
    ``dependency_groups`` (e.g. ``"'dev' in dependency_groups"``). This
    extractor filters to the file's own declared ``default-groups`` (no
    extras) the same way ``poetry.lock``/``pdm.lock`` filter to their
    ``main``/``default`` group -- see :func:`_group_marker_excludes`.
    """
    lock_path = project_dir / "pylock.toml"
    data = load_lock_toml(lock_path)
    if data is None:
        return None

    packages = _extract_validated_packages(lock_path, data)
    if packages is None:
        return None

    environment = _default_group_environment(lock_path, data)

    pairs = [
        pair
        for pair in (_pinned_pair_for_package(pkg, environment) for pkg in packages)
        if pair is not None
    ]
    return resolve_pinned_dependencies(pairs, _LOCK_NAME)


def _default_group_environment(
    lock_path: Path, data: dict[str, Any]
) -> dict[str, frozenset[str]]:
    """Build the ``dependency_groups``/``extras`` pseudo-environment
    representing "no extras, only the file's own declared
    ``default-groups``" -- the same runtime-only scope
    ``poetry.lock``/``pdm.lock`` restrict to via their ``main``/
    ``default`` group filters. A missing or malformed ``default-groups``
    key is treated as ``[]`` (no default group at all) with a
    ``WARNING:``, rather than silently keeping every group active."""
    default_groups = data.get("default-groups", [])
    if not isinstance(default_groups, list) or not all(
        isinstance(g, str) for g in default_groups
    ):
        say_lock_file(
            log,
            TOP_GROUPS_LINE,
            file=lock_path,
            lock_key="default-groups",
            value_type=default_groups,
        )
        default_groups = []
    return {
        "dependency_groups": frozenset(canonicalize_name(g) for g in default_groups),
        "extras": frozenset(),
    }


def _evaluate_group_leaf(
    node: tuple[Any, Any, Any], environment: dict[str, frozenset[str]]
) -> bool | None:
    """Evaluate one marker leaf ``(lhs, op, rhs)`` against *environment*,
    or ``None`` ("unknown") when it isn't an ``in``/``not in``/``==``/``!=``
    clause naming an ``extra``/``extras``/``dependency_groups`` variable --
    see :func:`_group_marker_excludes` for why every other PEP 508 marker
    variable is treated as unknown rather than really evaluated."""
    lhs, raw_op, rhs = node
    op = str(raw_op)
    lhs_str, rhs_str = str(lhs), str(rhs)
    if rhs_str in _GROUP_MARKER_VARIABLES:
        variable, literal = rhs_str, lhs_str
        is_reversed = False
    elif lhs_str in _GROUP_MARKER_VARIABLES:
        variable, literal = lhs_str, rhs_str
        is_reversed = True
    else:
        return None

    if variable in ("dependency_groups", "extras"):
        # Under PEP 751, dependency_groups and extras are sets of strings.
        # Membership is tested strictly via `literal in variable` or
        # `literal not in variable` (set membership). Set-to-string equality
        # (`!=` / `==`) and reversed `set in string` are not membership.
        if is_reversed or op not in ("in", "not in"):
            return None
        active_set = environment.get(variable, frozenset())
        member = canonicalize_name(literal) in active_set
        return member if op == "in" else not member

    # variable == "extra" (PEP 508 singular string variable). Equality
    # commutes, so is_reversed doesn't matter for ==/!=. in/not in do care
    # about operand order the same way the plural branch above does --
    # `extra in 'devtools'` (variable on the left) tests substring
    # containment in the wrong direction, not membership, so it's
    # rejected as unknown rather than guessed at.
    if op in ("in", "not in") and is_reversed:
        return None
    if op not in ("==", "!=", "in", "not in"):
        return None
    active_set = environment.get("extras", frozenset())
    member = canonicalize_name(literal) in active_set
    return member if op in ("==", "in") else not member


def _all3(values: list[bool | None]) -> bool | None:
    """3-valued ``all()``: ``False`` if any value is ``False``, else
    ``None`` if any value is ``None``, else ``True``."""
    if any(v is False for v in values):
        return False
    return None if any(v is None for v in values) else True


def _any3(values: list[bool | None]) -> bool | None:
    """3-valued ``any()``: ``True`` if any value is ``True``, else
    ``None`` if any value is ``None``, else ``False``."""
    if any(v is True for v in values):
        return True
    return None if any(v is None for v in values) else False


def _evaluate_group_node(
    node: Any, environment: dict[str, frozenset[str]]
) -> bool | None:
    """Recursively evaluate one node of a parsed
    ``packaging.markers.Marker``'s tree (a leaf tuple, or a list of
    nodes interleaved with ``"and"``/``"or"`` operator strings) using
    3-valued group/extras-only logic -- see :func:`_group_marker_excludes`.

    PEP 508 gives ``and`` higher precedence than ``or``, but
    ``Marker()._markers`` doesn't nest same-precedence-level terms to
    reflect that -- an unparenthesised ``A or B and C`` is one flat list
    ``[A, "or", B, "and", C]``, not ``[A, "or", [B, "and", C]]``. A plain
    left-to-right fold over that list would compute ``(A or B) and C``
    instead of the correct ``A or (B and C)``. Grouping every term at
    each ``"or"`` boundary into its own list -- mirroring
    ``packaging.markers._evaluate_markers()``'s own ``groups``
    algorithm, just with 3-valued ``all``/``any`` instead of Python's
    real ones -- restores that precedence regardless of how flat or
    nested the parsed tree is.
    """
    if isinstance(node, tuple):
        return _evaluate_group_leaf(node, environment)
    groups: list[list[bool | None]] = [[]]
    for item in node:
        if item == "or":
            groups.append([])
        elif item != "and":
            groups[-1].append(_evaluate_group_node(item, environment))
    return _any3([_all3(group) for group in groups])


def _group_marker_excludes(
    marker_str: str, environment: dict[str, frozenset[str]], name: str
) -> bool:
    """Return whether a package's PEP 751 ``marker`` string proves it's
    *not* part of the active ``dependency_groups``/``extras`` scope in
    *environment* -- ``True`` only when that's certain from the group/
    extras clauses alone.

    Uses 3-valued logic over the marker's parsed tree: a clause testing
    ``extras``/``dependency_groups`` membership evaluates to a concrete
    ``True``/``False`` against *environment*; every other PEP 508 marker
    variable (``python_version``, ``sys_platform``, etc.) evaluates to
    ``None`` ("unknown") rather than a real environment reading --
    evaluating those against Pitloom's own running interpreter/platform
    would make the result depend on which machine ran Pitloom, which
    this repo's "no marker evaluation" policy (shared by every sibling
    lock format) and its determinism requirement both rule out. A
    package is only excluded when the tree provably evaluates to
    ``False`` from the known group/extras clauses regardless of any
    unknown clause's real value; ``True``/``None`` both mean "include",
    the same marker-blind default every other format already applies to
    non-group markers.
    """
    try:
        # pylint: disable-next=protected-access
        tree = parse_marker(marker_str)._markers  # noqa: SLF001
        return _evaluate_group_node(tree, environment) is False
    except (InvalidMarker, TypeError, ValueError) as exc:
        reraise_internal(exc)
        say_lock_entry(
            log,
            MARKER_LINE,
            file=_LOCK_NAME,
            package=name,
            lock_value=marker_str,
            failure=exc,
        )
        return False


def _is_marker_excluded(
    marker: Any, environment: dict[str, frozenset[str]], name: str
) -> bool:
    """Return True if marker is non-string (malformed) or excludes the entry."""
    if not isinstance(marker, str):
        say_lock_entry(
            log,
            KEY_TEXT_LINE,
            file=_LOCK_NAME,
            package=name,
            lock_key="marker",
            value_type=marker,
        )
        return True
    return _group_marker_excludes(marker, environment, name)


def _pinned_pair_for_package(
    pkg: object, environment: dict[str, frozenset[str]]
) -> tuple[str, str] | None:
    """Return ``(name, version)`` for one ``[[packages]]`` table entry, or
    ``None`` when it's malformed or sourced from a location that
    ``name==version`` can't represent.

    A package pinned via ``vcs``, ``directory``, or ``archive`` (PEP 751's
    non-registry source tables) has no meaningful PyPI version pin, so
    including it here would misrepresent it as an ordinary published
    release (wrong PURL, bogus PyPI enrichment lookup) -- mirrors
    ``poetry.lock``'s equivalent ``directory``/``file``/``git``/``url``
    skip in :func:`pitloom.extract.lock.poetry._main_group_package_or_none`.
    A registry-resolved package sourced via ``sdist``/``wheels`` (or with
    no source table at all) is always included when it has a version.

    Returning the raw pair (not the formatted ``name==version`` string)
    lets the caller group same-name entries via
    :func:`pitloom.extract.lock.common.resolve_pinned_dependencies`
    and skip a name that resolves to more than one distinct version --
    reachable here specifically because this extractor's marker handling
    only evaluates ``extras``/``dependency_groups`` clauses (see
    :func:`_group_marker_excludes`), so two entries for the same package
    gated on different, unevaluated ``python_version``/``sys_platform``
    markers can both survive to this point.

    A marker-excluded entry that's *also* non-registry-sourced is dropped
    silently, with no ``non-registry source`` warning: it's excluded
    either way, and warning about a source type that's about to be
    discarded regardless would be noise a maintainer can't act on --
    mirrors ``poetry.lock``'s/``pdm.lock``'s equivalents, which check
    group membership before the source type for the same reason. A
    malformed ``version`` is still reported even for a marker-excluded
    entry that has *no* non-registry source, though: unlike the
    source-type check, that's a data-quality problem in the lock file
    itself, not a consequence of exclusion. When a non-registry source
    *is* present, the version is never checked at all -- a non-registry
    pin has no meaningful version regardless, so there's nothing to
    validate.
    """
    if not isinstance(pkg, dict):
        warn_malformed_entry_not_table(_LOCK_NAME, "packages", pkg)
        return None
    name = pkg.get("name")
    if not is_usable_name(name):
        warn_missing_name(_LOCK_NAME, "packages", name)
        return None
    marker = pkg.get("marker")
    marker_excluded = marker is not None and _is_marker_excluded(
        marker, environment, name
    )
    non_registry_source = find_first_present_key(pkg, _NON_REGISTRY_SOURCE_KEYS)
    if non_registry_source is not None:
        if not marker_excluded:
            warn_non_registry_source(_LOCK_NAME, name, non_registry_source)
        return None
    version = pkg.get("version")
    if not is_usable_version(version):
        warn_missing_version(_LOCK_NAME, name)
        return None
    return None if marker_excluded else (name, version)
