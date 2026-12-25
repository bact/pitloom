# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the one problem record of the claim model: its codes and
rules, and that no check puts text of a value in a code or a place.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._problems`, ``test_check.py``,
``test_check_conflict.py``, ``test_string_parse.py`` (the inputs reused
here).
"""

from __future__ import annotations

import dataclasses
import re
from typing import Any

import pytest

from pitloom.core.claim import _vocab as v
from pitloom.core.claim._check import (
    claim_problems,
    is_kebab_case,
    outcome_problems,
    vocabulary_problems,
)
from pitloom.core.claim._check_conflict import conflict_problems
from pitloom.core.claim._conflict_json import parse_conflict_statement
from pitloom.core.claim._fields import FIELDS_SCHEMA_V2, parse_fields_statement_v2
from pitloom.core.claim._problems import PROBLEM_CODES, ClaimProblem, problem
from pitloom.core.claim._records import (
    ChangeSteps,
    Claim,
    ConflictRecord,
    Grade,
    SourceOutcome,
    SourceRef,
)
from pitloom.core.claim._string import parse_claim_string
from tests._candidates import candidate
from tests.core.claim.test_check import BAD_CLAIMS
from tests.core.claim.test_check_conflict import BAD_RECORDS
from tests.core.claim.test_check_list_field import BAD_LIST_RECORDS
from tests.core.claim.test_conflict_json_parse import BAD_CONFLICT_STATEMENTS
from tests.core.claim.test_fields import BAD_STATEMENTS

_RULES = frozenset({*(f"R{n}" for n in range(1, 17)), "one-tool", "grammar"})
# A key path: "" or dotted keys, each with an optional index.
_PLACE = re.compile(r"(?:[a-z][a-z_-]*(?:\[\d+\])?)(?:\.[a-z][a-z_-]*(?:\[\d+\])?)*")
_MARK = "zqmarkerqz"
_PLACE_FIELD = "place"
_BAD_OUTCOMES = (
    SourceOutcome(source=SourceRef(label="s"), outcome="used", reason="over-cap"),
    SourceOutcome(source=SourceRef(label="s", kind="registry"), outcome="unavailable"),
    SourceOutcome(source=SourceRef(label="s", kind="registry"), outcome="failed"),
)
_BAD_VOCABULARIES = (
    {"a": ("Foo",)},
    {"a": ("x",), "b": ("x",)},
    {"a": ("tie",), "b": ("tie-break",)},
)
_BAD_STRINGS = (
    "",
    "Basis: declared|Note: x",
    "Basis: declared | free text",
    "Field: x",
    "Basis: declared | Basis: measured",
    "Basis: known",
    "Note: n | Location: l",
    "Resolution-101: b",
    "Reason: no-reader | Reason-Class: fault",
    "Reason-Class: fault",
    "Reason: no-reader",
)


def _every_bad_problem() -> list[ClaimProblem]:
    found: list[ClaimProblem] = []
    for base, changes, _ in BAD_CLAIMS.values():
        found += claim_problems(dataclasses.replace(base, **changes))
    for record, _ in (*BAD_RECORDS.values(), *BAD_LIST_RECORDS.values()):
        found += conflict_problems(record)
    for outcome in _BAD_OUTCOMES:
        found += outcome_problems(outcome)
    for vocabularies in _BAD_VOCABULARIES:
        found += vocabulary_problems(vocabularies)
    for text in _BAD_STRINGS:
        found += parse_claim_string(text, field="f").problems
    for statement in BAD_STATEMENTS.values():
        found += parse_fields_statement_v2(statement).problems
    for conflict, _ in BAD_CONFLICT_STATEMENTS.values():
        found += parse_conflict_statement(conflict).problems
    # A badly written class, which no statement above holds.
    found += parse_claim_string("Source: a | Reason-Class", field="f").problems
    return found


@pytest.mark.parametrize(("code", "rule"), PROBLEM_CODES.items(), ids=str)
def test_every_code_is_kebab_case_with_a_known_rule(code: str, rule: str) -> None:
    assert is_kebab_case(code)
    assert rule in _RULES


def test_the_problem_record_is_frozen_and_its_codes_read_only() -> None:
    found = problem("change-empty", "change")
    assert found == ClaimProblem("change-empty", "R13", "change")
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(found, _PLACE_FIELD, "")
    with pytest.raises(TypeError):
        PROBLEM_CODES["new-code"] = "R1"  # type: ignore[index]


def test_an_unknown_code_is_refused() -> None:
    with pytest.raises(KeyError):
        problem("not-a-code")


def test_the_bad_inputs_emit_every_code_and_registered_codes_only() -> None:
    """Each check emits only codes of :data:`PROBLEM_CODES`, with their
    rule and a key path as place; and every code is emitted by some bad
    input, so none is dead."""
    found = _every_bad_problem()
    for item in found:
        assert PROBLEM_CODES[item.code] == item.rule, item
        assert item.place == "" or _PLACE.fullmatch(item.place), item
    assert {item.code for item in found} == set(PROBLEM_CODES)


def _marked_claim() -> Claim:
    mark: Any = _MARK
    return Claim(
        field=_MARK,
        element=_MARK,
        source=SourceRef(label=_MARK, kind=mark, location=_MARK),
        asserter=mark,
        basis=mark,
        method=mark,
        technique=_MARK + "-X",
        rule=_MARK,
        reason=_MARK,
        value=_MARK,
        change=ChangeSteps(written=_MARK, kinds=(mark, mark)),
        tool=_MARK,
    )


def _marked_record() -> ConflictRecord:
    mark: Any = _MARK
    marked = candidate(
        v.LICENSE_FIELD,
        mark,
        value=_MARK,
        slot=_MARK,
        asserter=mark,
        basis=mark,
        technique=_MARK,
        rule=_MARK,
        reason=_MARK,
        eligibility_rule=_MARK,
    )
    return ConflictRecord(
        field=v.LICENSE_FIELD,
        candidates=(marked, dataclasses.replace(marked, status=v.SELECTED)),
        grades=(Grade((0, 0), mark),),
        rules=((_MARK, _MARK), (_MARK, _MARK)),
        no_conclusion=_MARK,
        kind=_MARK,
        schema=_MARK,
    )


def test_no_place_or_code_holds_text_of_the_value() -> None:
    """Values holding a marker in every key a check reads give problems,
    and the marker is in none of their codes or places."""
    mark: Any = _MARK
    outcome = SourceOutcome(source=SourceRef(label=_MARK), outcome=mark, reason=_MARK)
    text = " | ".join(
        [f"{key}: {_MARK}" for key in ("Asserter", "Basis", "Method", "Change")]
        + [f"{_MARK}: x", f"Kind: {_MARK}", f"Resolution-2: {_MARK}", _MARK]
    )
    found = [
        *claim_problems(_marked_claim()),
        *conflict_problems(_marked_record()),
        *outcome_problems(outcome),
        *vocabulary_problems({"a": (_MARK.upper(), _MARK), "b": (_MARK,)}),
        *parse_claim_string(text, field="f").problems,
        *parse_fields_statement_v2(
            {
                "schema": FIELDS_SCHEMA_V2,
                "kind": _MARK,
                "field": {
                    _MARK: {_MARK: _MARK, "basis": _MARK, "kind": _MARK},
                    "both": {},
                },
                "legacy": {_MARK: _MARK, "both": {}},
            }
        ).problems,
        *parse_conflict_statement(
            {
                "schema": v.CONFLICT_SCHEMA,
                "kind": _MARK,
                "field": _MARK,
                "candidate": [
                    {_MARK: _MARK, "status": _MARK, "value": 1, "package": _MARK},
                    _MARK,
                ],
                "rule": {_MARK: 1},
                "grade": [{_MARK: _MARK}, {"grade": _MARK, "pair": _MARK}],
                "no_conclusion": 1,
            }
        ).problems,
    ]
    assert len(found) >= 30
    for item in found:
        assert _MARK not in item.code.lower(), item
        assert _MARK not in item.place.lower(), item
