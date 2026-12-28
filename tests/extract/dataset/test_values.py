# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.extract.dataset.values`: the checks every
dataset reader's field values go through.

See also: tests/extract/dataset/test_croissant.py and test_card.py (the
readers using them).
"""

from __future__ import annotations

import logging

import pytest

from pitloom.core.canonical_json import MAX_SAFE_INTEGER
from pitloom.extract.dataset.values import (
    MAX_VERSION_DIGITS,
    is_stated_count,
    stated_count,
    stated_name,
    stated_name_at,
    stated_text,
    stated_texts,
    stated_version,
    url_of,
)
from pitloom.messages.datasets import NOT_A_URL

_SRC = "src.json"


def _warned(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]


def _codes(caplog: pytest.LogCaptureFixture) -> set[str | None]:
    """The ``pitloom_code`` of each warning the check said."""
    return {
        getattr(r, "pitloom_code", None)
        for r in caplog.records
        if r.levelno >= logging.WARNING
    }


def _said_a_code(caplog: pytest.LogCaptureFixture, warns: bool) -> bool:
    """Whether the check's warnings, if any, carry a dataset code: the
    field line, ``over-cap/size-number-limit`` for a count over the largest
    safe number, or ``over-cap`` for any other cap."""
    codes = {"dataset-field-invalid", "over-cap", "over-cap/size-number-limit"}
    return _codes(caplog) <= codes and (bool(_codes(caplog)) is warns)


@pytest.mark.parametrize(
    ("value", "expected", "warns"),
    [
        (None, None, False),
        ("  ", None, False),
        ([], None, False),
        ([None], None, False),
        ([""], None, False),
        (" x ", "x", False),
        (["x"], "x", False),
        ({"@value": "x", "@language": "en"}, "x", False),
        ([{"@value": "x"}], "x", False),
        ({"@id": "https://x.org"}, "https://x.org", False),
        (["a", "b"], None, True),
        ({"name": "x"}, None, True),
        (5, None, True),
        (True, None, True),
    ],
    ids=repr,
)
def test_stated_text(
    caplog: pytest.LogCaptureFixture, value: object, expected: object, warns: bool
) -> None:
    assert stated_text(value, _SRC, "f") == expected
    assert bool(_warned(caplog)) is warns
    assert _codes(caplog) == ({"dataset-field-invalid"} if warns else set())


@pytest.mark.parametrize(
    ("value", "expected", "warns"),
    [
        (None, [], False),
        ("a, b", ["a", "b"], False),
        ("a; b, c", ["a; b, c"], False),
        (["a", " ", None, {"@value": "b"}], ["a", "b"], False),
        (["a", 3, {"x": 1}], ["a"], True),
        (7, [], True),
        ([["nested"], "a"], ["a"], True),
    ],
    ids=repr,
)
def test_stated_texts(
    caplog: pytest.LogCaptureFixture, value: object, expected: object, warns: bool
) -> None:
    assert stated_texts(value, _SRC, "f") == expected
    assert len(_warned(caplog)) == int(warns)
    assert _codes(caplog) == ({"dataset-field-invalid"} if warns else set())


@pytest.mark.parametrize(
    ("value", "expected", "warns"),
    [
        (None, None, False),
        ({"name": "  "}, None, False),
        ({"@type": "Person"}, None, False),
        ([{"name": "A"}, {"name": "B"}], "A", False),
        ({"sc:name": "A"}, "A", False),
        ("A", "A", False),
        ([None, " ", "Alice"], "Alice", False),
        (["unknown", "N/A", "Real"], "Real", False),  # a placeholder states nothing
        (["unknown"], None, False),
        (7, None, True),
        ({"name": 7}, None, True),
    ],
    ids=repr,
)
def test_stated_name(
    caplog: pytest.LogCaptureFixture, value: object, expected: object, warns: bool
) -> None:
    assert stated_name(value, _SRC, "creator") == expected
    assert bool(_warned(caplog)) is warns


@pytest.mark.parametrize("value", [[], [{}], {}, [{"url": "u"}]])
def test_a_name_that_is_not_stated_has_no_place(value: object) -> None:
    assert stated_name_at(value, _SRC, "creator") == (None, ())


_HUGE = 10**MAX_VERSION_DIGITS


@pytest.mark.parametrize(
    ("value", "numbers", "expected", "warns"),
    [
        (None, False, None, False),
        ("", False, None, False),
        ([], False, None, False),
        ([None], False, None, False),
        ("unknown", False, None, False),
        ("N/A", False, None, False),
        ("1.10", False, "1.10", False),
        (["2"], False, "2", False),
        (2, True, "2", False),
        (_HUGE - 1, True, str(_HUGE - 1), False),
        (2, False, None, True),
        (3661, False, None, True),
        (1.1, True, None, True),
        (1.1, False, None, True),
        (True, True, None, True),
        (_HUGE, True, None, True),
        (-_HUGE, True, None, True),
        (int("f" * 5000, 16), True, None, True),
    ],
    ids=[
        "none", "empty", "empty-list", "none-item", "unknown", "n-a", "text",
        "one-item", "json-int", "longest", "yaml-int", "base-60",
        "json-float", "yaml-float", "bool", "huge", "-huge", "hex",
    ],
)  # fmt: skip
def test_stated_version(
    caplog: pytest.LogCaptureFixture,
    value: object,
    numbers: bool,
    expected: object,
    warns: bool,
) -> None:
    """JSON integers are unambiguous decimals; a YAML number is not text the
    author wrote (``1:1:1`` loads as ``3661``): quote it."""
    assert stated_version(value, _SRC, numbers=numbers) == expected
    messages = _warned(caplog)
    assert len(messages) == int(warns)
    assert _said_a_code(caplog, warns)
    if warns and not numbers:
        assert "quote it to keep it as written" in messages[0]


@pytest.mark.parametrize(
    ("value", "expected", "warns"),
    [
        (None, None, False),
        (0, 0, False),
        (12, 12, False),
        (3.0, 3, False),
        (" 7 ", 7, False),
        (MAX_SAFE_INTEGER, MAX_SAFE_INTEGER, False),
        (str(MAX_SAFE_INTEGER), MAX_SAFE_INTEGER, False),
        (MAX_SAFE_INTEGER + 1, None, True),
        (float(2**53), None, True),
        (10**20, None, True),
        (str(MAX_SAFE_INTEGER + 1), None, True),
        ("9" * 5000, None, True),
        ("0" * 20 + "5", 5, False),
        ("0" * 20, 0, False),
        (-5, None, True),
        (True, None, True),
        (False, None, True),
        (1.9, None, True),
        (float("inf"), None, True),
        (float("nan"), None, True),
        ("1e3", None, True),
        ("\u00b2", None, True),
        ([3], None, True),
    ],
    ids=lambda v: repr(v)[:40],
)
def test_stated_count(
    caplog: pytest.LogCaptureFixture, value: object, expected: object, warns: bool
) -> None:
    """A count is at most the largest integer canonical JSON can write."""
    assert stated_count(value, _SRC, "size") == expected
    assert len(_warned(caplog)) == int(warns)
    assert _said_a_code(caplog, warns)
    if warns:
        assert "size" in _warned(caplog)[0]


@pytest.mark.parametrize(
    "value",
    [None, 0, 7, "12", 3.0, True, -1, 1.9, MAX_SAFE_INTEGER, MAX_SAFE_INTEGER + 1],
    ids=repr,
)
def test_is_stated_count_agrees_with_stated_count_and_is_silent(
    caplog: pytest.LogCaptureFixture, value: object
) -> None:
    assert is_stated_count(value) is (stated_count(value, _SRC, "size") is not None)
    assert len(_warned(caplog)) == int(not is_stated_count(value) and value is not None)


def test_a_reader_needs_a_host() -> None:
    """A URI with no host is a caller's to state; a source's text is not
    one."""
    for text in (
        "doi:10.5281/z.1",
        "file:///data/d.csv",
        "urn:x:y",
        "hdl:2027/x",
        "tel:1",
    ):
        assert url_of(text, any_uri=True) == (text, None)
        assert url_of(text) == (None, "not-a-url")


@pytest.mark.parametrize("text", ["h.example:8080/d.csv", "h.example:x", "host:80/x"])
def test_a_host_with_no_scheme_is_no_uri(text: str) -> None:
    assert url_of(text, any_uri=True) == (None, NOT_A_URL)
