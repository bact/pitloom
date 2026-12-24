# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The class written beside every reason (``reason_class``,
``Reason-Class``): derived by the printers, checked by the readers."""

from __future__ import annotations

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim import conflict as cf
from pitloom.core.claim.text_edit import contained_claim_text, cut_claim_text
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it loads a script by its path

_SOURCE = cm.SourceRef(label="a", kind="artifact-content")
_HEAD = "Source: a | Kind: artifact-content"


def _claim(reason: str) -> cm.Claim:
    return cm.Claim(field="x", source=_SOURCE, basis="not-measured", reason=reason)


def _codes(problems: tuple[cm.ClaimProblem, ...]) -> list[str]:
    return [found.code for found in problems]


def test_a_claim_is_written_with_the_class_of_its_reason() -> None:
    claim = _claim("over-hub-fetch-limit")
    text = cm.claim_string(claim)
    assert text.endswith("| Reason: over-hub-fetch-limit | Reason-Class: limit"), text
    record = cm.claim_record(claim)
    assert record["reason_class"] == "limit" and "reason-class" not in record
    for parsed in (
        cm.parse_claim_string(text, field="x"),
        cm.parse_claim_record(record, field="x"),
    ):
        assert not parsed.problems and parsed.claim == claim


def test_a_source_outcome_is_written_with_its_class_before_the_note() -> None:
    outcome = cm.SourceOutcome(
        source=_SOURCE, outcome="inconclusive", reason="no-match", note="n"
    )
    text = cm.outcome_string(outcome)
    assert text == (
        f"{_HEAD} | Outcome: inconclusive | Reason: no-match"
        " | Reason-Class: inconclusive | Note: n"
    )
    parsed = cm.parse_outcome_string(text)
    assert not parsed.problems and parsed.outcome == outcome


@pytest.mark.parametrize(
    ("tail", "code"),
    [
        ("Reason: no-reader", "reason-class-missing"),
        ("Reason: no-reader | Reason-Class: fault", "reason-class-wrong"),
        ("Reason-Class: unable", "reason-class-without-reason"),
        # A reason this version does not know is not checked.
        ("Reason: later-word", None),
        ("Reason: later-word | Reason-Class: later-class", None),
    ],
    ids=["missing", "wrong", "no-reason", "unknown", "unknown-with-class"],
)
def test_the_readers_check_the_class(tail: str, code: str | None) -> None:
    expected = [] if code is None else [code]
    claim = f"{_HEAD} | Basis: not-measured | {tail}"
    assert _codes(cm.parse_claim_string(claim, field="x").problems) == expected
    record = {
        "source": "a",
        "kind": "artifact-content",
        "basis": "not-measured",
        **{
            key.lower().replace("-", "_"): value
            for key, value in (part.split(": ") for part in tail.split(" | "))
        },
    }
    assert _codes(cm.parse_claim_record(record, field="x").problems) == expected
    outcome = f"{_HEAD} | Outcome: failed | {tail}"
    assert _codes(cm.parse_outcome_string(outcome).problems) == expected
    # The published schemas say the same.
    assert cs.meets(cs.OUTCOME, outcome) is (code is None)
    statement = {**record, "asserter": "sbom-tool", "technique": "file-stat"}
    statement["method"] = "derived"
    assert cs.meets(cs.FIELDS, statement, "claim") is (code is None)


def _record(reason: str | None, no_conclusion: str) -> cm.ConflictRecord:
    base = cm.Claim(
        field="name", source=_SOURCE, asserter="originator", basis="declared", value="v"
    )
    other = cm.Claim(
        field="name",
        source=_SOURCE,
        asserter="originator",
        basis="declared",
        value="w",
        reason=reason,
    )
    return cm.ConflictRecord(
        field="name",
        candidates=(
            cm.Candidate(claim=base, status="passed-over"),
            cm.Candidate(claim=other, status="passed-over"),
        ),
        no_conclusion=no_conclusion,
    )


@pytest.mark.parametrize(
    ("no_conclusion", "expected"),
    [("several-texts", "inconclusive"), ("statement-blocks", None)],
    ids=["no-claim-reason", "conclusion-value"],
)
def test_a_conflict_record_writes_and_checks_the_classes(
    no_conclusion: str, expected: str | None
) -> None:
    record = _record("near-miss", no_conclusion)
    statement = cf.conflict_statement(record)
    assert statement.get("reason_class") == expected
    candidates = statement["candidate"]
    assert isinstance(candidates, list)
    assert candidates[1]["reason_class"] == "inconclusive"
    assert not any(
        found.code.startswith("reason-class")
        for found in cf.parse_conflict_statement(statement).problems
    )
    wrong = dict(statement)
    if expected is None:
        wrong["reason_class"] = "inconclusive"
        code = "reason-class-without-reason"
    else:
        del wrong["reason_class"]
        code = "reason-class-missing"
    parsed = cf.parse_conflict_statement(wrong)
    assert _codes(parsed.problems) == [code]
    # The class alone costs nothing: the record is read.
    assert parsed.record == cf.parse_conflict_statement(statement).record
    assert parsed.usable_record is None


def test_an_edit_of_a_claim_text_keeps_the_class_in_place() -> None:
    text = cm.ClaimText(cm.claim_string(_claim("lfs-pointer")))
    cut = cut_claim_text(text)
    assert cut == f"{text} | Change: cut"
    held = contained_claim_text(cut, "a", "c.whl")
    assert not cm.parse_claim_string(held, field="x").problems
    assert "| Reason: lfs-pointer | Reason-Class: reference |" in held
