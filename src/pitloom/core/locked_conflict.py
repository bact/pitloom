# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A package that a project's lock pins at several versions: the typed
conflict record of the main package's field ``locked_dependency`` (ruled
2026-12-09: step 5, Q7 A), written on it by
:mod:`pitloom.assemble.spdx3._dep_conflicts`.

No pin is kept for such a package (the ``lock-entry-conflict``
``WARNING:``), so no rule chose: every version is a candidate
``passed-over``, with no slot, and the rule of the slot is ``no-rule``
(conflict.md, "Sites of rules 9 and 10"). A candidate's value is the
version alone (``3.4.0``, ``value_type`` ``version``) and its claim names
the package (``cfgv``; ruled 2026-12-21, step 8 Q17 B). The candidates are
in the order of their values, which is the one order of
:func:`~pitloom.core.claim._conflict_json.ordered_conflict` for a record
whose candidates differ only by value.

See also: :mod:`pitloom.core.lock_origin` (where a lock reader's records
are held), :func:`pitloom.extract.lock.common.distinct_versions` (one
per release).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import replace
from typing import Final, NamedTuple

from packaging.utils import canonicalize_name

from pitloom.core import claim as cm
from pitloom.core.field_conflict import claim_candidate
from pitloom.core.url_masking import masked_given_path
from pitloom.logging_config import loggable

__all__ = [
    "LOCKED_DEPENDENCY_FIELD",
    "SeveralVersions",
    "several_versions_conflicts",
    "told_apart",
]

log = logging.getLogger(__name__)

#: The main package's field that holds its lock's pins (singular, ruled
#: 2026-12-09; ``locked_dependencies`` in older text).
LOCKED_DEPENDENCY_FIELD: Final = "locked_dependency"
#: The ``value_type`` of a candidate (ruled: step 8 Q17 B).
_VERSION: Final = "version"


class SeveralVersions(NamedTuple):
    """A *package* its lock pins at several releases: *versions*, one per
    release, each as the lock spells it. *others*: those the lock holds for
    something else (a development group, or an entry from a URL or Git); with
    no *versions*, none of the project's own dependencies is pinned to it, though
    an extra's may be."""

    package: str
    versions: tuple[str, ...]
    others: tuple[str, ...] = ()


def _record(claim: cm.Claim, several: SeveralVersions) -> cm.ConflictRecord:
    # The spelling of the package's own claims and PURL, whatever the lock's.
    own = replace(claim, package=canonicalize_name(several.package))
    return cm.ConflictRecord(
        field=LOCKED_DEPENDENCY_FIELD,
        candidates=tuple(
            claim_candidate(
                LOCKED_DEPENDENCY_FIELD, own, version, cm.PASSED_OVER, _VERSION
            )
            for version in told_apart(several.versions)
        ),
        rules=((LOCKED_DEPENDENCY_FIELD, cm.RULE_NO_RULE),),
    )


def told_apart(versions: Iterable[str]) -> tuple[str, ...]:
    """*versions*, sorted, one of those that differ only in a credential (a
    ``Pipfile.lock`` can hold a URL as one), which the SBOM masks."""
    shown: dict[str, str] = {}
    for version in sorted(versions):
        shown.setdefault(masked_given_path(version, line=False), version)
    return tuple(shown.values())


def several_versions_conflicts(
    claim: cm.Claim, several: Iterable[SeveralVersions]
) -> tuple[cm.ConflictRecord, ...]:
    """One record per package of *several* with pins, its candidates made from
    *claim*, the lock's claim of its list; a record that breaks a rule of
    :func:`~pitloom.core.claim.conflict_problems` (fewer than two versions
    once a credential is masked, two that print alike) is not held: the ``WARNING:``
    alone says it."""
    held: list[cm.ConflictRecord] = []
    for found in several:
        if not found.versions:
            continue
        record = _record(claim, found)
        if codes := {problem.code for problem in cm.conflict_problems(record)}:
            log.debug(
                "%s record of %s not held: it breaks %s",
                LOCKED_DEPENDENCY_FIELD,
                loggable(found.package),
                ", ".join(sorted(codes)),
            )
            continue
        held.append(record)
    return tuple(held)
