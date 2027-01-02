# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.canonical_json`.

See also: tests/assemble/test_source_metadata_annotation.py (every
embedded JSON text of every fixture model's SBOM is canonical).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import random
import sys
import tracemalloc
from decimal import Decimal
from fractions import Fraction

import pytest

from pitloom.core.canonical_json import (
    canonical_json,
    canonical_json_bytes,
    canonical_json_indented,
    indent_canonical,
    json_safe,
)
from pitloom.core.rfc8785_text import MAX_SAFE_INTEGER
from tests.json_text_helpers import without_token_whitespace


# pylint: disable-next=too-few-public-methods
class _Unrecognised:
    def __str__(self) -> str:
        return "unrecognised-value"


@pytest.mark.parametrize(
    ("value", "safe"),
    [
        (float("nan"), "NaN"),
        (float("inf"), "INF"),
        (float("-inf"), "-INF"),
        (3.14, 3.14),
        (Fraction(1, 2), 0.5),
        (MAX_SAFE_INTEGER, MAX_SAFE_INTEGER),
        (-MAX_SAFE_INTEGER, -MAX_SAFE_INTEGER),
        (MAX_SAFE_INTEGER + 1, "9007199254740992"),
        (-MAX_SAFE_INTEGER - 1, "-9007199254740992"),
        (2**16000 - 1, "<integer of 16000 bits>"),  # str() refuses it
        (True, True),
        (None, None),
        ("s", "s"),
        (b"\x00\xff", "AP8="),
        (Decimal("1.5"), "1.5"),
        (_Unrecognised(), "unrecognised-value"),
        ((1, "a"), [1, "a"]),
        ({1: (2,)}, {"1": [2]}),
    ],
    ids=[
        "nan",
        "inf",
        "-inf",
        "float",
        "real",
        "max-int",
        "min-int",
        "over-max-int",
        "under-min-int",
        "over-str-limit-int",
        "bool",
        "none",
        "str",
        "bytes",
        "decimal",
        "other",
        "tuple",
        "mapping",
    ],
)
def test_json_safe(value: object, safe: object) -> None:
    assert json_safe(value) == safe
    assert type(json_safe(value)) is type(safe)  # True is no 1, "1" no 1
    canonical_json(value)  # never raises


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ({True: 1, False: 0}, {"true": 1, "false": 0}),
        ({1e-7: 1, 2**60: 2}, {"1e-7": 1, "1152921504606846976": 2}),
        ({None: 1, (1, 2): 2}, {"null": 1, "(1, 2)": 2}),
        ({1: "a", "1": "b"}, {"1": "b"}),  # the later one stays
        ({"1": "b", 1: "a"}, {"1": "a"}),
    ],
    ids=["booleans", "numbers", "none-and-other", "int-then-str", "str-then-int"],
)
def test_a_mapping_key_is_spelt_as_a_value(
    value: dict[object, object], expected: dict[str, object]
) -> None:
    assert json_safe(value) == expected
    assert json_safe({"k": [value]}) == {"k": [expected]}


def test_numpy_scalars_are_json_values() -> None:
    np = pytest.importorskip("numpy")
    value = [np.bool_(True), np.int64(7), np.uint64(2**63), np.float32(np.inf)]
    assert canonical_json(value) == '[true,7,"9223372036854775808","INF"]'
    keys = {np.bool_(False): 1, np.float32(0.1): 2}
    assert canonical_json(keys) == '{"0.10000000149011612":2,"false":1}'
    # a duration is its str(), never an integer: int() refuses most units
    durations = [np.timedelta64(5, "s"), np.timedelta64("NaT", "s")]
    assert canonical_json(durations) == '["5 seconds","NaT"]'


def test_set_order_does_not_depend_on_insertion_order() -> None:
    """A frozenset's ``<`` is a subset test, no total order: the canonical
    form decides."""
    set_a = {frozenset({1, 2}), frozenset({3, 4}), frozenset({5})}
    set_b = {frozenset({5}), frozenset({3, 4}), frozenset({1, 2})}
    assert canonical_json(set_a) == canonical_json(set_b) == "[[1,2],[3,4],[5]]"


def test_canonical_json_is_rfc8785() -> None:
    """Compact, raw UTF-8, keys in UTF-16 code-unit order (U+1F600 is
    D83D DE00, before U+FFFD, unlike code-point order)."""
    value = {"�": 1, "\U0001f600": 2, "b": [1e-7, 100.0, "é"], "a": None}
    text = '{"a":null,"b":[1e-7,100,"é"],"\U0001f600":2,"�":1}'
    assert canonical_json(value) == text
    assert canonical_json_bytes(value) == text.encode("utf-8")


def test_deep_nesting_takes_one_frame_per_level() -> None:
    """A nesting over half the recursion limit, which a parser takes,
    serialises."""
    depth = sys.getrecursionlimit() * 3 // 5
    value: object = 1
    for _ in range(depth):
        value = [value]
    assert canonical_json(value) == "[" * depth + "1" + "]" * depth


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ({}, "{}"),
        ([], "[]"),
        ("s", '"s"'),
        ([[]], "[\n  []\n]"),
        ({"b": [1, {}], "a": 2}, '{\n  "a": 2,\n  "b": [\n    1,\n    {}\n  ]\n}'),
        # structural characters, quotes and backslashes inside strings
        ({"k": 'a, b: {c} [d] "e" \\'}, '{\n  "k": "a, b: {c} [d] \\"e\\" \\\\"\n}'),
        # RFC 8785 order is UTF-16 code units: U+10000 sorts before U+E000
        (
            {"\ue000": 1, "\U00010000": 2},
            '{\n  "\U00010000": 2,\n  "\ue000": 1\n}',
        ),
    ],
    ids=["object", "array", "scalar", "nested-empty", "keys", "strings", "utf16-order"],
)
def test_indented_canonical_json(value: object, expected: str) -> None:
    assert canonical_json_indented(value) == expected
    # only whitespace between tokens differs
    assert without_token_whitespace(canonical_json_indented(value)) == (
        canonical_json(value)
    )


def test_indent_width_is_a_parameter() -> None:
    assert (
        indent_canonical('{"a":[1]}', indent=4) == '{\n    "a": [\n        1\n    ]\n}'
    )


@pytest.mark.parametrize("indent", [0, 2, 3])
def test_indentation_is_that_of_the_standard_library(indent: int) -> None:
    """On generated values whose strings hold every mark of JSON; numbers are
    left out, as the standard library spells some otherwise."""
    rng = random.Random(indent)
    marks = [*'{}[],:"\\ \n\t/', "{}", "[]", '\\"', "\u2028", "\xe9", "\U0001f600"]

    def text() -> str:
        return "".join(rng.choices(marks, k=rng.randrange(5)))

    def made(depth: int) -> object:
        kind = rng.randrange(3) if depth else 0
        if kind == 0:
            return rng.choice([text(), 7, -1, True, None])
        size = rng.randrange(4)
        if kind == 1:
            return [made(depth - 1) for _ in range(size)]
        return {text(): made(depth - 1) for _ in range(size)}

    for _ in range(500):
        canonical = canonical_json([made(4)])
        assert indent_canonical(canonical, indent) == json.dumps(
            json.loads(canonical), indent=indent, ensure_ascii=False
        )


@pytest.mark.parametrize("escapes", [63, 64, 65, 128, 129])
@pytest.mark.parametrize("end", ["", "x", "{,:}"], ids=["none", "letter", "marks"])
def test_a_string_of_many_escapes_is_one_token(escapes: int, end: str) -> None:
    """A long one is read in parts, with nothing added between them."""
    value = {'"\n' * escapes + end: ["\\{," * escapes + end, 1]}
    canonical = canonical_json(value)
    assert indent_canonical(canonical) == json.dumps(
        value, indent=2, ensure_ascii=False
    )


def test_a_string_of_escapes_is_indented_in_memory_like_its_length() -> None:
    """Not in memory for each escape (about 140 bytes)."""
    text = '"' + "\\n" * 200_000 + '"'
    tracemalloc.start()
    try:
        assert indent_canonical(text) == text
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < 8 * len(text)
