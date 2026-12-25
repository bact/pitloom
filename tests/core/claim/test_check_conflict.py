# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the rules of a conflict record (R14, R15, and the facet rules
of each candidate).

Each case asserts the exact problem codes and their places, so a case
breaks the one rule it names and no other.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._check_conflict`, ``test_check.py`` (the
rules of one claim).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator
from typing import Any

import pytest

from pitloom.core.claim import _vocab as v
from pitloom.core.claim import _vocab_outcome as vo
from pitloom.core.claim._check_conflict import conflict_problems
from pitloom.core.claim._problems import ClaimProblem
from pitloom.core.claim._records import (
    Agreeing,
    ChangeSteps,
    ConflictRecord,
    Grade,
    SourceRef,
)
from tests._candidates import candidate, changed

_TOOL = "licenseid 0.10.1"
_MANIFEST = SourceRef(label="pyproject.toml", kind="manifest", location="license")
_LICENSE = SourceRef(label="LICENSE", kind="package-file")
_LINKED = SourceRef(label="https://example.org/l", kind="linked-document")
_MODEL = SourceRef(label="model.gguf", kind="artifact-content")
# A value outside a closed list, as a parsed fragment can hold it.
_BAD_GRADE: Any = "maybe"


def found_in(problems: tuple[ClaimProblem, ...]) -> tuple[tuple[str, str], ...]:
    """The code and place of each of *problems*, in order."""
    return tuple((problem.code, problem.place) for problem in problems)


_DECL = v.LICENSE_DECLARED_SLOT
_CONC = v.LICENSE_CONCLUDED_SLOT
_MIT = candidate(
    "license",
    "coexisting",
    value="MIT",
    slot=_DECL,
    asserter="originator",
    basis="declared",
    source=_MANIFEST,
)
_APACHE = changed(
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
_HUB = candidate(
    "byte_size",
    "passed-over",
    value="7",
    asserter="other-party",
    basis="detected",
    source=SourceRef(label="Hugging Face Hub API", kind="registry"),
)
# A content fact Pitloom measured against another party's value of it.
_FIELD = "byte_size"
_SUM = candidate(
    "byte_size",
    "selected",
    value="8",
    slot=_FIELD,
    asserter="sbom-tool",
    basis="measured",
    method="derived",
    technique="byte-count",
    source=_MODEL,
)
_COUNT = ConflictRecord(
    field=_FIELD,
    candidates=(_SUM, _HUB),
    rules=((_FIELD, "basis-order"),),
)


def _with(record: ConflictRecord, place: int, **changes: Any) -> ConflictRecord:
    candidates = list(record.candidates)
    candidates[place] = changed(candidates[place], **changes)
    return dataclasses.replace(record, candidates=tuple(candidates))


_NC, _NEAR = v.ELIGIBILITY_NOT_COMPARABLE, vo.NO_CLAIM_NEAR_MISS


def _grades(*grades: Grade) -> ConflictRecord:
    return dataclasses.replace(_PAGE, grades=grades)


BAD_RECORDS: dict[str, tuple[ConflictRecord, tuple[tuple[str, str], ...]]] = {
    "one-candidate": (
        dataclasses.replace(_PAGE, candidates=(_MIT,), grades=()),
        (("candidates-too-few", "candidate"),),
    ),
    "facet": (
        _with(_PAGE, 1, basis="measured"),
        (("basis-tool-only", "candidate[1].basis"),),
    ),
    "status-list": (
        _with(_PAGE, 0, status="won"),
        (("value-not-in-list", "candidate[0].status"),),
    ),
    "no-slot": (_with(_COUNT, 0, slot=None), (("slot-missing", "candidate[0].slot"),)),
    "coexisting-elsewhere": (
        _with(_COUNT, 0, status="coexisting"),
        (("coexisting-wrong-slot", "candidate[0].slot"),),
    ),
    "selected-declared": (
        _with(_PAGE, 0, status="selected"),
        (("selected-in-declared-slot", "candidate[0].slot"),),
    ),
    "two-selected": (
        dataclasses.replace(_COUNT, candidates=(_SUM, _SUM)),
        (
            ("selected-repeated", "candidate[1].slot"),
            ("candidate-repeated", "candidate[1]"),
        ),
    ),
    "candidate-written-alike": (
        dataclasses.replace(
            _COUNT,
            candidates=(
                _SUM,
                # a display control and its own six characters of escape
                changed(_HUB, note=chr(0x202E)),
                changed(_HUB, note=chr(92) + "u202e"),
            ),
        ),
        (("candidate-repeated", "candidate[2]"),),
    ),
    "candidate-twice": (
        dataclasses.replace(_COUNT, candidates=(_SUM, _HUB, _HUB, _HUB)),
        (
            ("candidate-repeated", "candidate[2]"),
            ("candidate-repeated", "candidate[3]"),
        ),
    ),
    "other-party-slot": (
        _with(_PAGE, 0, asserter="other-party"),
        (("licence-slot-wrong", "candidate[0].slot"),),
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
        (("licence-slot-wrong", "candidate[1].slot"),),
    ),
    "rule-list": (
        dataclasses.replace(_COUNT, rules=((_FIELD, "newest"),)),
        (("rule-unknown", "rule[0]"),),
    ),
    "two-rules": (
        dataclasses.replace(_COUNT, rules=((_FIELD, "latest"), (_FIELD, "tie-break"))),
        (("rule-repeated", "rule[1]"),),
    ),
    "passed-over-slot": (
        _with(_COUNT, 1, slot=_FIELD),
        (("passed-over-with-slot", "candidate[1].slot"),),
    ),
    "slot-of-another-field": (
        _with(_COUNT, 0, slot="version"),
        (("slot-not-of-field", "candidate[0].slot"),),
    ),
    "rule-slot-of-another-field": (
        dataclasses.replace(_COUNT, rules=(("version", "basis-order"),)),
        (("rule-slot-not-of-field", "rule[0]"),),
    ),
    "rule-slot-spdx-name": (
        dataclasses.replace(_PAGE, rules=(("hasConcludedLicense", "stated-tie"),)),
        (("rule-slot-not-of-field", "rule[0]"),),
    ),
    "grade-self": (
        _grades(Grade((0, 0), "compatible")),
        (("grade-pair-invalid", "grade[0]"),),
    ),
    "grade-range": (
        _grades(Grade((0, 2), "compatible")),
        (("grade-pair-invalid", "grade[0]"),),
    ),
    "grade-negative": (
        _grades(Grade((-1, 0), "compatible")),
        (("grade-pair-invalid", "grade[0]"),),
    ),
    "grade-twice": (
        _grades(Grade((0, 1), "compatible"), Grade((1, 0), "incompatible")),
        (("grade-pair-repeated", "grade[1]"),),
    ),
    "grade-list": (
        _grades(Grade((0, 1), _BAD_GRADE)),
        (("value-not-in-list", "grade[0]"),),
    ),
    "no-conclusion": (
        dataclasses.replace(_PAGE, no_conclusion="over-cap"),
        (("no-conclusion-unknown", "no_conclusion"),),
    ),
    "selected-and-no-conclusion": (
        dataclasses.replace(_COUNT, no_conclusion=vo.NO_CONCLUSION_RELATION_UNKNOWN),
        (("no-conclusion-with-selected", "no_conclusion"),),
    ),
    "grade-negative-second": (
        _grades(Grade((0, -1), "compatible")),
        (("grade-pair-invalid", "grade[0]"),),
    ),
    "reason-no-match": (
        _with(_COUNT, 1, reason=vo.NO_CLAIM_NO_MATCH),
        (("reason-not-naming", "candidate[1].reason"),),
    ),
    "reason-names-no-license": (
        _with(_COUNT, 1, reason=vo.NO_CLAIM_NAMES_NO_LICENSE),
        (("reason-not-naming", "candidate[1].reason"),),
    ),
    "kind": (
        dataclasses.replace(_PAGE, kind="clash"),
        (("record-kind-wrong", "kind"),),
    ),
    "schema": (
        dataclasses.replace(_PAGE, schema="conflict/1"),
        (("record-schema-wrong", "schema"),),
    ),
    "rule-not-eligibility": (
        _with(_COUNT, 1, eligibility_rule=v.RULE_LATEST),
        (("rule-not-eligibility", "candidate[1].eligibility_rule"),),
    ),
    # The shut-out rule is no rule of a claim, nor of a slot.
    "shut-out-rule-as-the-claims": (
        _with(_COUNT, 1, rule=_NC),
        (("rule-unknown", "candidate[1].rule"),),
    ),
    "shut-out-rule-of-a-slot": (
        dataclasses.replace(_COUNT, rules=((_FIELD, _NC),)),
        (("rule-unknown", "rule[0]"),),
    ),
    "no-value": (
        _with(_COUNT, 1, value=None),
        (("facet-missing", "candidate[1].value"),),
    ),
    "claim-of-another-field": (
        _with(_COUNT, 1, field="version"),
        (("candidate-field-differs", "candidate[1].field"),),
    ),
    "claim-with-an-element": (
        _with(_COUNT, 0, element="e"),
        (("candidate-names-element", "candidate[0].element"),),
    ),
    "claim-rule-of-a-change": (
        _with(_COUNT, 1, change=ChangeSteps(written="7 B")),
        (("written-form-only", "candidate[1].written"),),
    ),
    "claim-rule-of-an-agreeing-source": (
        _with(_COUNT, 1, agrees=(Agreeing(source=""),)),
        (("source-missing", "candidate[1].agrees[0].source"),),
    ),
    "not-measured": (
        _with(_COUNT, 0, basis="not-measured", value=None),
        (
            ("reason-missing", "candidate[0].reason"),
            ("facet-missing", "candidate[0].value"),
        ),
    ),
    "reason-not-no-claim": (
        _with(_COUNT, 1, reason=vo.NO_CONCLUSION_DIFFERS),
        (("reason-not-naming", "candidate[1].reason"),),
    ),
    "rule-selected": (
        _with(_COUNT, 0, eligibility_rule=_NC),
        (("why-not-passed-over", "candidate[0].status"),),
    ),
    "reason-selected": (
        _with(_COUNT, 0, reason=_NEAR),
        (("why-not-passed-over", "candidate[0].status"),),
    ),
    "eligibility-rule-and-reason": (
        _with(_COUNT, 1, eligibility_rule=_NC, reason=_NEAR),
        (("eligibility-rule-and-reason", "candidate[1]"),),
    ),
}


def test_good_records_break_no_rule() -> None:
    """The record of conflict.md, a selection with a passed-over other
    party, and an other-party licence with no slot pass."""
    hub = changed(_HUB, field="license")
    licence = dataclasses.replace(_PAGE, candidates=(_MIT, _APACHE, hub))
    assert not conflict_problems(_PAGE)
    assert not conflict_problems(_COUNT)
    assert not conflict_problems(dataclasses.replace(_COUNT, element="e"))
    assert not conflict_problems(licence)
    # A passed-over candidate with its eligibility rule, or its no-claim
    # reason; each beside the claim's own rule, which any status may have.
    own = v.CONCLUSION_VARIANT_DEFAULT
    for rule in (None, own):
        assert not conflict_problems(_with(_COUNT, 0, rule=rule))
        assert not conflict_problems(_with(_COUNT, 1, rule=rule, eligibility_rule=_NC))
        assert not conflict_problems(_with(_COUNT, 1, rule=rule, reason=_NEAR))
    # A pair named in the other order names the same two candidates.
    assert not conflict_problems(_grades(Grade((1, 0), "compatible")))


@pytest.mark.parametrize("reason", vo.NAMING_NO_CLAIM_REASONS, ids=str)
def test_a_passed_over_candidate_takes_a_reason_that_names_a_licence(
    reason: str,
) -> None:
    """R15: each reason of a source that names a licence is allowed."""
    assert not conflict_problems(_with(_COUNT, 1, reason=reason))


def test_a_concluded_value_and_passed_over_names_break_no_rule() -> None:
    """A selected concluded licence beside the licences a source named
    without declaring them, with no ``no_conclusion`` (ruled 2026-12-08)."""
    named = candidate(
        "license",
        "passed-over",
        value="GPL-2.0-or-later",
        asserter="sbom-tool",
        basis="detected",
        method="matched",
        technique="license-text",
        tool=_TOOL,
        source=_LICENSE,
        reason=_NEAR,
    )
    concluded = candidate(
        "license",
        "selected",
        value="GPL-2.0-only",
        slot=_CONC,
        asserter="sbom-tool",
        basis="inferred",
        method="synthesized",
    )
    record = ConflictRecord(
        field="license",
        candidates=(changed(_MIT, value="GPL-2.0"), named, concluded),
        rules=((_CONC, v.CONCLUSION_VARIANT_DEFAULT),),
    )
    assert not conflict_problems(record)


@pytest.mark.parametrize(
    "reason",
    [
        vo.NO_CLAIM_SEVERAL_TEXTS,
        vo.NO_CONCLUSION_DIFFERS,
        vo.NO_CONCLUSION_NO_STATEMENT,
    ],
    ids=["no-claim", "own", "own-first"],
)
def test_no_conclusion_takes_a_no_claim_or_its_own_reason(reason: str) -> None:
    """R15: the key holds a source's no-claim reason or a conclusion's own."""
    assert not conflict_problems(dataclasses.replace(_PAGE, no_conclusion=reason))
    assert reason in vo.NO_CONCLUSION_REASONS


def test_licence_slot_is_checked_for_a_licence_with_a_slot_only() -> None:
    """R14 needs a licence field and a slot: each condition alone."""
    other = _with(_PAGE, 0, asserter="other-party")
    # Another field: R14 is silent, and the slot is then no slot of it.
    renamed = tuple(changed(found, field="x") for found in other.candidates)
    of_x = dataclasses.replace(other, field="x", candidates=renamed)
    assert found_in(conflict_problems(of_x)) == (
        ("slot-not-of-field", "candidate[0].slot"),
        ("slot-not-of-field", "candidate[1].slot"),
    )
    no_slot = _with(other, 0, slot=None, status="passed-over")
    assert not conflict_problems(no_slot)


@pytest.mark.parametrize(
    ("record", "expected"), BAD_RECORDS.values(), ids=BAD_RECORDS.keys()
)
def test_bad_records_break_their_rule(
    record: ConflictRecord, expected: tuple[tuple[str, str], ...]
) -> None:
    """Each case breaks exactly the rules it names, at the place named."""
    assert found_in(conflict_problems(record)) == expected


def test_two_files_a_bar_apart_are_two_candidates() -> None:
    """``a|b.py`` and ``a/b.py``, one value: two candidates, not one
    repeated (a ``|`` is kept in the record)."""
    record = dataclasses.replace(
        _COUNT,
        candidates=(
            _SUM,
            changed(_HUB, source=dataclasses.replace(_LICENSE, label="a|b")),
            changed(_HUB, source=dataclasses.replace(_LICENSE, label="a/b")),
        ),
    )
    assert not found_in(conflict_problems(record))


def test_repeats_are_named_by_their_second_place_in_slot_order() -> None:
    """R15: a repeated ``selected`` slot or rule slot is at its second
    place; several are in the order of their slots."""
    picked = changed(_APACHE, status="selected", slot=_CONC)
    picked = changed(picked, asserter="sbom-tool", basis="detected")
    other = changed(_SUM, slot=_DECL)
    rules = ((_DECL, "latest"), (_CONC, "latest"), (_CONC, "latest"), (_DECL, "latest"))
    record = dataclasses.replace(
        _COUNT,
        candidates=(other, picked, _HUB, picked, other),
        rules=rules,
    )
    found = found_in(conflict_problems(dataclasses.replace(record, field="license")))
    kept = ("selected-repeated", "rule-repeated")
    assert [item for item in found if item[0] in kept] == [
        ("selected-repeated", "candidate[3].slot"),
        ("selected-repeated", "candidate[4].slot"),
        ("rule-repeated", "rule[2]"),
        ("rule-repeated", "rule[3]"),
    ]


class _Counted(tuple[Any, ...]):
    """A tuple that counts how often it is read from its start."""

    reads = 0

    def __iter__(self) -> Iterator[Any]:
        type(self).reads += 1
        return super().__iter__()


@pytest.mark.parametrize("fragment", [None, "f.json"])
def test_the_candidates_are_read_as_often_however_many(fragment: str | None) -> None:
    """Not once for each: a merge of many took a time that grew with the
    square of their number."""
    reads = []
    for size in (2, 40):
        held = [changed(_HUB, value=str(index)) for index in range(size)]
        held[-1] = dataclasses.replace(held[-1], fragment=fragment)
        record = dataclasses.replace(_COUNT, candidates=_Counted(held))
        _Counted.reads = 0
        conflict_problems(record)
        reads.append(_Counted.reads)
    assert reads[0] == reads[1] > 0


def test_the_slot_words_are_pitloom_s_own_and_spelt_as_keys() -> None:
    """Step 8, Q2 g: no SPDX name; a word that is a key elsewhere keeps
    its key spelling as a value."""
    assert (_DECL, _CONC) == ("license_declared", "license_concluded")


def test_a_slot_is_checked_against_the_field_only_when_given() -> None:
    """A slot of another field needs a field that is no licence and a
    slot: each condition alone breaks nothing new."""
    assert not conflict_problems(_COUNT)  # the slot is the field name
    licence = _with(_PAGE, 0, slot="version")  # a licence: R14 names it
    assert found_in(conflict_problems(licence)) == (
        ("coexisting-wrong-slot", "candidate[0].slot"),
        ("licence-slot-wrong", "candidate[0].slot"),
    )
    # No slot: the slot is missing, and is not also another field's.
    assert found_in(conflict_problems(_with(_COUNT, 0, slot=None))) == (
        ("slot-missing", "candidate[0].slot"),
    )


def test_a_rule_names_a_slot_of_its_field() -> None:
    """A licence takes a rule for each of its two slots, another field
    one for itself."""
    both = ((_CONC, "stated-tie"), (_DECL, "source-order"))
    assert not conflict_problems(dataclasses.replace(_PAGE, rules=both))
    own = dataclasses.replace(_PAGE, rules=(("license", "source-order"),))
    assert found_in(conflict_problems(own)) == (("rule-slot-not-of-field", "rule[0]"),)
