# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A package that a project's lock pins at several versions: the typed
conflict record of the main package's field ``locked_dependency`` (ruled
2026-12-09: step 5, Q7 A), held and not written.

No pin is kept for such a package (the ``lock-entry-conflict``
``WARNING:``), so no rule chose: every version is a candidate
``passed-over``, with no slot, and the rule of the slot is ``no-rule``
(conflict.md, "Sites of rules 9 and 10"). A candidate's value is the pin
as the list would hold it (``cfgv==3.4.0``): a candidate has no place for
the package of its claim, so the value names it. The candidates are in
the order of their values, which is the one order of
:func:`~pitloom.core.claim._conflict_json.ordered_conflict` for a record
whose candidates differ only by value.

See also: :mod:`pitloom.core.lock_origin` (where a lock reader's records
are held), :func:`pitloom.extract.lock.common.distinct_pins` (one pin per
release).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.field_conflict import claim_candidate
from pitloom.logging_config import loggable

__all__ = ["LOCKED_DEPENDENCY_FIELD", "SeveralVersions", "several_versions_conflicts"]

log = logging.getLogger(__name__)

#: The main package's field that holds its lock's pins (singular, ruled
#: 2026-12-09; ``locked_dependencies`` in older text).
LOCKED_DEPENDENCY_FIELD: Final = "locked_dependency"


class SeveralVersions(NamedTuple):
    """A *package* its lock pins at several releases: *pins*, one per
    release, each as the list would hold it (``name==version``)."""

    package: str
    pins: tuple[str, ...]


def _record(claim: cm.Claim, several: SeveralVersions) -> cm.ConflictRecord:
    return cm.ConflictRecord(
        field=LOCKED_DEPENDENCY_FIELD,
        candidates=tuple(
            claim_candidate(claim, pin, cm.PASSED_OVER, None)
            for pin in sorted(several.pins)
        ),
        rules=((LOCKED_DEPENDENCY_FIELD, cm.RULE_NO_RULE),),
    )


def several_versions_conflicts(
    claim: cm.Claim, several: Iterable[SeveralVersions]
) -> tuple[cm.ConflictRecord, ...]:
    """One record per package of *several*, its candidates made from
    *claim*, the lock's claim of its list; a record that breaks a rule of
    :func:`~pitloom.core.claim.conflict_problems` (fewer than two pins,
    two that print alike) is not held, as nothing writes it."""
    held: list[cm.ConflictRecord] = []
    for found in several:
        record = _record(claim, found)
        problems = cm.conflict_problems(record)
        if problems:
            log.debug(
                "%s record of %s not held: it breaks %s",
                LOCKED_DEPENDENCY_FIELD,
                loggable(found.package),
                ", ".join(sorted({problem.code for problem in problems})),
            )
            continue
        held.append(record)
    return tuple(held)
