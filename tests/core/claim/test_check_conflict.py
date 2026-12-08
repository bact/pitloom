# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the rules of a conflict record (R14, R15, and the facet rules
of each candidate).

Each case asserts the exact rules broken, so a case breaks the one rule it
names and no other.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._check_conflict`, ``test_check.py`` (the
rules of one claim).
"""

from __future__ import annotations

import dataclasses
import re
from typing import Any

import pytest

from pitloom.core.claim import _vocab as v
from pitloom.core.claim._check_conflict import conflict_problems
from pitloom.core.claim._records import (
    Candidate,
    ConflictRecord,
    Grade,
    SourceRef,
)

_RULE = re.compile(r"^((?:candidate \d+: )?(?:R\d+|Tool)):")
_TOOL = "licenseid==0.10.1"
_MANIFEST = SourceRef(label="pyproject.toml", kind="manifest", location="license")
_LICENSE = SourceRef(label="LICENSE", kind="package-file")
_LINKED = SourceRef(label="https://example.org/l", kind="linked-document")
_MODEL = SourceRef(label="model.gguf", kind="artifact-content")
# A value outside a closed list, as a parsed fragment can hold it.
_BAD_GRADE: Any = "maybe"


def rules_of(problems: tuple[str, ...]) -> tuple[str, ...]:
    """The rule ids at the head of *problems*, in order."""
    found = [_RULE.match(problem) for problem in problems]
    return tuple(
        m.group(1) if m else problem for m, problem in zip(found, problems, strict=True)
    )


_DECL = v.DECLARED_LICENSE_SLOT
_CONC = v.CONCLUDED_LICENSE_SLOT
_MIT = Candidate(
    value="MIT",
    status="coexisting",
    slot=_DECL,
    asserter="originator",
    basis="declared",
    source=_MANIFEST,
)
_APACHE = dataclasses.replace(
    _MIT,
    value="Apache-2.0",
    method="matched",
    technique="license-text",
    tool=_TOOL,
    source=_LICENSE,
)
_PAGE = ConflictRecord(
    field="license",
    candidates=(_MIT, _APACHE),
    grades=(Grade((0, 1), "compatible"),),
    schema=v.CONFLICT_SCHEMA,
    kind=v.CONFLICT_KIND,
)
_HUB = Candidate(
    value="7",
    status="passed-over",
    asserter="other-party",
    basis="detected",
    source=SourceRef(label="Hugging Face Hub API", kind="registry"),
)
_SUM = Candidate(
    value="8",
    status="selected",
    slot="parameter-count",
    asserter="sbom-tool",
    basis="measured",
    method="derived",
    technique="tensor-element-sum",
    source=_MODEL,
)
_COUNT = ConflictRecord(
    field="parameter-count",
    candidates=(_SUM, _HUB),
    rules=(("parameter-count", "basis-order"),),
)


def _with(record: ConflictRecord, place: int, **changes: Any) -> ConflictRecord:
    candidates = list(record.candidates)
    candidates[place] = dataclasses.replace(candidates[place], **changes)
    return dataclasses.replace(record, candidates=tuple(candidates))


_NC, _NEAR = v.RULE_NOT_COMPARABLE, v.NO_CLAIM_NEAR_MISS


def _grades(*grades: Grade) -> ConflictRecord:
    return dataclasses.replace(_PAGE, grades=grades)


BAD_RECORDS: dict[str, tuple[ConflictRecord, tuple[str, ...]]] = {
    "one-candidate": (
        dataclasses.replace(_PAGE, candidates=(_MIT,), grades=()),
        ("R15",),
    ),
    "facet": (_with(_PAGE, 1, basis="measured"), ("candidate 1: R4",)),
    "status-list": (_with(_PAGE, 0, status="won"), ("candidate 0: R1",)),
    "no-slot": (_with(_COUNT, 0, slot=None), ("candidate 0: R15",)),
    "coexisting-elsewhere": (
        _with(_COUNT, 0, status="coexisting"),
        ("candidate 0: R15",),
    ),
    "selected-declared": (_with(_PAGE, 0, status="selected"), ("candidate 0: R15",)),
    "two-selected": (dataclasses.replace(_COUNT, candidates=(_SUM, _SUM)), ("R15",)),
    "other-party-slot": (
        _with(_PAGE, 0, asserter="other-party"),
        ("candidate 0: R14",),
    ),
    "tool-linked-slot": (
        _with(
            _PAGE,
            1,
            asserter="sbom-tool",
            basis="detected",
            status="selected",
            slot=_CONC,
            source=_LINKED,
        ),
        ("candidate 1: R14",),
    ),
    "rule-list": (
        dataclasses.replace(_COUNT, rules=(("parameter-count", "newest"),)),
        ("R1",),
    ),
    "two-rules": (
        dataclasses.replace(_COUNT, rules=(("x", "latest"), ("x", "tie-break"))),
        ("R15",),
    ),
    "grade-self": (_grades(Grade((0, 0), "compatible")), ("R15",)),
    "grade-range": (_grades(Grade((0, 2), "compatible")), ("R15",)),
    "grade-negative": (_grades(Grade((-1, 0), "compatible")), ("R15",)),
    "grade-twice": (
        _grades(Grade((0, 1), "compatible"), Grade((1, 0), "incompatible")),
        ("R15",),
    ),
    "grade-list": (_grades(Grade((0, 1), _BAD_GRADE)), ("R1",)),
    "no-conclusion": (dataclasses.replace(_PAGE, no_conclusion="over-cap"), ("R15",)),
    "selected-and-no-conclusion": (
        dataclasses.replace(_COUNT, no_conclusion=v.NO_CONCLUSION_RELATION_UNKNOWN),
        ("R15",),
    ),
    "grade-negative-second": (_grades(Grade((0, -1), "compatible")), ("R15",)),
    "reason-no-match": (
        _with(_COUNT, 1, reason=v.NO_CLAIM_NO_MATCH),
        ("candidate 1: R15",),
    ),
    "reason-names-no-license": (
        _with(_COUNT, 1, reason=v.NO_CLAIM_NAMES_NO_LICENSE),
        ("candidate 1: R15",),
    ),
    "kind": (dataclasses.replace(_PAGE, kind="clash"), ("R15",)),
    "schema": (dataclasses.replace(_PAGE, schema="conflict/1"), ("R15",)),
    "rule-not-selection": (
        _with(_COUNT, 1, rule=v.CONCLUSION_SOLE_STATEMENT),
        ("candidate 1: R15",),
    ),
    "reason-not-no-claim": (
        _with(_COUNT, 1, reason=v.NO_CONCLUSION_DIFFERS),
        ("candidate 1: R15",),
    ),
    "rule-selected": (_with(_COUNT, 0, rule=_NC), ("candidate 0: R15",)),
    "reason-selected": (_with(_COUNT, 0, reason=_NEAR), ("candidate 0: R15",)),
    "rule-and-reason": (
        _with(_COUNT, 1, rule=_NC, reason=_NEAR),
        ("candidate 1: R15",),
    ),
}


def test_good_records_break_no_rule() -> None:
    """The record of conflict.md, a selection with a passed-over other
    party, and an other-party licence with no slot pass."""
    licence = dataclasses.replace(_PAGE, candidates=(_MIT, _APACHE, _HUB))
    assert not conflict_problems(_PAGE)
    assert not conflict_problems(_COUNT)
    assert not conflict_problems(licence)
    # A passed-over candidate with its selection rule, or its no-claim reason.
    assert not conflict_problems(_with(_COUNT, 1, rule=_NC))
    assert not conflict_problems(_with(_COUNT, 1, reason=_NEAR))
    # A pair named in the other order names the same two candidates.
    assert not conflict_problems(_grades(Grade((1, 0), "compatible")))


@pytest.mark.parametrize("reason", v.NAMING_NO_CLAIM_REASONS, ids=str)
def test_a_passed_over_candidate_takes_a_reason_that_names_a_licence(
    reason: str,
) -> None:
    """R15: each reason of a source that names a licence is allowed."""
    assert not conflict_problems(_with(_COUNT, 1, reason=reason))


def test_a_concluded_value_and_passed_over_names_break_no_rule() -> None:
    """A selected concluded licence beside the licences a source named
    without declaring them, with no ``no_conclusion`` (ruled 2026-12-08)."""
    named = Candidate(
        value="GPL-2.0-or-later",
        status="passed-over",
        asserter="sbom-tool",
        basis="detected",
        method="matched",
        technique="license-text",
        tool=_TOOL,
        source=_LICENSE,
        reason=_NEAR,
    )
    concluded = Candidate(
        value="GPL-2.0-only",
        status="selected",
        slot=_CONC,
        asserter="sbom-tool",
        basis="inferred",
        method="synthesized",
    )
    record = ConflictRecord(
        field="license",
        candidates=(dataclasses.replace(_MIT, value="GPL-2.0"), named, concluded),
        rules=((_CONC, v.CONCLUSION_VARIANT_DEFAULT),),
    )
    assert not conflict_problems(record)


@pytest.mark.parametrize(
    "reason",
    [v.NO_CLAIM_SEVERAL_TEXTS, v.NO_CONCLUSION_DIFFERS, v.NO_CONCLUSION_NO_STATEMENT],
    ids=["no-claim", "own", "own-first"],
)
def test_no_conclusion_takes_a_no_claim_or_its_own_reason(reason: str) -> None:
    """R15: the key holds a source's no-claim reason or a conclusion's own."""
    assert not conflict_problems(dataclasses.replace(_PAGE, no_conclusion=reason))
    assert reason in v.NO_CONCLUSION_REASONS


def test_licence_slot_is_checked_for_a_licence_with_a_slot_only() -> None:
    """R14 needs a licence field and a slot: each condition alone."""
    other = _with(_PAGE, 0, asserter="other-party")
    assert not conflict_problems(dataclasses.replace(other, field="x"))
    no_slot = _with(other, 0, slot=None, status="passed-over")
    assert not conflict_problems(no_slot)


@pytest.mark.parametrize(
    ("record", "expected"), BAD_RECORDS.values(), ids=BAD_RECORDS.keys()
)
def test_bad_records_break_their_rule(
    record: ConflictRecord, expected: tuple[str, ...]
) -> None:
    """Each case breaks exactly the rules it names."""
    assert rules_of(conflict_problems(record)) == expected
