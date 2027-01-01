# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence compared in a text that holds the texts of others: without them.

See also: test_license_changed_words.py (the words of one text),
test_license_texts_held.py (the answers kept) and
tests/assemble/test_license_text_of_all_stated.py (real texts, on every route).
"""

from __future__ import annotations

from typing import Any

import pytest

from pitloom.extract._license_changed_words import WordCheck, word_check
from pitloom.extract._license_texts_held import (
    COPIES_CUT,
    checked_among,
    checked_apart,
)
from tests.extract.license_statement_rows import comparison, detector_of, row

_CHANGE = {
    "kind": "missing",
    "place": "inside",
    "start": None,
    "end": None,
    "file_text": None,
    "file_words": None,
    "license_text": "not",
    "copyright": False,
    "accepted": None,
    "open": None,
}
_TEXT = "aaa MIT text bbb ISC text ccc"


def _at(start: int, end: int, *runs: object) -> dict[str, object]:
    return {**comparison(runs), "start": start, "end": end}


@pytest.mark.parametrize("runs", [(), (_CHANGE,)], ids=["same", "changed"])
def test_the_place_is_one_of_the_text_given(runs: tuple[object, ...]) -> None:
    detector: Any = detector_of([row("MIT")])
    found = _at(1, 4, *runs)
    detector.compare.side_effect = [found, comparison(None, "too long"), found]
    assert word_check(detector, "a  b", "MIT").place == (1, 4)
    # laid out anew, it has other places
    assert word_check(detector, "a  b", "MIT").place is None


@pytest.mark.parametrize(
    ("again", "is_changed"),
    [
        (comparison([]), False),
        (comparison([_CHANGE]), True),
        # the place of the other was its own
        (comparison(None, "not located"), True),
    ],
    ids=["same", "changed", "gone"],
)
def test_words_that_look_changed_are_compared_without_the_other_texts(
    again: dict[str, object], is_changed: bool
) -> None:
    asked = []

    def compare(text: str, licence: str) -> dict[str, object]:
        asked.append((text, licence))
        if text != _TEXT:
            return again
        return _at(4, 12) if licence == "MIT" else _at(4, 25, _CHANGE)

    detector: Any = detector_of([row("MIT")])
    detector.compare.side_effect = compare
    found = checked_among(detector, _TEXT, "ISC", ["ISC", "MIT"])
    assert found.is_changed == is_changed
    rest = "aaa \n\n bbb ISC text ccc"
    assert asked[:3] == [(_TEXT, "ISC"), (_TEXT, "MIT"), (rest, "ISC")]
    # a next copy is looked for only while the words look changed
    assert asked[3:] == ([(rest, "MIT")] if again["runs"] else [])


def test_words_that_are_the_licence_s_are_compared_once() -> None:
    detector: Any = detector_of([row("MIT")])
    detector.compare.return_value = _at(4, 12)
    found = checked_among(detector, _TEXT, "MIT", ["MIT", "ISC"])
    assert found == WordCheck(place=(4, 12))
    detector.compare.assert_called_once_with(_TEXT, "MIT")


def _finds(marks: dict[str, str], *runs: object) -> Any:
    """A detector that finds each licence of *marks* at the first of its mark, with
    *runs*; ``ISC`` is changed as long as an ``x`` is in the text."""

    def compare(text: str, licence: str) -> dict[str, object]:
        if licence == "ISC":
            return _at(0, 1, *([_CHANGE] if "x" in text else []))
        start = text.find(marks[licence])
        if start < 0:
            return comparison(None, "not located")
        return _at(start, start + len(marks[licence]), *runs)

    detector: Any = detector_of([row("MIT")])
    detector.compare.side_effect = compare
    return detector


@pytest.mark.parametrize(
    ("text", "marks", "is_changed", "asked"),
    [
        ("i xm xm xm", {"MIT": "xm"}, False, 4),
        ("i xz xm", {"MIT": "xm", "Zlib": "xz"}, False, 2),
        # one place inside the other, and one that ends in the other
        ("i xabcdex", {"MIT": "xabcdex", "Zlib": "bc"}, False, 2),
        ("i xabcx", {"MIT": "xab", "Zlib": "abcx"}, False, 2),
        ("i xm x", {"MIT": "xm"}, True, 2),
    ],
    ids=["copies", "out-of-order", "nested", "overlapping", "changed"],
)
def test_every_copy_of_the_other_texts_is_cut(
    text: str, marks: dict[str, str], is_changed: bool, asked: int
) -> None:
    detector = _finds(marks)
    assert checked_among(detector, text, "ISC", marks).is_changed == is_changed
    asks = [call.args[1] for call in detector.compare.call_args_list]
    assert asks.count("ISC") == asked


@pytest.mark.parametrize(("copies", "is_changed"), [(4, False), (5, True)])
def test_the_copies_cut_are_bounded(copies: int, is_changed: bool) -> None:
    assert COPIES_CUT == 4
    text = "i" + " xm" * copies
    found = checked_among(_finds({"MIT": "xm"}), text, "ISC", ["MIT"])
    assert found.is_changed == is_changed


def test_a_next_copy_whose_words_differ_is_not_cut() -> None:
    """It may be the text of the licence itself, of like words."""
    detector = _finds({"MIT": "xm"})
    alike = detector.compare.side_effect

    def compare(text: str, licence: str) -> dict[str, object]:
        if licence == "MIT" and "xm" not in text:
            return _at(0, len(text), _CHANGE)
        return dict(alike(text, licence))

    detector.compare.side_effect = compare
    assert checked_among(detector, "i x xm", "ISC", ["MIT"]).is_changed
    assert all(call.args[0].strip() for call in detector.compare.call_args_list)


def test_the_first_copy_of_a_changed_text_is_cut_too() -> None:
    detector = _finds({"MIT": "xm"}, _CHANGE)
    assert not checked_among(detector, "i xm", "ISC", ["MIT"]).is_changed


def test_a_text_with_no_next_copy_is_not_looked_for_again() -> None:
    detector = _finds({"MIT": "xm", "Zlib": "xz"})
    assert not checked_among(detector, "i xz xm xm xm", "ISC", ["MIT", "Zlib"])[0]
    asks = [call.args[1] for call in detector.compare.call_args_list]
    assert (asks.count("MIT"), asks.count("Zlib")) == (3, 2)


def test_without_a_known_place_the_first_answer_stays() -> None:
    detector: Any = detector_of([row("MIT")])
    detector.compare.return_value = comparison([_CHANGE])
    assert checked_among(detector, "a  b", "ISC", ["MIT"]).is_changed


_GONE = comparison(None, "not located")


@pytest.mark.parametrize(
    ("beside", "in_all", "is_found"),
    [
        ([_at(0, 1), _at(0, 1)], _at(4, 12), True),
        ([_at(0, 1), _at(0, 1, _CHANGE)], _at(4, 12), False),
        ([_GONE, _at(0, 1)], _at(4, 12), False),
        ([_at(0, 1), _at(0, 1)], _GONE, False),
    ],
    ids=["whole", "changed", "gone", "nowhere"],
)
def test_the_place_of_another_whole_text_is_not_the_licence_s(
    beside: list[dict[str, object]], in_all: dict[str, object], is_found: bool
) -> None:
    """ISC is found only in all of the text: at the place of another, unless the texts
    of the others are whole beside it. What is left of a long text (Sendmail) may look
    like a changed one."""
    others = {"MIT": beside[0], "Zlib": beside[1]}

    def compare(text: str, licence: str) -> dict[str, object]:
        if text == _TEXT:
            return in_all if licence == "ISC" else _at(4, 12)
        return others.get(licence, _GONE)

    detector: Any = detector_of([row("MIT")])
    detector.compare.side_effect = compare
    found, text = checked_apart(detector, _TEXT, "ISC", others)
    assert found.place == ((4, 12) if is_found else None)
    assert (text == _TEXT) == is_found
