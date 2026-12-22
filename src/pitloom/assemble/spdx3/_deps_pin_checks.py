# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a locked version agrees with a dependency's declared constraint.

See also: :mod:`pitloom.assemble.spdx3.deps_installed` (``_resolve_version``)
and :mod:`pitloom.assemble.spdx3._dep_version_conflict`
(``build_dependency_version_conflict``), the callers.
"""

from __future__ import annotations

from packaging.requirements import Requirement

from pitloom.core.pep440 import specifier_contains
from pitloom.core.value_strength import Strength, is_placeholder, strength_of
from pitloom.extract.lock.common import is_same_version


def is_placeholder_pin(version: str | None) -> bool:
    """Whether *version*, an exact pin's version, is the placeholder of a
    version (value-strength.md: ``UNKNOWN``). Only ``===`` takes the word
    (``==`` needs a PEP 440 version), and its arbitrary equality ignores
    letter case (``packaging``), so ``===unknown``, as Hatchling's
    normalisation spells ``===UNKNOWN``, is the same pin."""
    return version is not None and is_placeholder("version", version.upper())


def pin_gives_way(pinned: str | None, locked_version: str | None) -> bool:
    """Whether *pinned*, a dependency's exact pin, is a placeholder
    (:func:`is_placeholder_pin`) that gives way to *locked_version*, the
    lock's version, which is no placeholder: a placeholder is not a claim,
    so it never stands over a real value and never conflicts with one
    (value-strength.md, rule 2; ruled 2026-12-22, "UNKNOWN never
    conflicts")."""
    return is_placeholder_pin(pinned) and strength_of(
        "version", locked_version
    ) not in (None, Strength.PLACEHOLDER)


def is_exact_pin_conflict(
    req: Requirement | None, pinned: str, locked_version: str
) -> bool:
    """Return True if locked_version conflicts with declared exact pin."""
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
