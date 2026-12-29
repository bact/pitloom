# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for what the parser of a conflict statement refuses: each case
asserts the exact problem codes and their places, and that no record is
given.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._conflict_json`,
``test_conflict_json.py`` (the printer and the round trip).
"""

from __future__ import annotations

import copy
import dataclasses
from typing import Any

import pytest

from pitloom.core.claim import _vocab as v
from pitloom.core.claim._conflict_json import (
    conflict_statement,
    parse_conflict_statement,
)
from pitloom.core.claim._problems import ClaimProblem
from tests.core.claim.test_conflict_json import PAGE, VERSION

_GONE = object()
_RULES = ((v.LICENSE_CONCLUDED_SLOT, "stated-tie"),)


def _good() -> dict[str, Any]:
    """A statement with every key, read whole."""
    record = dataclasses.replace(PAGE, rules=_RULES, no_conclusion="differs")
    return copy.deepcopy(conflict_statement(record))


def _with(*path: Any, to: Any = _GONE) -> dict[str, Any]:
    """:func:`_good` with the value at *path* set *to*, or taken away."""
    statement = _good()
    at: Any = statement
    for step in path[:-1]:
        at = at[step]
    if to is _GONE:
        del at[path[-1]]
    else:
        at[path[-1]] = to
    return statement


def _found(problems: tuple[ClaimProblem, ...]) -> list[tuple[str, str]]:
    return [(item.code, item.place) for item in problems]


_C0, _G0 = ("candidate", 0), ("grade", 0)
#: Each statement the parser refuses, with its problems.
BAD_CONFLICT_STATEMENTS: dict[str, tuple[object, list[tuple[str, str]]]] = {
    "not-an-object": ([v.CONFLICT_SCHEMA], [("statement-schema-wrong", "")]),
    "another-version": (
        _with("schema", to=v.SCHEMA_BASE + "conflict/2"),
        [("statement-schema-wrong", "")],
    ),
    "of-0.25.2": (
        _with("schema", to="https://pitloom.dev/provenance/conflict/1"),
        [("statement-schema-wrong", "")],
    ),
    "no-schema": (_with("schema"), [("statement-schema-wrong", "")]),
    "plural-key": (_with("candidates", to=[]), [("statement-key-unknown", "")]),
    "kind": (_with("kind", to="fields"), [("statement-kind-wrong", "kind")]),
    "no-kind": (_with("kind"), [("statement-kind-wrong", "kind")]),
    "no-field": (_with("field"), [("key-missing", "field")]),
    "field-null": (_with("field", to=None), [("value-not-string", "field")]),
    "no-candidate": (_with("candidate"), [("key-missing", "candidate")]),
    "candidate-map": (_with("candidate", to={}), [("list-not-array", "candidate")]),
    "candidate-empty": (_with("candidate", to=[]), [("list-empty", "candidate")]),
    "candidate-text": (_with(*_C0, to="MIT"), [("entry-not-object", "candidate[0]")]),
    "no-status": (_with(*_C0, "status"), [("key-missing", "candidate[0].status")]),
    "status-null": (
        _with(*_C0, "status", to=None),
        [("value-not-string", "candidate[0].status")],
    ),
    "status-word": (
        _with(*_C0, "status", to="Won"),
        [("value-not-in-list", "candidate[0].status")],
    ),
    "no-value": (_with(*_C0, "value"), [("key-missing", "candidate[0].value")]),
    "value-number": (
        _with(*_C0, "value", to=1),
        [("value-not-string", "candidate[0].value")],
    ),
    "slot-null": (
        _with(*_C0, "slot", to=None),
        [("value-not-string", "candidate[0].slot")],
    ),
    "ref-list": (_with(*_C0, "ref", to=[]), [("value-not-string", "candidate[0].ref")]),
    "value-type-number": (
        _with(*_C0, "value_type", to=1),
        [("value-not-string", "candidate[0].value_type")],
    ),
    "fragment-null": (
        _with(*_C0, "fragment", to=None),
        [("value-not-string", "candidate[0].fragment")],
    ),
    "basis-word": (
        _with(*_C0, "basis", to="Known"),
        [("value-not-in-list", "candidate[0].basis")],
    ),
    "nested-source": (
        _with(*_C0, "source", to={"label": "pyproject.toml"}),
        [
            ("value-not-string", "candidate[0].source"),
            ("no-source", "candidate[0].kind"),
            ("no-source", "candidate[0].location"),
        ],
    ),
    "old-key": (
        _with(*_C0, "role", to="declared"),
        [("unknown-key", "candidate[0].key[4]")],
    ),
    "kebab-key": (
        _with(*_C0, "value-type", to="version"),
        [("unknown-key", "candidate[0].key[6]")],
    ),
    "eligibility-rule-null": (
        _with(*_C0, "eligibility_rule", to=None),
        [("value-not-string", "candidate[0].eligibility_rule")],
    ),
    "claim-list-text": (
        _with(*_C0, "agrees", to="p"),
        [("list-not-array", "candidate[0].agrees")],
    ),
    "rule-list": (_with("rule", to=[]), [("map-not-object", "rule")]),
    "rule-empty": (_with("rule", to={}), [("map-empty", "rule")]),
    "rule-key": (_with("rule", to={1: "latest"}), [("key-not-string", "rule")]),
    "rule-value": (
        _with("rule", to={"zz": None, 1: "x", "a": "latest", "b": None}),
        [
            ("key-not-string", "rule"),
            ("value-not-string", "rule[1]"),
            ("value-not-string", "rule[2]"),
        ],
    ),
    "status-and-own-keys": (
        _with(*_C0, to={"status": 5, "value": "x", "slot": 5, "ref": 1}),
        [("value-not-string", "candidate[0].status")],
    ),
    "grade-map": (_with("grade", to={}), [("list-not-array", "grade")]),
    "grade-empty": (_with("grade", to=[]), [("list-empty", "grade")]),
    "grade-text": (_with(*_G0, to="compatible"), [("entry-not-object", "grade[0]")]),
    "grade-key": (_with(*_G0, "value", to="x"), [("unknown-key", "grade[0]")]),
    "no-grade-word": (_with(*_G0, "grade"), [("key-missing", "grade[0].grade")]),
    "grade-word": (
        _with(*_G0, "grade", to="may_be"),
        [("value-not-in-list", "grade[0].grade")],
    ),
    "no-pair": (_with(*_G0, "pair"), [("pair-not-places", "grade[0].pair")]),
    "pair-text": (_with(*_G0, "pair", to="01"), [("pair-not-places", "grade[0].pair")]),
    "pair-of-three": (
        _with(*_G0, "pair", to=[0, 1, 1]),
        [("pair-not-places", "grade[0].pair")],
    ),
    "pair-first-text": (
        _with(*_G0, "pair", to=["0", 1]),
        [("pair-not-places", "grade[0].pair")],
    ),
    "pair-second-float": (
        _with(*_G0, "pair", to=[0, 1.0]),
        [("pair-not-places", "grade[0].pair")],
    ),
    "pair-true": (
        _with(*_G0, "pair", to=[False, True]),
        [("pair-not-places", "grade[0].pair")],
    ),
    "pair-and-word": (
        _with(*_G0, to={"pair": [0], "grade": "maybe"}),
        [("value-not-in-list", "grade[0].grade"), ("pair-not-places", "grade[0].pair")],
    ),
    "no-conclusion-null": (
        _with("no_conclusion", to=None),
        [("value-not-string", "no_conclusion")],
    ),
    "several": (
        {**_with(*_C0, "status"), "kind": "x", "rule": {}},
        [
            ("statement-kind-wrong", "kind"),
            ("key-missing", "candidate[0].status"),
            ("map-empty", "rule"),
        ],
    ),
}


def test_the_statement_the_cases_change_is_read_whole() -> None:
    """Guard against a vacuous refusal: unchanged, it gives its record."""
    parsed = parse_conflict_statement(_good())
    assert parsed.usable_record is not None
    assert parsed.usable_record is parsed.record
    assert not parsed.problems
    assert conflict_statement(parsed.usable_record) == _good()


@pytest.mark.parametrize("name", sorted(BAD_CONFLICT_STATEMENTS))
def test_a_bad_statement_gives_its_problems_and_no_record(name: str) -> None:
    statement, expected = BAD_CONFLICT_STATEMENTS[name]
    assert repr(statement) != repr(_good())
    parsed = parse_conflict_statement(statement)
    assert _found(parsed.problems) == expected
    assert parsed.record is None
    assert parsed.usable_record is None


def test_a_statement_read_whole_that_breaks_a_rule_has_its_record_and_problem() -> None:
    """The rules of a record are checked on what was read: a reader takes
    a record only when there is no problem."""
    one = _with("candidate", to=_good()["candidate"][:1])
    del one["grade"]
    parsed = parse_conflict_statement(one)
    assert _found(parsed.problems) == [("candidates-too-few", "candidate")]
    assert parsed.record is not None
    assert len(parsed.record.candidates) == 1
    assert parsed.usable_record is None  # read whole, and not to be used
    turned = _with(*_G0, "pair", to=[0, 2])
    assert _found(parse_conflict_statement(turned).problems) == [
        ("grade-pair-invalid", "grade[0]")
    ]


def test_a_candidate_that_cannot_be_read_moves_no_other() -> None:
    """The places of ``grade`` count the candidates: with one unreadable
    there is no record, not a shorter one."""
    statement = copy.deepcopy(conflict_statement(VERSION))
    del statement["candidate"][0]["value"]  # type: ignore[index]
    parsed = parse_conflict_statement(statement)
    assert parsed.record is None
    assert _found(parsed.problems) == [("key-missing", "candidate[0].value")]
