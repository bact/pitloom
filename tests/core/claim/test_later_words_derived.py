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
_MATCHED = {**_PASSED, "method": "matched", "tool": "t", "technique": _LATER}
_NO_SOURCE = {k: v for k, v in _TOOL.items() if k not in ("kind", "source")}


def _licence(candidate: dict[str, Any]) -> dict[str, Any]:
    """A record of a licence, *candidate* first."""
    return {
        **_statement(candidate, _PASSED),
        "field": "license",
        "rule": {"license_declared": "source-order"},
    }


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
            _licence({**_LICENCE, "asserter": _LATER}),
        ),
        (
            "technique-without-method",
            _statement(
                _SELECTED, {**_PASSED, "asserter": _LATER, "technique": "stated-count"}
            ),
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


@pytest.mark.parametrize(
    "statement",
    [
        # Of an SBOM author, the kind decides whether it may be declared.
        _licence({**_LICENCE, "asserter": "sbom-author", "kind": _LATER}),
        # The technique decides whether a match is the originator's.
        _statement(_SELECTED, _MATCHED),
        # A method or technique of the tool's own decides on the source.
        _statement(_SELECTED, {**_NO_SOURCE, "method": "derived", "technique": _LATER}),
        _statement(
            _SELECTED,
            {**_NO_SOURCE, "asserter": _LATER, "method": "synthesized"},
        ),
        _statement(
            _SELECTED,
            {
                **_NO_SOURCE,
                "asserter": _LATER,
                "method": "derived",
                "technique": "merkle-root",
            },
        ),
    ],
    ids=[
        "licence-slot-of-kind",
        "asserter-of-technique",
        "source-of-technique",
        "source-of-asserter",
        "source-of-asserter-root",
    ],
)
def test_what_a_later_word_and_the_other_facets_decide_is_forgiven(
    statement: dict[str, Any],
) -> None:
    read = parse_conflict_statement(statement)
    assert read.unknown
    assert read.usable_record is not None, read.problems


@pytest.mark.parametrize(
    "statement",
    [
        # Known words in place of the later one: a fault as before.
        _licence({**_LICENCE, "asserter": "sbom-author"}),
        _licence({**_LICENCE, "asserter": "sbom-author", "kind": _LATER, "slot": "x"}),
        _licence({**_LICENCE, "asserter": "ai-agent", "kind": _LATER}),
        _statement(_SELECTED, {**_MATCHED, "technique": "content-type"}),
        # No technique leaves these the asserter's.
        _statement(_SELECTED, {**_MATCHED, "asserter": "other-party"}),
        _statement(_SELECTED, {**_MATCHED, "kind": "linked-document"}),
        _statement(_SELECTED, {**_MATCHED, "method": "derived"}),
        _statement(
            _SELECTED, {**_NO_SOURCE, "method": "derived", "technique": "content-hash"}
        ),
        _statement(_SELECTED, {**_NO_SOURCE, "asserter": _LATER, "method": "parsed"}),
        _statement(
            _SELECTED,
            {
                **_NO_SOURCE,
                "asserter": "originator",
                "basis": "declared",
                "technique": _LATER,
            },
        ),
    ],
    ids=[
        "author-of-known-kind",
        "no-such-slot",
        "agent",
        "known-technique",
        "other-party",
        "linked-document",
        "derived",
        "known-no-source",
        "later-asserter-parsed",
        "originator-no-source",
    ],
)
def test_what_no_later_word_decides_stands(statement: dict[str, Any]) -> None:
    assert parse_conflict_statement(statement).usable_record is None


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
        # asserter-not-tool, of an originator's match by a later technique.
        {
            "asserter": "originator",
            "basis": "declared",
            "method": "matched",
            "technique": _LATER,
            "tool": "t",
        },
    ],
    ids=["reason-not-allowed", "reason-unknown", "asserter-not-tool"],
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
