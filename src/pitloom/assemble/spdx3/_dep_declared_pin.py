# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The exact pin a dependency string declares, as it stands beside a
lock's version: a placeholder pin and one whose marker is false here give
way.

See also: :mod:`pitloom.assemble.spdx3.deps_installed`
(``_resolve_version``, the version that stands),
:mod:`pitloom.assemble.spdx3._deps_pin_checks` (the comparisons).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import InvalidSpecifier

from pitloom.assemble.spdx3._deps_pin_checks import (
    is_placeholder_pin,
    is_real_version,
)
from pitloom.core.marker_here import is_false_here
from pitloom.core.pep440 import parse_specifier_set
from pitloom.core.pep508 import parse_requirement
from pitloom.extract.lock.common import is_same_version, single_exact_pin

if TYPE_CHECKING:
    from packaging.specifiers import Specifier, SpecifierSet

_VERSION_OPERATORS = ("===", "~=", "!=", "==", ">=", "<=", ">", "<")


def _extract_pin_from_unparseable(dep: str) -> str | None:
    """Extract an exact pin (== or ===) from an unparseable requirement string."""
    dep_spec = dep.split(";", 1)[0] if ";" in dep else dep
    if not dep_spec or "," in dep_spec:
        return None
    for op in ("===", "=="):
        if op not in dep_spec:
            continue
        prefix, pin_part = dep_spec.split(op, 1)
        if any(other in prefix for other in _VERSION_OPERATORS):
            return None
        pin_part = pin_part.strip()
        if not pin_part or "*" in pin_part:
            return None
        try:
            exact = single_exact_pin(parse_specifier_set(f"{op}{pin_part}"))
            return exact[1] if exact is not None else None
        except InvalidSpecifier:
            return None
    return None


def _extract_exact_pin(dep: str) -> tuple[Requirement | None, str | None]:
    """Parse *dep* into a Requirement and extract an exact pin (== or ===),
    if any of its (possibly several) specifier clauses is one.

    Unlike :func:`pitloom.extract.lock.common.single_exact_pin` (which
    requires the *entire* specifier set to be one exact pin -- correct for
    a lock file's own ``version`` field, always a single specifier), a
    general PEP 508 dependency string can legitimately combine an exact
    pin with another clause (e.g. ``foo==1.2.3,!=1.2.3.dev0``) and still be
    fully determined by that pin. Requiring the specifier set to contain
    *only* the pin would wrongly treat such a dependency as unpinned,
    letting a conflicting *locked_version* override a declared exact
    version -- the opposite of "explicit pin beats local environment".
    """
    try:
        req = parse_requirement(dep)
    except InvalidRequirement:
        return None, _extract_pin_from_unparseable(dep)
    return req, _exact_pin_of(req.specifier)


def _is_exact(spec: Specifier) -> bool:
    """Whether *spec* is an exact pin: ``==`` or ``===``, no wildcard."""
    return spec.operator in ("==", "===") and "*" not in spec.version


def _exact_pin_of(specifier: SpecifierSet) -> str | None:
    """The version of the first exact pin (``==`` or ``===``, no
    wildcard) among *specifier*'s clauses in text order, else ``None``:
    sorted, as an older ``packaging`` iterates them in hash order."""
    for spec in sorted(specifier, key=str):
        if _is_exact(spec):
            return spec.version
    return None


class DeclaredPin(NamedTuple):
    """A dependency string's requirement and exact pin as compared with the
    lock (:func:`_declared_pin`); *dropped*: the placeholder pin's clause
    dropped from *req*, as written (``===unknown``), else ``None``;
    *excluded*: the version of the exact pin that left with every clause of
    *req*, as its marker is false here, else ``None``."""

    req: Requirement | None
    pinned: str | None
    dropped: str | None = None
    excluded: str | None = None

    @property
    def gave_way(self) -> bool:
        """Whether a placeholder pin's clause was dropped."""
        return self.dropped is not None

    def left_for(self, locked_version: str) -> bool:
        """Whether a pin of another version than *locked_version* left for
        it, as its marker is false here."""
        return self.excluded is not None and not is_same_version(
            self.excluded, locked_version
        )

    def compared(self, dep: str) -> str:
        """What a line names as compared with the lock: *dep*, or the
        clauses left of it once a placeholder's was dropped (``>=2``)."""
        if self.req is None or self.dropped is None:
            return dep
        return str(self.req.specifier)


def _declared_pin(dep: str, locked_version: str | None) -> DeclaredPin:
    """The requirement and exact pin of *dep* that stand beside the lock's
    *locked_version*: a placeholder pin is no claim
    (:func:`_without_placeholder`), and an exact pin whose environment
    marker is false here (:func:`~pitloom.core.marker_here.is_false_here`)
    is not the version this environment takes, so its requirement states no
    constraint here when the lock states a real version. With none it is
    held as declared: the environment Pitloom runs in does not stand over it."""
    declared = _without_placeholder(dep, locked_version)
    req, pinned = declared.req, declared.pinned
    if (
        req is None
        or pinned is None
        or not is_real_version(locked_version)
        or not is_false_here(req.marker)
    ):
        return declared
    # *req* is this call's own parse: no caller holds it yet.
    req.specifier = parse_specifier_set("")
    return DeclaredPin(req, None, declared.dropped, pinned)


def _without_placeholder(dep: str, locked_version: str | None) -> DeclaredPin:
    """:func:`_extract_exact_pin` of *dep*, except that a placeholder pin
    (``===UNKNOWN``) is no claim: every placeholder clause, wherever it
    stands in *dep*, is dropped, and the rest of *dep* is read as declared,
    when the lock states a real *locked_version* or another clause remains
    (value-strength.md, rule 2). A lone placeholder with no lock is held as
    declared. *dep* that does not parse gives way only to a lock's real
    version, and then states no constraint that can be read."""
    req, pinned = _extract_exact_pin(dep)
    lock_is_real = is_real_version(locked_version)
    if req is None:
        if lock_is_real and is_placeholder_pin(pinned):
            return DeclaredPin(None, None, f"==={pinned}")
        return DeclaredPin(req, pinned)
    # Sorted: an older packaging iterates the clauses in hash order.
    placeholders = sorted(
        str(spec) for spec in req.specifier if is_placeholder_pin(spec.version)
    )
    rest = [str(spec) for spec in req.specifier if str(spec) not in placeholders]
    if not placeholders or not (lock_is_real or rest):
        return DeclaredPin(req, pinned)
    # *req* is this call's own parse: no caller holds it yet. Each clause
    # was parsed once already, so this parse cannot raise.
    req.specifier = parse_specifier_set(",".join(rest))
    return DeclaredPin(req, _exact_pin_of(req.specifier), placeholders[0])
