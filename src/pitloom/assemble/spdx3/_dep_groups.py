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
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from functools import partial
from typing import NamedTuple, cast

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name

from pitloom.assemble.spdx3._dep_declared_pin import (
    _declared_pin,
    _extract_exact_pin,
)
from pitloom.assemble.spdx3._dep_locked_several import (
    NotLocked,
    by_name,
    without_other_installed,
)
from pitloom.assemble.spdx3._dep_misnamed import Fit, MisnamedFolders
from pitloom.assemble.spdx3._dep_name import dependency_name, named_dependencies
from pitloom.assemble.spdx3._dep_scope import DependencyScopes
from pitloom.assemble.spdx3._dep_version_conflict import (
    VersionConflict,
    resolve_dependency_with_conflict,
)
from pitloom.assemble.spdx3._deps_pin_checks import (
    is_placeholder_pin,
    satisfies_constraint,
)
from pitloom.assemble.spdx3.deps_installed import (
    VERSION_FROM_ENVIRONMENT,
    VERSION_FROM_LOCK,
    VERSION_FROM_PIN,
    VersionFrom,
    caller_list_entry,
)
from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.claim_entry import claims_entry
from pitloom.core.dependency_statements import claims_of_requirement
from pitloom.core.invalid_claim import given_claims
from pitloom.core.lock_origin import LOCKED_DEPENDENCIES, lock_conflicts
from pitloom.core.locked_conflict import SeveralVersions, several_versions_conflicts
from pitloom.core.marker_here import is_true_here
from pitloom.core.pep508 import is_direct_reference
from pitloom.core.project import ProjectMetadata
from pitloom.extract.lock.common import is_same_version
from pitloom.id_registry import package_key
from pitloom.messages import emit
from pitloom.messages.dependencies import (
    DEPENDENCY_PIN_CONFLICT,
    INSTALLED_KEPT_LINE,
    say_declared_placeholder,
    say_pin_not_here,
)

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
    where the version came from and its conflict with the lock's or the
    installed version (``resolve_dependency_with_conflict``,
    :mod:`pitloom.assemble.spdx3._dep_version_conflict`)."""

    dep: str
    name: str
    version: str
    version_from: VersionFrom | None
    conflict: VersionConflict | None
    #: Its own claims, when its list is read from two files
    #: (:mod:`pitloom.core.dependency_statements`).
    claims: tuple[cm.Claim, ...] = ()
    #: The installed folders of two names it could be in
    #: (:mod:`~pitloom.assemble.spdx3._dep_misnamed`).
    folders: tuple[Fit, ...] = ()
    #: What it had, where its lock holds other versions
    #: (:mod:`~pitloom.assemble.spdx3._dep_locked_several`).
    not_locked: NotLocked | None = None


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

    @property
    def not_locked(self) -> NotLocked | None:
        """The installed version the package has not, as its lock holds others;
        ``None`` where it has a version, or none is installed."""
        if self.standing is not None:
            return None
        return next((d.not_locked for d in self.declared if d.not_locked), None)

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


def _applies_here(declared: Declared) -> bool:
    """Whether *declared*'s environment marker is certainly true here."""
    requirement, _ = _extract_exact_pin(declared.dep)
    return requirement is not None and is_true_here(requirement.marker)


def _pins_here(resolved: Sequence[Declared]) -> dict[str, Declared]:
    """:func:`_real_pins` of the strings that apply here."""
    return _real_pins([d for d in resolved if _applies_here(d)])


def _against_installed(resolved: Sequence[Declared]) -> tuple[Declared, ...]:
    """*resolved*, the ``WARNING:`` said of each range the installed version
    stands over: once per package, version and range. A range that a sibling
    exact pin that applies here meets takes the pin's version instead, so it
    joins the pin's package, with no line and no conflict: the pin is what the
    project asks for, whatever is installed."""
    pins = [
        (canonicalize_name(one.name), one.version)
        for one in resolved
        if one.version_from == VERSION_FROM_PIN and _applies_here(one)
    ]
    said: set[tuple[str, SpecifierSet]] = set()
    settled = []
    for one in resolved:
        conflict, name = one.conflict, canonicalize_name(one.name)
        if conflict is None or not conflict.is_installed or not conflict.constraint:
            settled.append(one)
            continue
        wanted = _declared_pin(one.dep, None)
        met = next(
            (
                version
                for pinned, version in pins
                if name == pinned and satisfies_constraint(wanted.req, version)
            ),
            None,
        )
        if met is not None:
            settled.append(replace(one, version=met, version_from=None, conflict=None))
            continue
        settled.append(one)
        # A conflict was found, so the string parses.
        ranged = (name, cast(Requirement, wanted.req).specifier)
        if ranged not in said:
            said.add(ranged)
            emit(
                log,
                DEPENDENCY_PIN_CONFLICT,
                logging.WARNING,
                line=INSTALLED_KEPT_LINE,
                package=one.name,
                kept=conflict.other,
                dropped=wanted.compared(one.dep),
            )
    return tuple(settled)


def _version_in_group(
    declared: Declared,
    real_pins: dict[str, Declared],
    pins_here: dict[str, Declared],
    said: set[str],
) -> str:
    """The version of the package *declared* joins: its own, but

    * a held placeholder pin's is that of the sibling that pins a real one
      (*real_pins*), said once;
    * the lock's version, taken as the string's own pin is for another
      environment, is that of the sibling pin that applies here
      (*pins_here*) and stands over the lock, whose own ``WARNING:`` says
      so; with no such sibling the pin that left is said once
      (``dependency-pin-conflict/marker``)."""
    name, version = canonicalize_name(declared.name), declared.version
    if _held_placeholder(declared):
        real = real_pins.get(name)
        if real is None:
            return version
        say_declared_placeholder(
            log,
            declared.name,
            f"==={version}",
            said=said,
            kept=real.version,
            kept_from="declared",
        )
        return real.version
    if declared.version_from != VERSION_FROM_LOCK:
        return version
    pin = _declared_pin(declared.dep, version)
    if pin.excluded is None:
        return version
    here = pins_here.get(name)
    if here is not None and not is_same_version(here.version, version):
        return here.version
    if pin.left_for(version):
        say_pin_not_here(log, declared.name, pin.excluded, kept=version, said=said)
    return version


def group_dependencies(
    dependencies: Sequence[str],
    project_name: str,
    *,
    locked_versions: dict[str, str] | None = None,
    claims_of: Callable[[str], tuple[cm.Claim, ...]] = lambda _: (),
    misnamed: MisnamedFolders | None = None,
    several: Sequence[SeveralVersions] = (),
) -> DependencyGroups:
    """Resolve *dependencies* once (``resolve_dependency_with_conflict``,
    :mod:`pitloom.assemble.spdx3._dep_version_conflict`, which logs its
    ``WARNING:`` lines) and group them by PEP 503 name and
    PEP 440 version; text that names no package is left out, with a
    ``WARNING:`` (:func:`~pitloom.assemble.spdx3._dep_name.named_dependencies`);
    a string naming *project_name* itself adds no package
    (:class:`~pitloom.assemble.spdx3._dep_scope.DependencyScopes`). A
    string whose only version is a held placeholder pin (``===UNKNOWN``,
    no lock) joins the package of the first sibling string that pins a
    real version, said once (``dependency-pin-conflict/placeholder``). One
    whose exact pin is for another environment joins the package of the pin
    that applies here, when that pin stands over the lock
    (:func:`_version_in_group`). An installed folder that is named for another
    package than its metadata states has one ``WARNING:``, and may give a
    version (*misnamed*, the folders of the document, its own when ``None``).
    An installed version that is none of those the lock holds of a package of
    *several* is not taken
    (:func:`~pitloom.assemble.spdx3._dep_locked_several.without_other_installed`).
    *claims_of*: the claims of a string, none when its list's entry has them."""
    dependencies = named_dependencies(dependencies)
    scopes = DependencyScopes(dependencies, project_name)
    said: set[str] = set()  # a pin that gives way is said once per package
    resolved = tuple(
        Declared(
            *resolve_dependency_with_conflict(dep, locked_versions, said=said),
            claims_of(dep),
        )
        for dep in dependencies
        if not scopes.is_self_reference(dep)
    )
    misnamed = MisnamedFolders([project_name]) if misnamed is None else misnamed
    resolved = without_other_installed(misnamed.settle(resolved), by_name(several))
    resolved = _against_installed(resolved)
    misnamed.say(resolved)
    grouped: dict[tuple[str, str], list[Declared]] = {}
    real_pins, pins_here = _real_pins(resolved), _pins_here(resolved)
    for declared in resolved:
        canonical = canonicalize_name(declared.name)
        version = _version_in_group(declared, real_pins, pins_here, said)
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
    at several versions (field ``locked_dependency``)."""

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
    of its ``locked_dependencies`` entry (none for one of several
    claims)."""
    origin = metadata.stated_lock_origin()
    held = () if origin is None else lock_conflicts(origin)
    entry = metadata.provenance.get(LOCKED_DEPENDENCIES)
    claims = given_claims(entry, LOCKED_DEPENDENCIES) if several else ()
    if len(claims) == 1:
        held += several_versions_conflicts(claims[0], several)
    return held


def _names_given(
    metadata: ProjectMetadata,
    transitive_only: Sequence[str],
    several: Sequence[SeveralVersions],
) -> Iterator[str]:
    """Each name *metadata* gives a package: the project's own, those it declares
    and those of its lock, one pinned at several versions (*several*) among them."""
    yield metadata.name
    for dep in (*metadata.dependencies, *transitive_only):
        yield dependency_name(dep) or ""
    yield from (one.package for one in several)


def _locked_entry(metadata: ProjectMetadata) -> str:
    """The entry of *metadata*'s locked list, ``""`` for none. A claim given as
    its string is made one that names its field: a lock's list is told from a
    declared one by it, once the entry is that of the list the packages are
    from."""
    entry = metadata.provenance.get(LOCKED_DEPENDENCIES, "")
    if not isinstance(entry, cm.ClaimText) or isinstance(entry, ClaimEntry):
        return entry
    return claims_entry(held=given_claims(entry, LOCKED_DEPENDENCIES))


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
    locked_provenance = _locked_entry(metadata)
    if not locked_provenance and (locked_versions or transitive_only):
        locked_provenance = caller_list_entry(LOCKED_DEPENDENCIES)
    origin = metadata.stated_lock_origin()
    held = () if origin is None else origin.several_versions
    several = (*held, *several_versions)
    misnamed = MisnamedFolders(_names_given(metadata, transitive_only, several))
    direct = group_dependencies(
        metadata.dependencies,
        metadata.name,
        locked_versions=locked_versions,
        claims_of=partial(
            claims_of_requirement,
            metadata.dependency_claims,
            listing=metadata.provenance.get("dependencies", ""),
        ),
        misnamed=misnamed,
        several=several,
    )
    transitive = group_dependencies(transitive_only, metadata.name, misnamed=misnamed)
    return ProjectDependencies(
        direct,
        transitive,
        locked_provenance,
        _locked_conflicts(metadata, several_versions),
    )
