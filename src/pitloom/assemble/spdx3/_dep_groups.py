# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A document's declared dependency strings, resolved and grouped into the
packages they become, once per list: what the registry pre-resolution looks
up and what :func:`~pitloom.assemble.spdx3.deps.add_dependencies` builds.

Resolved once, so a version conflict or a marker that cannot be read warns
once, and the lookup and the package share one identity rule: the PEP 503
name and the PEP 440 version
(:func:`~pitloom.extract.lock.common.is_same_version`), the
:func:`~pitloom.id_registry.package_key` of each group.

See also: :mod:`pitloom.assemble.spdx3._package_ids` (the lookups),
:class:`~pitloom.assemble.spdx3._dep_scope.DependencyScopes` (edge kinds).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple

from packaging.utils import canonicalize_name

from pitloom.assemble.spdx3._dep_scope import DependencyScopes
from pitloom.assemble.spdx3._dep_version_conflict import (
    resolve_dependency_with_conflict,
)
from pitloom.assemble.spdx3._deps_pin_checks import is_placeholder_pin
from pitloom.assemble.spdx3.deps_installed import (
    _DEFAULT_LOCKED_PROVENANCE,
    VERSION_FROM_ENVIRONMENT,
    VERSION_FROM_LOCK,
    VERSION_FROM_PIN,
    VersionFrom,
)
from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.field_conflict import ConflictSide, FieldConflict
from pitloom.core.lock_origin import lock_conflicts
from pitloom.core.locked_conflict import SeveralVersions, several_versions_conflicts
from pitloom.core.pep508 import is_direct_reference
from pitloom.core.project import ProjectMetadata
from pitloom.extract.lock.common import is_same_version
from pitloom.id_registry import package_key
from pitloom.messages.dependencies import say_declared_placeholder

log = logging.getLogger(__name__)

__all__ = [
    "Declared",
    "DependencyGroup",
    "DependencyGroups",
    "ProjectDependencies",
    "group_dependencies",
    "project_dependencies",
]


#: The ways a version comes from, the first standing over the others.
_VERSION_FROM_ORDER: tuple[VersionFrom, ...] = (
    VERSION_FROM_PIN,
    VERSION_FROM_LOCK,
    VERSION_FROM_ENVIRONMENT,
)


@dataclass(frozen=True)
class Declared:
    """One declared dependency string, resolved: its name, its version,
    where the version came from and its conflict with the lock's version
    (``build_dependency_version_conflict``,
    :mod:`pitloom.assemble.spdx3._dep_version_conflict`)."""

    dep: str
    name: str
    version: str
    version_from: VersionFrom | None
    conflict: FieldConflict | None


@dataclass(frozen=True)
class DependencyGroup:
    """One package: the strings of one PEP 503 name whose versions are one
    PEP 440 release, in declared order; its version is the first's."""

    canonical_name: str
    version: str
    declared: tuple[Declared, ...]

    @property
    def name(self) -> str:
        """The name the package shows: its first string's."""
        return self.declared[0].name

    @property
    def standing(self) -> Declared | None:
        """The string whose version the package takes: the first with a
        pin (a placeholder pin only in a package of its own), else the
        first resolved by the lock, else by the environment; ``None`` when
        none gives a version."""
        for way in _VERSION_FROM_ORDER:
            for declared in self.declared:
                if declared.version_from == way and not (
                    _held_placeholder(declared) and not is_placeholder_pin(self.version)
                ):
                    return declared
        return None

    def pin_side(self, listing: str) -> ConflictSide | None:
        """The version the package shows, as the exact pin that stands for
        it (:attr:`standing`) states it in the declared list whose entry is
        *listing*; ``None`` when no pin stands."""
        standing = self.standing
        if standing is None or standing.version_from != VERSION_FROM_PIN:
            return None
        return ConflictSide(self.version, listing)

    @property
    def on_pypi(self) -> bool:
        """Whether PyPI may describe the package: no string of it is a direct
        reference (``name @ URL``), whose name PyPI may give another project.
        The one rule for the prefetch and the lookup."""
        return not any(is_direct_reference(d.dep) for d in self.declared)

    @property
    def key(self) -> str:
        """The package's registry key (:func:`~pitloom.id_registry.package_key`)."""
        return package_key(self.canonical_name, self.version)


@dataclass(frozen=True)
class DependencyGroups:
    """One dependency list, resolved: its edge kinds (*scopes*), every
    string that is not a self-reference (*resolved*, in order) and the
    packages they make (*groups*, by first appearance)."""

    scopes: DependencyScopes
    resolved: tuple[Declared, ...]
    groups: tuple[DependencyGroup, ...]

    def release_pairs(self) -> list[tuple[str, str]]:
        """The ``(name, version)`` of each package PyPI may describe
        (:attr:`DependencyGroup.on_pypi`), once per package: what to prefetch
        release info for, the key its lookup reads."""
        return [(group.name, group.version) for group in self.groups if group.on_pypi]


def _held_placeholder(declared: Declared) -> bool:
    """Whether *declared*'s version is a placeholder pin it held (no lock
    to give way to)."""
    return declared.version_from == VERSION_FROM_PIN and is_placeholder_pin(
        declared.version
    )


def _real_pins(resolved: Sequence[Declared]) -> dict[str, Declared]:
    """The first string of each PEP 503 name in *resolved* that pins a real
    version, by that name."""
    found: dict[str, Declared] = {}
    for declared in resolved:
        if declared.version_from == VERSION_FROM_PIN and not _held_placeholder(
            declared
        ):
            found.setdefault(canonicalize_name(declared.name), declared)
    return found


def group_dependencies(
    dependencies: Sequence[str],
    project_name: str,
    *,
    locked_versions: dict[str, str] | None = None,
    dep_provenance: str = "Unknown source",
    locked_provenance: str | None = None,
) -> DependencyGroups:
    """Resolve *dependencies* once (``resolve_dependency_with_conflict``,
    :mod:`pitloom.assemble.spdx3._dep_version_conflict`, which logs its
    ``WARNING:`` lines) and group them by PEP 503 name and
    PEP 440 version; a string naming *project_name* itself adds no package
    (:class:`~pitloom.assemble.spdx3._dep_scope.DependencyScopes`). A
    string whose only version is a held placeholder pin (``===UNKNOWN``,
    no lock) joins the package of the first sibling string that pins a
    real version, said once (``dependency-pin-conflict/placeholder``)."""
    scopes = DependencyScopes(dependencies, project_name)
    said: set[str] = set()  # a placeholder pin is said once per package
    resolved = tuple(
        Declared(
            *resolve_dependency_with_conflict(
                dep, locked_versions, dep_provenance, locked_provenance, said=said
            )
        )
        for dep in dependencies
        if not scopes.is_self_reference(dep)
    )
    grouped: dict[tuple[str, str], list[Declared]] = {}
    real_pins = _real_pins(resolved)
    for declared in resolved:
        canonical = canonicalize_name(declared.name)
        version = declared.version
        real = real_pins.get(canonical) if _held_placeholder(declared) else None
        if real is not None:
            # A held placeholder pin gives way to a sibling's real pin.
            version = real.version
            say_declared_placeholder(
                log,
                declared.name,
                f"==={declared.version}",
                said=said,
                kept=version,
                kept_from="declared",
            )
        found = next(
            (
                (name, held)
                for name, held in grouped
                if name == canonical and is_same_version(held, version)
            ),
            (canonical, version),
        )
        grouped.setdefault(found, []).append(declared)
    groups = tuple(
        DependencyGroup(name, version, tuple(members))
        for (name, version), members in grouped.items()
    )
    return DependencyGroups(scopes, resolved, groups)


class ProjectDependencies(NamedTuple):
    """A project's dependency lists, resolved once: the declared ones
    (*direct*), the lock-resolved ones no declared string names
    (*transitive*), the provenance of the lock file's versions, and
    *locked_conflicts*, the conflict record of each package its lock pins
    at several versions (field ``locked_dependency``; held, not written)."""

    direct: DependencyGroups
    transitive: DependencyGroups
    locked_provenance: str
    locked_conflicts: tuple[cm.ConflictRecord, ...] = ()

    def release_pairs(self) -> list[tuple[str, str]]:
        """:meth:`DependencyGroups.release_pairs` of both lists."""
        return [*self.direct.release_pairs(), *self.transitive.release_pairs()]


def _locked_conflicts(
    metadata: ProjectMetadata, several: Sequence[SeveralVersions]
) -> tuple[cm.ConflictRecord, ...]:
    """The held records of the packages pinned at several versions: those
    its lock reader met (:func:`~pitloom.core.lock_origin.lock_conflicts`),
    then those of *several*, met in *metadata*'s list, from the one claim
    of its ``locked_dependencies`` entry (none for an entry of today's
    form, or of several claims)."""
    origin = metadata.stated_lock_origin()
    held = () if origin is None else lock_conflicts(origin)
    entry = metadata.provenance.get("locked_dependencies")
    if several and isinstance(entry, ClaimEntry) and len(entry.claims) == 1:
        held += several_versions_conflicts(entry.claims[0], several)
    return held


def project_dependencies(
    metadata: ProjectMetadata,
    transitive_only: Sequence[str],
    locked_versions: dict[str, str],
    several_versions: Sequence[SeveralVersions] = (),
) -> ProjectDependencies:
    """*metadata*'s declared dependencies, a range pinned by
    *locked_versions*, and its lock-resolved *transitive_only* ones, each
    list :func:`group_dependencies`'d once; the records of its packages
    pinned at several versions (:func:`_locked_conflicts`), of which
    *several_versions* are those left out of its list."""
    locked_provenance = metadata.provenance.get(
        "locked_dependencies", _DEFAULT_LOCKED_PROVENANCE
    )
    direct = group_dependencies(
        metadata.dependencies,
        metadata.name,
        locked_versions=locked_versions,
        dep_provenance=metadata.provenance.get("dependencies", "Unknown source"),
        locked_provenance=locked_provenance,
    )
    transitive = group_dependencies(
        transitive_only, metadata.name, dep_provenance=locked_provenance
    )
    return ProjectDependencies(
        direct,
        transitive,
        locked_provenance,
        _locked_conflicts(metadata, several_versions),
    )
