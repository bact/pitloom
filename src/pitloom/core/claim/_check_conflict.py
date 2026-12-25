# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of the claim model that code can check on a conflict record.

:func:`conflict_problems` checks one
:class:`~pitloom.core.claim._records.ConflictRecord`: the claim of each
candidate with the rules of a claim, then its slot and why it was passed
over, then the record's own keys. Problems are
:class:`~pitloom.core.claim._problems.ClaimProblem` values in a fixed
order, as in :mod:`pitloom.core.claim._check`; nothing is raised.

See also: :mod:`pitloom.core.claim._check` (the rules of one claim, which
this module applies to each candidate) and
:mod:`pitloom.core.claim._conflict_json` (the record's JSON statement).
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from pitloom.core.claim import _vocab as v
from pitloom.core.claim import _vocab_outcome as vo
from pitloom.core.claim._candidate_json import candidate_text
from pitloom.core.claim._check import claim_problems, member_problems, rule_problems
from pitloom.core.claim._defaults import licence_slots
from pitloom.core.claim._problems import ClaimProblem, problem
from pitloom.core.claim._records import Claim, SourceRef

if TYPE_CHECKING:
    from collections.abc import Iterable

    from pitloom.core.claim._records import Candidate, ConflictRecord

__all__ = ["LIST_FIELDS", "conflict_problems"]

#: The fields that hold a list, whose one slot takes several values: each
#: candidate that stands beside another is ``coexisting``. ``base_model`` is
#: ruled (2026-12-24, steps 8 and 9, question 11); ``base_model_relation``
#: holds two when a card's word stands beside a Hub tag's. A closed list: a
#: field not named here takes one value, and no record says of itself that
#: its field holds a list.
LIST_FIELDS: Final[tuple[str, ...]] = ("base_model", "base_model_relation")

#: The keys of a claim that a value nobody is known to state has not
#: (:func:`_is_unclaimed`).
_UNCLAIMED_LACKS: Final[frozenset[str]] = frozenset({"asserter", "basis", "source"})


def _slots_of(field: str) -> tuple[str, ...]:
    """The slot words of *field*: a licence's two, else the field name."""
    if field == v.LICENSE_FIELD:
        return (v.LICENSE_DECLARED_SLOT, v.LICENSE_CONCLUDED_SLOT)
    return (field,)


def _is_selected_by_no_rule(record: ConflictRecord, candidate: Candidate) -> bool:
    """Whether *candidate* is ``selected`` in the declared licence slot
    while *record* names no rule that chose it there (``no-rule`` says that
    none did): such a licence is ``coexisting``."""
    if (candidate.status, candidate.slot) != (v.SELECTED, v.LICENSE_DECLARED_SLOT):
        return False
    return not any(
        slot == v.LICENSE_DECLARED_SLOT and rule != v.RULE_NO_RULE
        for slot, rule in record.rules
    )


def _takes_several(field: str, slot: str | None) -> bool:
    """Whether *slot* of a record of *field* takes several values: the
    declared licence's, and the one slot of a field that holds a list
    (:data:`LIST_FIELDS`)."""
    if slot == v.LICENSE_DECLARED_SLOT:
        return True
    return field in LIST_FIELDS and slot == field


def _slot(record: ConflictRecord, candidate: Candidate) -> list[ClaimProblem]:
    problems = member_problems("status", candidate.status, v.CANDIDATE_STATUSES)
    if candidate.slot is None and candidate.status != v.PASSED_OVER:
        problems.append(problem("slot-missing", "slot"))
    if candidate.slot is not None and candidate.status == v.PASSED_OVER:
        problems.append(problem("passed-over-with-slot", "slot"))
    if record.field != v.LICENSE_FIELD and candidate.slot not in (None, record.field):
        problems.append(problem("slot-not-of-field", "slot"))
    if candidate.status == v.COEXISTING and not _takes_several(
        record.field, candidate.slot
    ):
        problems.append(problem("coexisting-wrong-slot", "slot"))
    if _is_selected_by_no_rule(record, candidate):
        problems.append(problem("selected-in-declared-slot", "slot"))
    if record.field == v.LICENSE_FIELD and candidate.slot is not None:
        claim = candidate.claim
        if candidate.slot not in licence_slots(claim.asserter, claim.kind):
            problems.append(problem("licence-slot-wrong", "slot"))
    return problems


def _claim(field: str, claim: Claim) -> list[ClaimProblem]:
    """The rules the *claim* of a candidate of a record of *field* breaks:
    that it is of that field and names no element (the record names both,
    and the statement writes neither of the claim's); those of
    :func:`~pitloom.core.claim._check.claim_problems`, but a candidate's
    claim has a value also where its source gave a no-claim reason, so
    ``reason-not-allowed`` is not one (:func:`_why_passed` checks the
    reason); and that it has a value."""
    problems = [
        found for found in claim_problems(claim) if found.code != "reason-not-allowed"
    ]
    if claim.field != field:
        problems.append(problem("candidate-field-differs", "field"))
    if claim.element is not None:
        problems.append(problem("candidate-names-element", "element"))
    if claim.value is None:
        problems.append(problem("facet-missing", "value"))
    return problems


def _is_unclaimed(candidate: Candidate) -> bool:
    """Whether *candidate*, of a record a merge makes, is a value nobody is
    known to state: a value and, of a fragment, the fragment as its source,
    with or without sources that agree (each states its own asserter). No
    asserter or basis is assumed for one (asserter.md, rule 7), so none is
    missing."""
    claim, source = candidate.claim, None
    if candidate.fragment is not None and claim.source is not None:
        source = SourceRef(label=claim.source.label, kind=v.KIND_FRAGMENT)
    if (source is None) != (candidate.fragment is None):
        return False
    return replace(claim, agrees=()) == Claim(
        field=claim.field, element=claim.element, source=source, value=claim.value
    )


def _why_passed(candidate: Candidate) -> list[ClaimProblem]:
    rule, reason = candidate.eligibility_rule, candidate.claim.reason
    problems: list[ClaimProblem] = []
    if rule is not None and rule not in v.ELIGIBILITY_RULES:
        problems.append(problem("rule-not-eligibility", "eligibility_rule"))
    if reason is not None and reason not in vo.NAMING_NO_CLAIM_REASONS:
        problems.append(problem("reason-not-naming", "reason"))
    if (rule, reason) != (None, None) and candidate.status != v.PASSED_OVER:
        problems.append(problem("why-not-passed-over", "status"))
    if rule is not None and reason is not None:
        problems.append(problem("eligibility-rule-and-reason"))
    return problems


def _candidate(
    record: ConflictRecord, index: int, candidate: Candidate, *, merge_made: bool
) -> list[ClaimProblem]:
    """The problems of *candidate*, each at its place under
    ``candidate[<index>]``. *merge_made*: a merge made *record*, so that it
    may hold a value nobody is known to state (:func:`_is_unclaimed`)."""
    prefix = f"candidate[{index}]"
    claim = _claim(record.field, candidate.claim)
    if merge_made and _is_unclaimed(candidate):
        claim = [found for found in claim if found.place not in _UNCLAIMED_LACKS]
    return [
        replace(found, place=f"{prefix}.{found.place}" if found.place else prefix)
        for found in (
            *claim,
            *_slot(record, candidate),
            *_why_passed(candidate),
        )
    ]


def _repeated(places: Iterable[tuple[int, str | None]]) -> list[int]:
    """Of *places*, ``(index, key)`` pairs, the index of the second place of
    each key given more than once, in the order of the keys as strings
    (a tie in the order the keys are first given)."""
    indices: dict[str | None, list[int]] = {}
    for index, key in places:
        indices.setdefault(key, []).append(index)
    ordered = sorted(indices.items(), key=lambda item: str(item[0]))
    return [found[1] for _, found in ordered if len(found) > 1]


def _selected(record: ConflictRecord) -> list[ClaimProblem]:
    selected = [
        (index, candidate.slot)
        for index, candidate in enumerate(record.candidates)
        if candidate.status == v.SELECTED
    ]
    problems = [
        problem("selected-repeated", f"candidate[{index}].slot")
        for index in _repeated(selected)
    ]
    concluded = any(slot != v.LICENSE_DECLARED_SLOT for _, slot in selected)
    if concluded and record.no_conclusion is not None:
        problems.append(problem("no-conclusion-with-selected", "no_conclusion"))
    return problems


def _coexisting(record: ConflictRecord) -> list[ClaimProblem]:
    """Of a field that holds a list, where a candidate is ``coexisting``:
    none is ``selected`` beside it (the values that stand do so alike),
    and the rule of the slot is ``no-rule`` when every candidate stands,
    and one that chose when any was passed over."""
    statuses = {candidate.status for candidate in record.candidates}
    if record.field not in LIST_FIELDS or v.COEXISTING not in statuses:
        return []
    problems: list[ClaimProblem] = []
    if v.SELECTED in statuses:
        problems.append(problem("coexisting-with-selected", "candidate"))
    rule = next((rule for slot, rule in record.rules if slot == record.field), None)
    if rule is None or (rule != v.RULE_NO_RULE) != (v.PASSED_OVER in statuses):
        problems.append(problem("coexisting-rule-wrong", "rule"))
    return problems


def _rules(record: ConflictRecord) -> list[ClaimProblem]:
    problems = [
        found
        for index, (_, rule) in enumerate(record.rules)
        for found in rule_problems(rule, f"rule[{index}]")
    ]
    slots = enumerate(slot for slot, _ in record.rules)
    problems.extend(
        problem("rule-repeated", f"rule[{index}]") for index in _repeated(slots)
    )
    allowed = _slots_of(record.field)
    for index, (slot, _) in enumerate(record.rules):
        if slot not in allowed:
            problems.append(problem("rule-slot-not-of-field", f"rule[{index}]"))
    return problems


def _grades(record: ConflictRecord) -> list[ClaimProblem]:
    problems: list[ClaimProblem] = []
    size = len(record.candidates)
    seen: set[tuple[int, int]] = set()
    for index, grade in enumerate(record.grades):
        place = f"grade[{index}]"
        first, second = grade.pair
        key = (min(first, second), max(first, second))
        if first == second or not (0 <= first < size and 0 <= second < size):
            problems.append(problem("grade-pair-invalid", place))
        elif key in seen:
            problems.append(problem("grade-pair-repeated", place))
        seen.add(key)
        problems.extend(member_problems(place, grade.grade, v.GRADES))
    return problems


def _envelope(record: ConflictRecord) -> list[ClaimProblem]:
    problems: list[ClaimProblem] = []
    if len(record.candidates) < 2:
        problems.append(problem("candidates-too-few", "candidate"))
    seen: set[str] = set()
    for index, candidate in enumerate(record.candidates):
        written = candidate_text(candidate)
        if written in seen:
            problems.append(problem("candidate-repeated", f"candidate[{index}]"))
        seen.add(written)
    if record.no_conclusion not in (None, *vo.NO_CONCLUSION_REASONS):
        problems.append(problem("no-conclusion-unknown", "no_conclusion"))
    if record.kind not in (None, v.CONFLICT_KIND):
        problems.append(problem("record-kind-wrong", "kind"))
    if record.schema not in (None, v.CONFLICT_SCHEMA):
        problems.append(problem("record-schema-wrong", "schema"))
    return problems


def conflict_problems(record: ConflictRecord) -> tuple[ClaimProblem, ...]:
    """The rules a conflict *record* breaks: per candidate (at its place
    ``candidate[<n>]``, from 0) the rules of its claim
    (:func:`~pitloom.core.claim._check.claim_problems`, but for a ``reason``
    beside a value), that it is of the record's field and names no element
    of its own (R15) and has a value (R16; in a record a merge makes, a value
    alone, or one with its fragment as the source, needs no asserter and no
    basis), its status and slot
    (R15: a slot unless ``passed-over``, then none; the slot word of a
    field with one slot is the field name; ``selected`` in the declared
    licence slot only when the record names the rule that chose it, else
    ``coexisting``; ``coexisting`` in that slot, and in the slot of a field
    that holds a list, only), for a licence the slot of its
    asserter (R14), and its eligibility rule or a no-claim reason that names
    a licence (:data:`~pitloom.core.claim._vocab_outcome.NAMING_NO_CLAIM_REASONS`),
    one at most and only when ``passed-over`` (R15); then at most one
    ``selected`` per slot and no ``no_conclusion`` beside a candidate
    ``selected`` in another slot than the declared licence's (a value
    concluded and "nothing concluded" contradict each other; a licence
    selected as the declared one is no conclusion), of a field that holds a
    list no ``selected`` beside a ``coexisting`` one, whose slot's rule is
    ``no-rule`` when none was passed over, else one that chose, one rule per
    slot from
    the registries, each for a slot of the field, the grades, and the
    record's own keys (R15: two candidates at least, none written as another
    is, each such one after the first reported: two that differ only by what
    the sanitiser changes are one candidate to a reader, and have no one
    order). A place names a key as the statement spells it
    (``no_conclusion``); ``rule[<n>]`` is
    the *n*-th pair of :attr:`ConflictRecord.rules`."""
    # One of the candidates of a record a merge makes names its fragment.
    merge_made = any(one.fragment is not None for one in record.candidates)
    problems = [
        found
        for index, candidate in enumerate(record.candidates)
        for found in _candidate(record, index, candidate, merge_made=merge_made)
    ]
    problems.extend(_selected(record))
    problems.extend(_coexisting(record))
    problems.extend(_rules(record))
    problems.extend(_grades(record))
    problems.extend(_envelope(record))
    return tuple(problems)
