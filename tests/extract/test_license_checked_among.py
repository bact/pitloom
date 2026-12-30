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
from pitloom.extract._license_texts_held import checked_among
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
    assert asked == [(_TEXT, "ISC"), (_TEXT, "MIT"), (rest, "ISC")]


def test_words_that_are_the_licence_s_are_compared_once() -> None:
    detector: Any = detector_of([row("MIT")])
    detector.compare.return_value = _at(4, 12)
    found = checked_among(detector, _TEXT, "MIT", ["MIT", "ISC"])
    assert found == WordCheck(place=(4, 12))
    detector.compare.assert_called_once_with(_TEXT, "MIT")
