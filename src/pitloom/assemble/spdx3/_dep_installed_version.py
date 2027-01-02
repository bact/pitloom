# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The installed version of a dependency against what its project asks for: a pin
of another string of it, the several versions its lock holds (one per marker, or
per extra: the lock gives no one version, and the installed one stands only when
it is one of them; ruled 2026-12-30) and its own range.

See also: :mod:`pitloom.core.locked_conflict` (the lock's own record, of the
main package), :mod:`pitloom.assemble.spdx3._dep_version_record` (the record of
the dependency).
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple, cast

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name
from packaging.version import Version

from pitloom.assemble.spdx3._dep_declared_pin import (
    _declared_pin,
    _extract_exact_pin,
)
from pitloom.assemble.spdx3._deps_pin_checks import (
    is_placeholder_pin,
    satisfies_constraint,
)
from pitloom.assemble.spdx3.deps_installed import (
    VERSION_FROM_ENVIRONMENT,
    VERSION_FROM_PIN,
    environment_version,
)
from pitloom.core.locked_conflict import SeveralVersions, told_apart
from pitloom.core.marker_here import is_true_here
from pitloom.core.pep508 import is_direct_reference
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.extract.lock.common import is_same_version, version_key
from pitloom.messages import emit
from pitloom.messages.dependencies import (
    DEPENDENCY_PIN_CONFLICT,
    DEPENDENCY_PIN_NOT_LOCKED,
    INSTALLED_KEPT_LINE,
    INSTALLED_NOT_LOCKED_LINE,
)

if TYPE_CHECKING:
    from pitloom.assemble.spdx3._dep_groups import Declared

__all__ = ["NotLocked", "applies_here", "by_name", "held_to_the_project"]

log = logging.getLogger(__name__)


class NotLocked(NamedTuple):
    """A string with its *installed* version, and the *locked* ones it is none
    of."""

    installed: Declared
    locked: tuple[str, ...]


def by_name(several: Iterable[SeveralVersions]) -> dict[str, tuple[str, ...]]:
    """The versions of each package of *several*, by its PEP 503 name, those
    it holds for something else included, one of two that print alike; of two
    entries of one name, the first's."""
    found: dict[str, tuple[str, ...]] = {}
    for one in several:
        versions = told_apart((*one.versions, *one.others))
        found.setdefault(canonicalize_name(one.package), versions)
    return found


def applies_here(declared: Declared) -> bool:
    """Whether *declared*'s environment marker is certainly true here."""
    requirement, _ = _extract_exact_pin(declared.dep)
    return requirement is not None and is_true_here(requirement.marker)


def held_to_the_project(
    resolved: Sequence[Declared], locked: Mapping[str, tuple[str, ...]]
) -> tuple[Declared, ...]:
    """*resolved*, each installed version held to what the project asks for.

    One outside its string's range, or none of the several its package has in
    *locked* (PEP 440), gives way to a sibling exact pin that applies here and
    meets the string: that joins the pin's package, with no line and no conflict,
    as the pin is what the project asks for, whatever is installed. With no such
    pin, one that is not locked is not taken (:class:`NotLocked`), unless a string
    of the package pins that release for any environment, and one outside the range
    stands, each with a ``WARNING:`` (:func:`_say`). A placeholder pin keeps its own
    version (:func:`_beside_a_placeholder`)."""
    pins = [
        one
        for one in resolved
        if one.version_from == VERSION_FROM_PIN and not is_placeholder_pin(one.version)
    ]
    pinned = {canonicalize_name(one.name) for one in pins}
    releases = {_release(one) for one in pins}
    here: defaultdict[str, list[Declared]] = defaultdict(list)
    for one in pins:
        if applies_here(one):
            here[canonicalize_name(one.name)].append(one)
    held = []
    for one in resolved:
        one = _beside_a_placeholder(one, pinned, locked)
        others = _not_locked(one, locked)
        if others and _release(one) in releases:
            others = ()
        if others or _is_out_of_range(one):
            met = _pin_met(one, here.get(canonicalize_name(one.name), ()))
            if met is not None:
                one = replace(one, version=met, version_from=None, conflict=None)
            elif others:
                one = replace(
                    one,
                    version=UNKNOWN_VERSION,
                    version_from=None,
                    conflict=None,
                    not_locked=NotLocked(one, others),
                )
        held.append(one)
    _say(held)
    return tuple(held)


def _beside_a_placeholder(
    declared: Declared,
    pinned: Collection[str],
    locked: Mapping[str, tuple[str, ...]],
) -> Declared:
    """*declared*, with the installed version that is not locked where it pins a
    placeholder (``===UNKNOWN``) and its package is none of *pinned*, the names with
    a real pin: it has no version of its own, and nothing else of that copy is taken
    either."""
    if (
        declared.version_from != VERSION_FROM_PIN
        or not is_placeholder_pin(declared.version)
        or canonicalize_name(declared.name) not in locked
        or canonicalize_name(declared.name) in pinned
    ):
        return declared
    version = environment_version(declared.name)
    if version is None:
        return declared
    installed = replace(
        declared, version=version, version_from=VERSION_FROM_ENVIRONMENT
    )
    others = _not_locked(installed, locked)
    if not others:
        return declared
    return replace(declared, not_locked=NotLocked(installed, others))


def _not_locked(
    declared: Declared, locked: Mapping[str, tuple[str, ...]]
) -> tuple[str, ...]:
    """The several versions the lock holds of *declared*'s package, when its
    version is an installed one that is none of them; else none."""
    versions = locked.get(canonicalize_name(declared.name), ())
    if declared.version_from != VERSION_FROM_ENVIRONMENT or any(
        is_same_version(declared.version, version) for version in versions
    ):
        return ()
    return versions


def _is_out_of_range(declared: Declared) -> bool:
    """Whether the version of *declared* is an installed one its own range does
    not allow."""
    conflict = declared.conflict
    return conflict is not None and conflict.is_installed


def _release(declared: Declared) -> tuple[str, Version | str]:
    """The package and the release of *declared*, as a key: equal for two that
    :func:`~pitloom.extract.lock.common.is_same_version` says are one."""
    return canonicalize_name(declared.name), version_key(declared.version)


def _pin_met(declared: Declared, pins: Iterable[Declared]) -> str | None:
    """The version of the first of *pins*, those of *declared*'s package, that it
    allows; a direct reference allows none, as its URL says what it is of."""
    if is_direct_reference(declared.dep):
        return None
    wanted = _declared_pin(declared.dep, None).req
    for pin in pins:
        if satisfies_constraint(wanted, pin.version):
            return pin.version
    return None


def _say(held: Iterable[Declared]) -> None:
    """The ``WARNING:`` of each installed version that is not locked, once per
    package, and of each range one stands over, once per package, version and
    range."""
    said: set[tuple[str, SpecifierSet | None]] = set()
    for one in held:
        name = canonicalize_name(one.name)
        if one.not_locked is not None and (name, None) not in said:
            said.add((name, None))
            emit(
                log,
                DEPENDENCY_PIN_NOT_LOCKED,
                logging.WARNING,
                line=INSTALLED_NOT_LOCKED_LINE,
                package=one.name,
                locked_versions=frozenset(one.not_locked.locked),
                dropped=one.not_locked.installed.version,
            )
        if one.conflict is None or not _is_out_of_range(one):
            continue
        wanted = _declared_pin(one.dep, None)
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
                kept=one.conflict.other,
                dropped=wanted.compared(one.dep),
            )
