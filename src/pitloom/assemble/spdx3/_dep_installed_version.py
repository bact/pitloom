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
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple, cast

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name

from pitloom.assemble.spdx3._dep_declared_pin import (
    _declared_pin,
    _extract_exact_pin,
)
from pitloom.assemble.spdx3._deps_pin_checks import satisfies_constraint
from pitloom.assemble.spdx3.deps_installed import (
    VERSION_FROM_ENVIRONMENT,
    VERSION_FROM_PIN,
)
from pitloom.core.locked_conflict import SeveralVersions
from pitloom.core.marker_here import is_true_here
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.extract.lock.common import is_same_version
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
    """The versions of each package of *several*, by its PEP 503 name; of two
    entries of one name, the first's."""
    found: dict[str, tuple[str, ...]] = {}
    for one in several:
        found.setdefault(canonicalize_name(one.package), one.versions)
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
    pin, one that is not locked is not taken (:class:`NotLocked`), and one outside
    the range stands, each with a ``WARNING:`` (:func:`_say`)."""
    pins = [
        (canonicalize_name(one.name), one.version)
        for one in resolved
        if one.version_from == VERSION_FROM_PIN and applies_here(one)
    ]
    held = []
    for one in resolved:
        others = _not_locked(one, locked)
        if others or _is_out_of_range(one):
            met = _pin_met(one, pins)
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
    return (
        conflict is not None
        and conflict.is_installed
        and conflict.constraint is not None
    )


def _pin_met(declared: Declared, pins: Sequence[tuple[str, str]]) -> str | None:
    """The version of the first of *pins*, by PEP 503 name, that is of
    *declared*'s package and that it allows."""
    name, wanted = canonicalize_name(declared.name), _declared_pin(declared.dep, None)
    for pinned, version in pins:
        if name == pinned and satisfies_constraint(wanted.req, version):
            return version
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
