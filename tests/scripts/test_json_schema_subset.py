# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The validator the claim schema tests use reads each keyword as JSON
Schema draft 2020-12 defines it, and refuses a keyword it does not read.

See also: ``tests/scripts/_json_schema_subset.py``.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import Any

import pytest

from tests.scripts._json_schema_subset import UnknownKeyword, keywords, valid

_DEFS = {"$defs": {"word": {"type": "string"}}}

_CASES: list[tuple[str, dict[str, Any], list[Any], list[Any]]] = [
    ("type-string", {"type": "string"}, ["a", ""], [1, None, ["a"]]),
    ("type-object", {"type": "object"}, [{}], [[], "a"]),
    ("type-array", {"type": "array"}, [[]], [{}, "a"]),
    ("type-integer", {"type": "integer"}, [0, -3], [True, 1.5, "1"]),
    ("const", {"const": 1}, [1], [True, 1.0, "1"]),
    ("enum", {"enum": ["a", 0]}, ["a", 0], ["b", False, None]),
    ("allOf", {"allOf": [{"minLength": 1}, {"maxLength": 2}]}, ["a", 5], ["", "abc"]),
    ("anyOf", {"anyOf": [{"const": "a"}, {"const": "b"}]}, ["a", "b"], ["c"]),
    ("not", {"not": {"const": "a"}}, ["b", 1], ["a"]),
    ("pattern", {"pattern": "^a+$"}, ["a", "aa", 3], ["", "ab", "a\n"]),
    ("pattern-open", {"pattern": "b"}, ["abc"], ["ac"]),
    ("lengths", {"minLength": 1, "maxLength": 2}, ["a", "ab", 0], ["", "abc"]),
    ("minimum", {"minimum": 1}, [1, 2, "x", True], [0]),
    ("required", {"required": ["a"]}, [{"a": 1}, []], [{}, {"b": 1}]),
    (
        "properties",
        {"properties": {"a": {"const": 1}}},
        [{"a": 1}, {"b": 2}],
        [{"a": 2}],
    ),
    (
        "closed",
        {"properties": {"a": {}}, "additionalProperties": False},
        [{}, {"a": 1}],
        [{"b": 1}],
    ),
    ("open", {"additionalProperties": {"type": "string"}}, [{"b": "x"}], [{"b": 1}]),
    ("names", {"propertyNames": {"pattern": "^[a-z]+$"}}, [{"ab": 1}], [{"A": 1}]),
    ("minProperties", {"minProperties": 1}, [{"a": 1}], [{}]),
    (
        "dependent",
        {"dependentRequired": {"a": ["b"]}},
        [{}, {"b": 1}, {"a": 1, "b": 1}],
        [{"a": 1}],
    ),
    ("items", {"items": {"type": "string"}}, [[], ["a"]], [["a", 1]]),
    ("sizes", {"minItems": 1, "maxItems": 2}, [[1], [1, 2]], [[], [1, 2, 3]]),
    ("unique", {"uniqueItems": True}, [[1, 2], [1, True]], [[1, 1], [{"a": 1}] * 2]),
    ("not-unique", {"uniqueItems": False}, [[1, 1]], []),
    ("contains", {"contains": {"const": 1}}, [[1], [0, 1, 1]], [[], [0]]),
    (
        "contains-count",
        {"contains": {"const": 1}, "minContains": 0, "maxContains": 1},
        [[], [1], [0, 1]],
        [[1, 1]],
    ),
    (
        "if",
        {"if": {"minLength": 2}, "then": {"const": "ab"}, "else": {"const": "a"}},
        ["ab", "a"],
        ["abc", "b"],
    ),
    ("if-alone", {"if": {"const": 1}}, [1, 2], []),
    ("ref", {**_DEFS, "$ref": "#/$defs/word"}, ["a"], [1]),
    ("ref-inside", {**_DEFS, "items": {"$ref": "#/$defs/word"}}, [["a"]], [[1]]),
    ("notes", {"$schema": "s", "$id": "i", "$comment": "c", "title": "t"}, [1], []),
]


@pytest.mark.parametrize(
    ("schema", "good", "bad"),
    [case[1:] for case in _CASES],
    ids=[case[0] for case in _CASES],
)
def test_a_keyword_is_read_as_the_draft_defines_it(
    schema: dict[str, Any], good: list[Any], bad: list[Any]
) -> None:
    assert [value for value in good if not valid(schema, value)] == []
    assert [value for value in bad if valid(schema, value)] == []


def test_every_keyword_has_a_case() -> None:
    used = {key for _, schema, _, _ in _CASES for key in schema}
    assert used == keywords()


@pytest.mark.parametrize(
    "schema",
    [{"format": "uri"}, {"$ref": "other.json#/a"}, {"items": {"oneOf": []}}],
    ids=["keyword", "ref", "nested"],
)
def test_a_keyword_that_is_not_read_is_refused(schema: dict[str, Any]) -> None:
    with pytest.raises(UnknownKeyword):
        valid(schema, ["a"])


def test_a_reference_is_looked_up_in_the_root() -> None:
    assert valid({"$ref": "#/$defs/word"}, "a", _DEFS)
    assert not valid({"$ref": "#/$defs/word"}, 1, _DEFS)
