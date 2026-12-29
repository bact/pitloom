# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a locked or installed version agrees with a dependency's declared
constraint.

See also: :mod:`pitloom.assemble.spdx3.deps_installed` (``_resolve_version``)
and :mod:`pitloom.assemble.spdx3._dep_version_conflict`
(``build_dependency_version_conflict``), the callers.
"""

from __future__ import annotations

from packaging.requirements import Requirement

from pitloom.core.marker_here import is_false_here
from pitloom.core.pep440 import parse_version, specifier_contains
from pitloom.core.value_strength import Strength, is_placeholder, strength_of
from pitloom.extract.lock.common import is_same_version


def is_placeholder_pin(version: str | None) -> bool:
    """Whether *version*, an exact pin's version, is the placeholder of a
    version (the ``pin`` row of :mod:`pitloom.core.value_strength`). Only
    ``===`` takes the word (``==`` needs a PEP 440 version), compared as
    its arbitrary equality compares, without letter case."""
    return is_placeholder("pin", version)


def is_real_version(version: str | None) -> bool:
    """Whether *version* (a lock's) states a version: neither absent,
    blank nor a placeholder (the ``version`` row, or the ``pin`` row: a
    lock's ``===unknown`` is one too), so a declared placeholder pin gives way to it
    (value-strength.md, rule 2; ruled 2026-12-22, "UNKNOWN never
    conflicts")."""
    return strength_of("version", version) not in (
        None,
        Strength.PLACEHOLDER,
    ) and not is_placeholder_pin(version)


def is_exact_pin_conflict(
    req: Requirement | None, pinned: str, locked_version: str
) -> bool:
    """Return True if locked_version conflicts with declared exact pin; a
    placeholder *locked_version* (:func:`is_real_version`) never does."""
    if not is_real_version(locked_version):
        return False
    if req is not None and req.specifier:
        contained = specifier_contains(req.specifier, locked_version)
        if contained is not None:
            return not contained
    return not is_same_version(locked_version, pinned)


def satisfies_constraint(req: Requirement | None, locked_version: str) -> bool | None:
    """Return whether locked_version satisfies req.specifier, or ``None``
    when that can't be determined at all (dep was unparseable, so its
    declared constraint -- if any -- is unknown, not merely absent)."""
    if req is None:
        return None
    if not req.specifier:
        return True
    return specifier_contains(req.specifier, locked_version) is True


def is_outside_range(req: Requirement | None, installed_version: str) -> bool:
    """Whether *installed_version* certainly does not meet the constraint of
    *req*: ``False`` for a requirement that does not parse, one whose
    environment marker is false here
    (:func:`~pitloom.core.marker_here.is_false_here`), and an installed
    version that is not a PEP 440 one."""
    return (
        req is not None
        and parse_version(installed_version) is not None
        and specifier_contains(req.specifier, installed_version) is False
        and not is_false_here(req.marker)
    )
