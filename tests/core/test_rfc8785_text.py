# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.rfc8785_text`: every text and every error is
that of :func:`rfc8785.dumps`, which stays the reference.

See also: tests/core/test_canonical_json.py, tests/extract/test_jcs.py.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import enum
import random
from collections import OrderedDict
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
import rfc8785

from pitloom.core import rfc8785_text as module
from pitloom.core.rfc8785_text import rfc8785_bytes, rfc8785_text


class _Text(str):
    def __str__(self) -> str:
        return "not this"


class _Kind(str, enum.Enum):
    ONE = "one"


class _Number(int):
    def __str__(self) -> str:
        return "not this"


#: One character of each kind the writer or the order of keys can treat apart:
#: each control character, what JSON escapes, U+007F, C1, the two line ends of
#: JavaScript, the ends of the basic plane, U+FEFF, beyond the plane.
_CHARS = (
    [chr(code) for code in range(0x21)]
    + list("\"\\/'abzAZ09~<>&")
    + ["\x7f", "\x80", "\x85", "\xa0", "\xe9", "\u0301", "\u2028", "\u2029"]
    + ["\ud7ff", "\ue000", "\ufeff", "\ufffd", "\uffff"]
    + ["\U00010000", "\U0001f600", "\U0010ffff"]
)
_LONE = ["\ud800", "\udbff", "\udc00", "\udfff"]
_NUMBERS: list[object] = [
    0, -1, 2**53 - 1, 1 - 2**53, 0.0, -0.0, 1.0, 1e21, 1e-7, 5e-324, 1.5, 1e16,
    333333333.33333329, _Number(7), True, False, None,
]  # fmt: skip
_FAULTS: list[object] = [
    2**53, -(2**53), float("nan"), float("inf"), Decimal(1), b"x", {1}, object,
    {1: "a"}, {None: 1}, *_LONE, "a" + _LONE[0] + "b", {_LONE[1]: 1}, [_LONE[2]],
]  # fmt: skip


def _text(rng: random.Random) -> str:
    text = "".join(rng.choices(_CHARS, k=rng.choice([0, 1, 1, 2, 3, 8])))
    return _Text(text) if rng.random() < 0.05 else text


def _value(rng: random.Random, depth: int, fault: float) -> object:
    if rng.random() < fault:
        return rng.choice(_FAULTS)
    pick = rng.random()
    if depth == 0 or pick < 0.35:
        return _text(rng) if pick < 0.2 else rng.choice(_NUMBERS)
    size = rng.randrange(6)
    if pick < 0.6:
        items = [_value(rng, depth - 1, fault) for _ in range(size)]
        return tuple(items) if rng.random() < 0.1 else items
    pairs = [(_text(rng), _value(rng, depth - 1, fault)) for _ in range(size)]
    return OrderedDict(pairs) if rng.random() < 0.1 else dict(pairs)


def _outcome(dump: Callable[[Any], bytes], value: object) -> object:
    """The bytes, or the type and the text of the error."""
    try:
        return dump(value)
    except Exception as exc:  # pylint: disable=broad-exception-caught
        return type(exc), str(exc)


@pytest.mark.parametrize(
    ("fault", "written_least"), [(0.0, 3000), (0.02, 1000)], ids=["sound", "faulty"]
)
def test_generated_values_come_out_as_the_library_has_them(
    fault: float, written_least: int
) -> None:
    rng = random.Random(8785)
    outcomes = []
    for _ in range(3000):
        value = _value(rng, 4, fault)
        expected = _outcome(rfc8785.dumps, value)
        assert _outcome(rfc8785_bytes, value) == expected
        outcomes.append(isinstance(expected, bytes))
    assert sum(outcomes) >= written_least
    assert all(outcomes) is (fault == 0.0)


@pytest.mark.parametrize("value", _NUMBERS + _FAULTS, ids=ascii)
def test_each_number_and_fault_alone_and_inside(value: object) -> None:
    for whole in (value, [value], {"k": value}, ["\ud800", value], [value, "\ud800"]):
        assert _outcome(rfc8785_bytes, whole) == _outcome(rfc8785.dumps, whole)


@pytest.mark.parametrize("char", _CHARS, ids=ascii)
def test_each_character_as_a_value_and_as_a_key(char: str) -> None:
    value: Any = {
        char: char,
        "a" + char: [char],
        "\U0001f600": 1,
        "\ufffd": 2,
        "k": "\x7f",
    }
    text = rfc8785_text(value)
    assert text.encode("utf-8") == rfc8785_bytes(value) == rfc8785.dumps(value)


@pytest.mark.parametrize(
    "value",
    [_Text("a\n"), _Kind.ONE, {_Text("b"): 1, "a": 2}, {_Kind.ONE: _Kind.ONE}, (1, [])],
    ids=["str", "enum", "key", "enum-key", "tuple"],
)
def test_a_subclass_is_written_by_its_own_value(value: Any) -> None:
    expected = rfc8785.dumps(value)
    assert b"not this" not in expected
    assert rfc8785_bytes(value) == expected


@pytest.mark.parametrize("first", [[], ["\ud800"], [float("nan")]], ids=ascii)
def test_too_deep_a_value_is_refused_as_the_library_does(first: list[Any]) -> None:
    """Which fault is said first is the library's to say."""
    deep: list[Any] = []
    for _ in range(3000):
        deep = [deep]
    with pytest.raises((RecursionError, ValueError)) as ours:
        rfc8785_text([*first, deep])
    with pytest.raises((RecursionError, ValueError)) as library:
        rfc8785.dumps([*first, deep])
    assert ours.type is library.type


def test_plain_values_do_not_go_to_the_library(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The point of the module: what an SBOM is made of is written here."""
    value: Any = {"b": ["x", 1, {}, []], "a\u2028": "\U0001f600"}
    expected = rfc8785.dumps(value).decode("utf-8")
    calls: list[object] = []
    monkeypatch.setattr(module, "_by_library", calls.append)
    assert rfc8785_text(value) == expected
    assert not calls
