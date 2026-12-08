# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of the claim model that code can check on a conflict record.

:func:`conflict_problems` checks one
:class:`~pitloom.core.claim._records.ConflictRecord`: each candidate with
the facet rules of a claim, then its slot and why it was passed over, then
the record's own keys. Problems are strings in a fixed order, as in
:mod:`pitloom.core.claim._check`; nothing is raised.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._check` (the rules of one claim, which
this module applies to each candidate).
"""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

from pitloom.core.claim import _vocab as v
from pitloom.core.claim._check import facet_problems, member_problems, rule_problems
from pitloom.core.claim._defaults import licence_slot

if TYPE_CHECKING:
    from pitloom.core.claim._records import Candidate, ConflictRecord

__all__ = ["conflict_problems"]


def _slot(record: ConflictRecord, candidate: Candidate) -> list[str]:
    problems = member_problems("status", candidate.status, v.CANDIDATE_STATUSES)
    if candidate.slot is None and candidate.status != v.PASSED_OVER:
        problems.append("R15: a candidate with no slot is passed-over")
    if candidate.status == v.COEXISTING and candidate.slot != v.DECLARED_LICENSE_SLOT:
        problems.append("R15: coexisting is only in the declared licence slot")
    if candidate.status == v.SELECTED and candidate.slot == v.DECLARED_LICENSE_SLOT:
        problems.append("R15: the declared licence slot takes coexisting values")
    if record.field == v.LICENSE_FIELD and candidate.slot is not None:
        kind = None if candidate.source is None else candidate.source.kind
        expected = licence_slot(candidate.asserter, kind)
        if candidate.slot != expected:
            problems.append(
                f"R14: a licence by {candidate.asserter} fills {expected},"
                f" not {candidate.slot}"
            )
    return problems


def _why_passed(candidate: Candidate) -> list[str]:
    rule, reason = candidate.rule, candidate.reason
    problems: list[str] = []
    if rule is not None and rule not in v.SELECTION_RULES:
        problems.append(f"R15: rule {rule!r} is not a selection rule")
    if reason is not None and reason not in v.NAMING_NO_CLAIM_REASONS:
        problems.append(f"R15: reason {reason!r} is no reason that names a licence")
    if (rule, reason) != (None, None) and candidate.status != v.PASSED_OVER:
        problems.append("R15: only a passed-over candidate carries rule or reason")
    if rule is not None and reason is not None:
        problems.append("R15: a candidate carries a rule or a reason, not both")
    return problems


def _candidate(record: ConflictRecord, candidate: Candidate) -> list[str]:
    return [
        *facet_problems(candidate, candidate.tool),
        *_slot(record, candidate),
        *_why_passed(candidate),
    ]


def _selected(record: ConflictRecord) -> list[str]:
    counts = Counter(c.slot for c in record.candidates if c.status == v.SELECTED)
    problems = [
        f"R15: slot {slot} has {count} selected candidates"
        for slot, count in sorted(counts.items(), key=lambda item: str(item[0]))
        if count > 1
    ]
    if counts and record.no_conclusion is not None:
        problems.append("R15: a record with a selected candidate concludes")
    return problems


def _rules(record: ConflictRecord) -> list[str]:
    problems = [p for _, rule in record.rules for p in rule_problems(rule)]
    counts = Counter(slot for slot, _ in record.rules)
    problems.extend(
        f"R15: slot {slot} has {count} rules"
        for slot, count in sorted(counts.items())
        if count > 1
    )
    return problems


def _grades(record: ConflictRecord) -> list[str]:
    problems: list[str] = []
    size = len(record.candidates)
    seen: set[tuple[int, int]] = set()
    for grade in record.grades:
        first, second = grade.pair
        key = (min(first, second), max(first, second))
        if first == second or not (0 <= first < size and 0 <= second < size):
            problems.append(f"R15: grade pair {grade.pair} names no two candidates")
        elif key in seen:
            problems.append(f"R15: grade pair {grade.pair} is graded twice")
        seen.add(key)
        problems.extend(member_problems("grade", grade.grade, v.GRADES))
    return problems


def _envelope(record: ConflictRecord) -> list[str]:
    problems: list[str] = []
    if len(record.candidates) < 2:
        problems.append("R15: a conflict record holds at least two candidates")
    if record.no_conclusion not in (None, *v.NO_CONCLUSION_REASONS):
        problems.append(f"R15: no conclusion {record.no_conclusion!r} is not known")
    if record.kind not in (None, v.CONFLICT_KIND):
        problems.append(f"R15: kind {record.kind!r} is not {v.CONFLICT_KIND}")
    if record.schema not in (None, v.CONFLICT_SCHEMA):
        problems.append(f"R15: schema {record.schema!r} is not {v.CONFLICT_SCHEMA}")
    return problems


def conflict_problems(record: ConflictRecord) -> tuple[str, ...]:
    """The rules a conflict *record* breaks: per candidate (prefixed with its
    place) the facet rules of
    :func:`~pitloom.core.claim._check.claim_problems`, its status and slot
    (R15), for a licence the slot of its asserter (R14), and its selection
    rule or a no-claim reason that names a licence
    (:data:`~pitloom.core.claim._vocab.NAMING_NO_CLAIM_REASONS`), one at
    most and only when ``passed-over`` (R15); then at most one ``selected``
    per slot and no ``no_conclusion`` beside a ``selected`` candidate (a
    value concluded and "nothing concluded" contradict each other), one
    rule per slot from the registries, the grades, and the record's own
    keys (R15)."""
    problems = [
        f"candidate {place}: {problem}"
        for place, candidate in enumerate(record.candidates)
        for problem in _candidate(record, candidate)
    ]
    problems.extend(_selected(record))
    problems.extend(_rules(record))
    problems.extend(_grades(record))
    problems.extend(_envelope(record))
    return tuple(problems)
