# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One statement written with and without the classes of its reasons is one
statement: what is looked past, and that no class is lost.

See also: ``tests/assemble/test_fragments_reason_class.py`` (the merge).
"""

from __future__ import annotations

import json

import pytest

from pitloom.assemble.spdx3._fragments_classless import (
    classed_statement,
    classless_line,
    classless_statement,
)
from pitloom.core import claim as cm
from pitloom.core.canonical_json import canonical_json

_OUTCOME = (
    "Source: {0} | Kind: artifact-content | Outcome: refused | "
    "Reason: reader-not-run | Reason-Class: policy"
)


def _records(*classed: bool) -> list[dict[str, str]]:
    return [
        {"source": f"{n}", "reason": "near-miss"}
        | ({"reason_class": "inconclusive"} if has else {})
        for n, has in enumerate(classed)
    ]


def _outcomes(*classed: bool) -> list[str]:
    whole = [_OUTCOME.format(n) for n in range(len(classed))]
    return [
        text if has else classless_line(text)
        for text, has in zip(whole, classed, strict=True)
    ]


def _fields(first: bool, second: bool, third: bool, fourth: bool) -> str:
    """A statement with a list of records and a list of outcome texts."""
    return canonical_json(
        {
            "field": {"version": _records(first, second)},
            "kind": "fields",
            "schema": cm.FIELDS_SCHEMA_V2,
            cm.SOURCE_OUTCOME_KEY: _outcomes(third, fourth),
        }
    )


def test_a_list_is_compared_item_by_item_less_each_class() -> None:
    bare = _fields(False, False, False, False)
    assert bare != _fields(True, True, True, True)
    assert json.loads(classless_statement(_fields(True, True, True, True))) == (
        json.loads(bare)
    )


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ((True, False, True, False), (False, True, False, True)),
        ((False, True, False, True), (True, False, True, False)),
        ((True, True, False, False), (False, False, True, True)),
    ],
)
def test_each_side_gives_the_classes_the_other_lacks(
    one: tuple[bool, bool, bool, bool], other: tuple[bool, bool, bool, bool]
) -> None:
    assert classed_statement(_fields(*one), _fields(*other)) == _fields(
        True, True, True, True
    )


def test_a_statement_that_has_every_class_is_kept_as_it_is_written() -> None:
    whole = json.dumps(json.loads(_fields(True, True, True, True)), indent=1)
    bare = _fields(False, False, False, False)
    assert classed_statement(bare, whole) == whole
    assert classed_statement(whole, bare) == whole


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "[1]",
        '"text"',
        '{"schema": "https://example.org/other", "reason": "near-miss"}',
        '{"schema": 2}',
        "{}",
    ],
    ids=["not-json", "list", "string", "other-schema", "number-schema", "no-schema"],
)
def test_what_is_not_a_statement_of_claims_is_not_touched(text: str) -> None:
    ours = _fields(True, True, True, True)
    assert classless_statement(text) == text
    assert classed_statement(text, ours) is None
    assert classed_statement(ours, text) is None


@pytest.mark.parametrize(
    "changed",
    [
        ('"near-miss"', '"not-found"'),
        ('"inconclusive"', '"fault"'),
        ('"version"', '"name"'),
    ],
    ids=["reason", "wrong-class", "field"],
)
def test_statements_differing_in_more_than_classes_stay_two(
    changed: tuple[str, str],
) -> None:
    one = _fields(True, False, True, False)
    other = one.replace(*changed, 1)
    assert other != one
    assert classed_statement(one, other) is None


def test_numbers_and_an_outcome_with_no_reason_are_kept() -> None:
    used = "Source: m | Kind: artifact-content | Outcome: used"

    def statement(classed: bool) -> str:
        return canonical_json(
            {
                "grade": [{"pair": [0, 1]}],
                "record": _records(classed),
                "schema": cm.FIELDS_SCHEMA_V2,
                cm.SOURCE_OUTCOME_KEY: [used],
            }
        )

    assert classed_statement(statement(False), statement(True)) == statement(True)
    assert classless_line(used) == used
