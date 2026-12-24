# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency's version that its declared string and the project's lock
state differently: the conflict held for it, and the ``conflict/1``
candidates written from that.

The version that stands is the one ``_resolve_version`` keeps: an exact
pin over the lock's version, the lock's version over a range it does not
meet, both by the rule ``explicit-pin`` (ruled 2026-12-09, step 5, Q2 A,
the owner accepting that a lock standing over a range is ``explicit-pin``
too). A conflict is a typed record in the slot ``version`` when each
side's entry keeps one claim, else today's candidates
(:func:`~pitloom.core.field_conflict.ruled_conflict`); a range candidate
has ``value_type`` ``specifier`` (ruled: step 8, Q2 e).

See also: :mod:`pitloom.assemble.spdx3.deps_installed` (``_resolve_version``,
whose choice this records), :mod:`pitloom.core.field_conflict`.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from packaging.utils import canonicalize_name

from pitloom.assemble.spdx3._dep_declared_pin import _declared_pin
from pitloom.assemble.spdx3._deps_pin_checks import (
    is_exact_pin_conflict,
    is_real_version,
    satisfies_constraint,
)
from pitloom.assemble.spdx3.deps_installed import (
    _DEFAULT_LOCKED_PROVENANCE,
    VersionFrom,
    _parse_dep_name,
    _resolve_version,
)
from pitloom.core import claim as cm
from pitloom.core.field_conflict import (
    ConflictSide,
    FieldConflict,
    agreed_by,
    ruled_conflict,
    selected_from,
    with_conflict,
)

__all__ = [
    "VERSION_FIELD",
    "build_dependency_version_conflict",
    "group_version_conflicts",
    "resolve_dependency_with_conflict",
]

#: The field, and so the slot, of a dependency's version conflict (ruled:
#: step 8, Q2 e); ``conflict/1`` still names it ``dependency_version``.
VERSION_FIELD: Final = "version"
#: The ``value_type`` of a range candidate (ruled: step 8, Q2 e).
_SPECIFIER: Final = "specifier"


def build_dependency_version_conflict(
    dep: str,
    locked_version: str,
    *,
    dep_source: str,
    locked_source: str,
) -> FieldConflict | None:
    """The conflict of *dep*'s version with *locked_version*, the declared
    side first as ``conflict/1`` writes it, or ``None`` when they agree
    (PEP 440: ``==1.0`` against ``1.0.0`` agrees) or the disagreement
    cannot be determined.

    An exact pin stands over the lock's version; the lock's version over a
    range it does not meet; both ``explicit-pin``. A placeholder pin
    (``===UNKNOWN``) is no candidate: every placeholder clause is dropped,
    wherever it stands, and the rest is compared (``_declared_pin``; ruled
    2026-12-22). Nor is an exact pin whose environment marker is false here
    (ruled 2026-12-23). *dep_source* and *locked_source* are the two sides'
    provenance entries.

    Re-derives the disagreement apart from ``_resolve_version``'s own
    choice (it parses *dep* again) rather than widening that function's
    two-value return, which many callers unpack.

    ``None`` (never an empty conflict) also when the declared constraint
    could not be parsed: an inability to verify is not a conflict.
    """
    declared_pin = _declared_pin(dep, locked_version)
    req, pinned = declared_pin.req, declared_pin.pinned
    lock = ConflictSide(locked_version, locked_source)
    if pinned is not None:
        if not is_exact_pin_conflict(req, pinned, locked_version):
            return None
        pin = ConflictSide(pinned, dep_source)
        return ruled_conflict(VERSION_FIELD, cm.RULE_EXPLICIT_PIN, pin, lock)

    satisfies = satisfies_constraint(req, locked_version)
    if satisfies is None or satisfies:
        # None: the declared constraint does not parse, so no disagreement
        # can be confirmed; True: none.
        return None
    if req is None or not req.specifier:  # pragma: no cover
        # Unreachable: satisfies_constraint is False only for a parsed
        # requirement with a specifier. Kept for mypy narrowing.
        return None
    declared = ConflictSide(str(req.specifier), dep_source, _SPECIFIER)
    return ruled_conflict(
        VERSION_FIELD, cm.RULE_EXPLICIT_PIN, lock, declared, kept_first=False
    )


def resolve_dependency_with_conflict(
    dep: str,
    locked_versions: dict[str, str] | None,
    dep_provenance: str,
    locked_provenance: str | None,
    *,
    said: set[str] | None = None,
) -> tuple[str, str, str, VersionFrom | None, FieldConflict | None]:
    """*dep*'s name, the version that stands, where it came from, and its
    conflict with the lock's version when they disagree
    (:func:`build_dependency_version_conflict`). *said*: the memo of the
    placeholder pins said, as ``_resolve_version`` of
    :mod:`pitloom.assemble.spdx3.deps_installed` keeps it."""
    dep_name = _parse_dep_name(dep)
    locked_ver = (
        locked_versions.get(canonicalize_name(dep_name))
        if locked_versions is not None
        else None
    )
    if not is_real_version(locked_ver):
        # A placeholder locked value (a hand-built list; the lock readers
        # drop one) is no locked version.
        locked_ver = None
    dep_version, version_from = _resolve_version(
        dep_name, dep, locked_version=locked_ver, said=said
    )
    conflict = (
        build_dependency_version_conflict(
            dep,
            locked_ver,
            dep_source=dep_provenance,
            locked_source=locked_provenance or _DEFAULT_LOCKED_PROVENANCE,
        )
        if locked_ver is not None
        else None
    )
    return dep, dep_name, dep_version, version_from, conflict


def group_version_conflicts(
    conflicts: Iterable[FieldConflict | None],
    pin: ConflictSide | None = None,
) -> tuple[FieldConflict, ...]:
    """The *conflicts* of the declared strings one package collapsed from,
    in order, as held together
    (:func:`~pitloom.core.field_conflict.with_conflict`): two strings
    whose versions lose to one lock version (two extras with different
    ranges) are one record of every candidate, the lock's once; empty when
    none conflicted. Printed by
    :func:`~pitloom.core.field_conflict.conflict_candidates`.

    *pin* is the exact pin whose claim the package's ``version`` entry is
    of (:meth:`~pitloom.assemble.spdx3._dep_groups.DependencyGroup.pin_side`).
    Where the lock's version stood over a range, the pin gives that version
    too, so its claim is the ``selected`` candidate and the lock a source
    that agrees with it (ruled 2026-12-21, step 8 Q18 B), unless the lock's
    own spelling was passed over in the same record."""
    held: tuple[FieldConflict, ...] = ()
    # The lock's claim, which gave way to the pin: the same in each conflict.
    given_way: FieldConflict | None = None
    for conflict in conflicts:
        if conflict is None:
            continue
        # Before the fold: a pin the lock's spelling breaks and a range the
        # lock breaks have one winner only once both name the pin.
        found = conflict if pin is None else selected_from(conflict, pin)
        if found is not conflict:
            given_way = conflict
        held = with_conflict(held, found)
    if given_way is None:
        return held
    return tuple(agreed_by(record, given_way) for record in held)
