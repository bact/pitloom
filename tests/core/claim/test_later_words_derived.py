# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a later word forgives and no more: each problem that follows from
one, by key, and the faults that stand beside one.

See also: ``tests/core/claim/test_later_words.py``.
"""

from __future__ import annotations

from typing import Any

import pytest

from pitloom.assemble.spdx3._run_record_check import run_record_is_valid
from pitloom.core import claim as cm
from pitloom.core.claim.conflict import parse_conflict_statement
from pitloom.core.claim.later_words import (
    LaterWord,
    claim_record_words,
    conflict_words,
    later_outcome,
)
from tests.core.claim.test_later_words import (
    _DEFAULT,
    _LATER,
    _PASSED,
    _SELECTED,
    _statement,
)

pytestmark = [pytest.mark.platform, pytest.mark.handed_in_bad_data]

_AUTHOR = {**_PASSED, "asserter": "sbom-author"}
_TOOL = {**_PASSED, "asserter": "sbom-tool", "basis": "measured"}
_LICENCE = {**_SELECTED, "slot": "license_declared"}


def _listed(*candidates: dict[str, Any], rule: str) -> dict[str, Any]:
    """A record of a field that holds a list."""
    stated = [{**c, "slot": "base_model"} if "slot" in c else c for c in candidates]
    return {
        **_statement(*stated),
        "field": "base_model",
        "rule": {"base_model": rule},
    }


_BOTH = (
    {**_SELECTED, "status": "coexisting"},
    {**_PASSED, "status": "coexisting", "slot": "base_model"},
)


@pytest.mark.parametrize(
    ("code", "statement"),
    [
        (
            "licence-slot-wrong",
            {
                **_statement({**_LICENCE, "asserter": _LATER}, _PASSED),
                "field": "license",
                "rule": {"license_declared": "source-order"},
            },
        ),
        (
            "technique-without-method",
            _statement(
                _SELECTED, {**_AUTHOR, "method": _LATER, "technique": "content-hash"}
            ),
        ),
        (
            "technique-wrong-class",
            _statement(
                _SELECTED, {**_PASSED, "method": _LATER, "technique": "content-hash"}
            ),
        ),
        (
            "tool-declared",
            _statement(_SELECTED, {**_TOOL, "basis": "declared", "method": _LATER}),
        ),
        (
            "reference-not-matched",
            _statement(_SELECTED, {**_PASSED, "method": _LATER, "reference": "r"}),
        ),
        ("kind-missing", _statement(_SELECTED, {**_PASSED, "kind": _LATER})),
        (
            "asserter-not-tool",
            _statement(_SELECTED, {**_PASSED, "kind": _LATER, "method": "synthesized"}),
        ),
        (
            "written-form-only",
            _statement(_SELECTED, {**_PASSED, "change": [_LATER], "written": "w"}),
        ),
        (
            "technique-unregistered",
            _statement(_SELECTED, {**_PASSED, "method": "parsed", "technique": _LATER}),
        ),
        ("reason-not-naming", _statement(_SELECTED, {**_PASSED, "reason": _LATER})),
        (
            "rule-unknown",
            {**_statement(_SELECTED, _PASSED), "rule": {"version": _LATER}},
        ),
        ("coexisting-rule-wrong", _listed(*_BOTH, rule=_LATER)),
        (
            "rule-not-eligibility",
            _statement(_SELECTED, {**_PASSED, "eligibility_rule": _LATER}),
        ),
        ("slot-missing", _statement(_SELECTED, {**_PASSED, "status": _LATER})),
        (
            "why-not-passed-over",
            _statement(
                _SELECTED,
                {
                    **_PASSED,
                    "status": _LATER,
                    "slot": "version",
                    "eligibility_rule": "not-comparable",
                },
            ),
        ),
        (
            "coexisting-rule-wrong",
            _listed(
                _BOTH[0],
                _BOTH[1],
                {**_PASSED, "value": "3", "status": _LATER, "slot": "base_model"},
                rule="source-order",
            ),
        ),
        (
            "no-conclusion-unknown",
            {
                **_statement(_PASSED, {**_PASSED, "value": "3"}),
                "rule": {"version": "no-rule"},
                "no_conclusion": _LATER,
            },
        ),
    ],
)
def test_a_problem_that_follows_from_a_later_word_is_forgiven(
    code: str, statement: dict[str, Any]
) -> None:
    read = parse_conflict_statement(statement)
    assert code in {p.code for p in read.problems}
    assert read.usable_record is not None, read.problems


def _run(**changed: Any) -> dict[str, Any]:
    record = {**_DEFAULT, "applies_to": ["file"], **changed}
    return {
        "schema": cm.RUN_SCHEMA,
        "kind": "run",
        "setting": {},
        "scope": {},
        "default": {"verified_using": record},
    }


@pytest.mark.parametrize(
    "changed",
    [
        # reason-not-allowed follows from the basis, reason-unknown from the
        # reason.
        {"basis": _LATER, "reason": "reader-not-run"},
        {"basis": "not-measured", "reason": _LATER},
    ],
    ids=["reason-not-allowed", "reason-unknown"],
)
def test_a_default_is_forgiven_what_follows_from_its_later_word(
    changed: dict[str, str],
) -> None:
    assert run_record_is_valid(_run(**changed))


def test_an_outcome_is_forgiven_the_reason_of_a_later_word() -> None:
    text = f"Source: m | Kind: card | Outcome: refused | Reason: {_LATER}"
    assert not later_outcome(text)


@pytest.mark.parametrize(
    "statement",
    [
        # A word is its own candidate's.
        _statement(
            _SELECTED,
            {**_PASSED, "basis": _LATER},
            {**_PASSED, "value": "3", "basis": "Known"},
        ),
        # And only of the whole record when the rule hangs on it.
        {
            **_listed(*_BOTH, rule="source-order"),
            "candidate": [
                {**_BOTH[0], "slot": "base_model", "basis": _LATER},
                _BOTH[1],
            ],
        },
        # No kind gives an other-party a licence slot, a later one neither.
        {
            **_statement(
                {**_LICENCE, "asserter": "other-party", "kind": _LATER}, _PASSED
            ),
            "field": "license",
            "rule": {"license_declared": "source-order"},
        },
        _statement(_SELECTED, {**_PASSED, "change": [_LATER, "Not Kebab"]}),
        _statement(_SELECTED, {**_PASSED, "change": [_LATER, _LATER]}),
    ],
    ids=["other-candidate", "record-wide", "licence-slot", "bad-change", "twice"],
)
def test_a_fault_beside_a_later_word_stands(statement: dict[str, Any]) -> None:
    assert parse_conflict_statement(statement).usable_record is None


@pytest.mark.parametrize(
    "changed",
    [
        {"technique": _LATER, "basis": "Bad Word"},
        {"applies_to": ["model", "file", _LATER]},
        {"applies_to": ["file", _LATER, _LATER]},
        {"applies_to": ["file", {}]},
    ],
    ids=["other-key", "unsorted", "duplicate", "non-string"],
)
def test_a_default_with_a_fault_beside_a_later_word_is_malformed(
    changed: dict[str, Any],
) -> None:
    assert not run_record_is_valid(_run(**changed))


def test_a_change_list_of_another_shape_holds_no_word() -> None:
    assert not claim_record_words({"change": [_LATER, {}]})


def test_a_rule_is_placed_by_the_order_of_its_slot() -> None:
    statement = {"rule": {"b": "source-order", "a": _LATER}}
    assert conflict_words(statement) == [LaterWord("rule[0]", "rule", _LATER)]


@pytest.mark.parametrize(
    ("source", "code"),
    [
        ("Source: m | Kind: card | Listed: m", "listed-same-as-source"),
        ("Source: m", "kind-missing"),
    ],
)
def test_an_unknown_outcome_keeps_the_rules_of_its_source(
    source: str, code: str
) -> None:
    assert code in {p.code for p in later_outcome(f"{source} | Outcome: {_LATER}")}


def test_a_later_grade_is_kept() -> None:
    statement = {
        **_statement(_SELECTED, _PASSED),
        "grade": [{"grade": _LATER, "pair": [0, 1]}],
    }
    record = parse_conflict_statement(statement).usable_record
    assert record is not None
    assert [(g.pair, g.grade) for g in record.grades] == [((0, 1), _LATER)]
