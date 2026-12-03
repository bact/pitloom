# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""When LicenseID's matches decide a licence: among the matches ranked
first, a stated licence wins; with none stated, the first wins unless
another ranked first has another text. A text holding several licence
texts is no detection.

See also: test_license_detection.py (detection, mocked),
test_license_detection_corpus.py (real licence files).
"""

from typing import cast
from unittest.mock import create_autospec, patch

import pytest
from licenseid import Detection, LicenseDetector

from pitloom.extract._license_text_match import (
    _answer,
    _holds_several_texts,
    read_license_text,
)

#: (id, score, same_text) as LicenseID gives them, the fields read here.
_Row = tuple[str, float, "list[str] | None"]

_GPL2 = [
    ("GPL-2.0-only", 1.0, ["GPL-2.0-or-later"]),
    ("GPL-2.0-or-later", 1.0, ["GPL-2.0-only"]),
]
_MPL = [
    ("MPL-2.0", 1.0, ["MPL-2.0-no-copyleft-exception"]),
    ("MPL-2.0-no-copyleft-exception", 1.0, ["MPL-2.0"]),
]
#: A fragment two List texts hold, each scoring 1: two licences.
_FRAGMENT = [("Apache-2.0", 1.0, None), ("FSL-1.1-ALv2", 1.0, None)]


def _rows(rows: list[_Row]) -> list[Detection]:
    return cast(
        "list[Detection]",
        [{"expression": i, "score": s, "same_text": same} for i, s, same in rows],
    )


@pytest.mark.parametrize(
    ("rows", "stated", "expected"),
    [
        ([("MIT", 0.95, None), ("JSON", 0.94, None)], None, "MIT"),
        # ranked below the first: never chosen, stated or not
        ([("MIT", 0.95, None), ("JSON", 0.9499, None)], "JSON", "MIT"),
        ([("MIT", 0.84, None)], None, None),  # below the threshold
        ([("MIT", 0.84, None)], "MIT", None),
        ([], "MIT", None),
        # unsorted: the top score ranks first
        ([("X", 0.9, None), ("Y", 0.5, None), ("MIT", 0.905, None)], None, "MIT"),
        # one text under two ids: the first, or the stated one
        (_GPL2, None, "GPL-2.0-only"),
        (_GPL2, "GPL-2.0+", "GPL-2.0-or-later"),
        (_GPL2, "MIT OR GPL-2.0-or-later", "GPL-2.0-or-later"),
        (_MPL, None, "MPL-2.0"),
        (_MPL, "mpl-2.0-no-copyleft-exception", "MPL-2.0-no-copyleft-exception"),
        # two texts ranked first: a tie, unless one is stated
        (_FRAGMENT, None, None),
        (_FRAGMENT, "Apache-2.0", "Apache-2.0"),
        (_FRAGMENT, "MIT", None),
        (_FRAGMENT, "LicenseRef-Apache-2.0", None),  # one id, not a part
        ([*_GPL2, ("GPL-2.0-with-font-exception", 1.0, None)], None, None),
        # a later row's same_text does not make the first's
        ([("A", 1.0, None), ("B", 1.0, ["A"])], None, None),
    ],
    ids=[
        "lead",
        "stated-below",
        "below-threshold",
        "stated-below-threshold",
        "no-match",
        "unsorted",
        "same-text",
        "same-text-stated",
        "same-text-stated-expression",
        "mpl",
        "mpl-stated",
        "tie",
        "tie-stated",
        "tie-stated-other",
        "tie-licenseref",
        "tie-third",
        "one-sided-same-text",
    ],
)
def test_the_first_ranked_decide(
    rows: list[_Row], stated: str | None, expected: str | None
) -> None:
    assert _answer(_rows(rows), 0.85, stated) == expected


def test_a_match_without_same_text_is_its_own_text_only() -> None:
    """``same_text`` absent (a tag or name match) or not a list."""
    rows = cast(
        "list[Detection]",
        [
            {"expression": "MIT", "score": 1.0, "same_text": "MIT-0"},
            {"expression": "MIT-0", "score": 1.0},
        ],
    )
    assert _answer(rows, 0.85, None) is None
    assert _answer(rows[:1], 0.85, None) == "MIT"


_TWO = ["Apache-2.0", "MIT"]


@pytest.mark.parametrize(
    ("texts", "expected"),
    [
        (None, False),
        ([], False),
        (["MIT"], False),  # one text: the answer stands
        (_TWO, True),
        ("MIT Apache-2.0", False),  # not a list
    ],
    ids=["none", "empty", "one", "two", "str"],
)
@pytest.mark.parametrize("matched", [True, False], ids=["matched", "unmatched"])
def test_several_texts_are_two_or_more(
    texts: object, expected: bool, matched: bool
) -> None:
    """A match carries the texts: LicenseID is not asked again. With no
    match (numpy's text of several licences) it is asked for them."""
    detector = create_autospec(LicenseDetector, instance=True)
    detector.texts.return_value = texts
    results = [{"expression": "MIT", "score": 1.0, "texts": texts}] if matched else []
    found = _holds_several_texts(
        detector, "the input", cast("list[Detection]", results)
    )
    assert found is expected
    if matched:
        detector.texts.assert_not_called()
    else:
        detector.texts.assert_called_once_with("the input")


class _TextsDetector:
    """Answers MIT at the cap, with the texts given, for any input; or,
    not *matched*, nothing, the texts given by :meth:`texts` alone."""

    def __init__(self, texts: list[str] | None, *, matched: bool) -> None:
        self._texts = texts
        self._matched = matched

    def detect(self, text: str = "") -> list[dict[str, object]]:
        del text
        if not self._matched:
            return []
        return [{"expression": "MIT", "score": 1.0, "texts": self._texts}]

    def texts(self, text: str = "") -> list[str] | None:
        del text
        return self._texts


@pytest.mark.parametrize("matched", [True, False], ids=["matched", "unmatched"])
@pytest.mark.parametrize(
    ("texts", "stated", "expected"),
    [
        (["MIT"], None, "MIT"),
        (["MIT"], "MIT", "MIT"),
        (_TWO, None, None),
        (_TWO, "MIT", None),  # stated or not
    ],
)
def test_a_text_of_several_licences_is_no_detection(
    texts: list[str], stated: str | None, expected: str | None, matched: bool
) -> None:
    detector = _TextsDetector(texts, matched=matched)
    with patch(
        "pitloom.extract._license_text_match._get_detector", return_value=detector
    ):
        reading = read_license_text("x " * 100, stated=stated)
    several = len(texts) > 1
    assert reading == ((expected if matched else None), several)
