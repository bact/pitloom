# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""When LicenseID's matches decide a licence: when every match ranked
first has one text, a stated id among them wins, else the first unless the
input is only a fragment of its text; of several texts, a stated licence
wins unless the input is a fragment of its text. A text holding several
licence texts is no detection.

See also: test_license_detection.py (detection, mocked),
test_license_detection_corpus.py (real licence files).
"""

from typing import cast
from unittest.mock import create_autospec, patch

import pytest
from licenseid import Detection, LicenseDetector

from pitloom.extract._license_text_match import (
    LicenseTextReading,
    _answer,
    _decide,
    _holds_several_texts,
    read_license_text,
)

#: (id, score, same_text[, coverage[, variant_stated]]) as LicenseID gives
#: them, the fields read here; no coverage is a match with none measured (a
#: tag, a name); no variant_stated is none given.
_Row = tuple[object, ...]

_GPL2 = [
    ("GPL-2.0-only", 1.0, ["GPL-2.0-or-later"]),
    ("GPL-2.0-or-later", 1.0, ["GPL-2.0-only"]),
]
_MPL = [
    ("MPL-2.0", 1.0, ["MPL-2.0-no-copyleft-exception"]),
    ("MPL-2.0-no-copyleft-exception", 1.0, ["MPL-2.0"]),
]
#: The one-line MPL 2.0 header, as LicenseID 0.10.1 ranks it: a fragment
#: of a text two ids share.
_MPL_HEADER = [
    ("MPL-2.0", 1.0, ["MPL-2.0-no-copyleft-exception"], 0.0166),
    ("MPL-2.0-no-copyleft-exception", 1.0, ["MPL-2.0"], 0.0166),
]
#: An LGPL 2.1 "any later version" notice: the twin ranks below the first,
#: in its ``same_text``; the notice states the "or later" variant.
_LGPL_NOTICE = [
    ("LGPL-2.1-or-later", 0.9187, ["LGPL-2.1-only"], 0.0112, True),
    ("GPL-2.0-only", 0.8905, ["GPL-2.0-or-later"], 0.0168, False),
    ("LGPL-2.1-only", 0.8614, ["LGPL-2.1-or-later"], 0.0112, False),
]
_GPL2_LATER = "GPL-2.0-or-later"
#: A fragment two List texts hold, each scoring 1: two licences.
_FRAGMENT = [("Apache-2.0", 1.0, None), ("FSL-1.1-ALv2", 1.0, None)]
#: One sentence of the MIT grant, as LicenseID 0.10.1 ranks it (4 of its
#: 20 rows): each licence holding it scores 1, the input a fragment of each.
_GRANT = [
    ("Clips", 1.0, None, 0.1333),
    ("ICU", 1.0, None, 0.0784),
    ("JSON", 1.0, None, 0.1117),
    ("MIT", 1.0, None, 0.1176),
]
#: The Apache 2.0 notice (cachecontrol's ``LICENSE.txt``): a fragment
#: ranked first alone, that licence only when the package states it.
_NOTICE: list[_Row] = [
    ("Apache-2.0", 1.0, None, 0.0571),
    ("FSL-1.1-ALv2", 0.9653, None, 0.1577),
]


def _rows(rows: list[_Row]) -> list[Detection]:
    found = []
    for expression, score, same, *more in rows:
        row = {
            "expression": expression,
            "score": score,
            "same_text": same,
            "coverage": more[0] if more else None,
        }
        if len(more) > 1:
            row["variant_stated"] = more[1]
        found.append(row)
    return cast("list[Detection]", found)


@pytest.mark.parametrize(
    ("rows", "stated", "expected"),
    [
        ([("MIT", 0.95, None), ("JSON", 0.94, None)], None, "MIT"),
        # ranked below the first: never chosen, stated or not
        ([("MIT", 0.95, None), ("JSON", 0.9499, None)], "JSON", "MIT"),
        ([("MIT", 0.84, None)], None, None),  # below the threshold
        ([("MIT", 0.85, None)], None, "MIT"),  # at the threshold
        ([("MIT", 0.8499, None)], None, None),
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
        # a fragment of a stated licence's text: not that licence
        (_GRANT, None, None),
        (_GRANT, "MIT", None),
        (_GRANT, "JSON", None),
        # a fragment ranked first alone: its licence only when stated
        ([("MIT", 1.0, None, 0.1176)], "MIT", "MIT"),
        ([("MIT", 1.0, None, 0.1176)], None, None),
        ([("MIT", 1.0, None, 0.1176)], "JSON", None),
        (_NOTICE, None, None),
        (_NOTICE, "Apache-2.0", "Apache-2.0"),
        (_NOTICE, "FSL-1.1-ALv2", None),  # ranked below the first
        # a List name stated: the id the declared licence reads it as
        (_NOTICE, "Apache License 2.0", "Apache-2.0"),
        ([("MIT", 1.0, None, 0.1176)], "MIT License", "MIT"),
        (_NOTICE, "Apache Software License", None),  # read as no id
        # an id LicenseID reads nothing in: as written
        ([("Acme-1.0", 1.0, None, 0.1)], "Acme-1.0", "Acme-1.0"),
        # a fragment of one text two ids share: the stated twin
        (_MPL_HEADER, "MPL-2.0-no-copyleft-exception", "MPL-2.0-no-copyleft-exception"),
        (_MPL_HEADER, "MPL-2.0", "MPL-2.0"),
        (_MPL_HEADER, None, None),
        # the notice states its variant: a stated twin does not win
        (_LGPL_NOTICE, "LGPL-2.1-only", "LGPL-2.1-or-later"),
        (_LGPL_NOTICE, "LGPL-2.1-or-later", "LGPL-2.1-or-later"),
        (_LGPL_NOTICE, "GPL-2.0-only", None),
        (_LGPL_NOTICE, None, None),
        ([("MIT", 1.0, None, 0.8), ("JSON", 1.0, None, 0.9)], "MIT", "MIT"),
        ([("MIT", 1.0, None, 0.7999), ("JSON", 1.0, None, 0.9)], "MIT", None),
        # a verbatim text (no variant stated): the stated twin wins
        ([(*row, 1.0, False) for row in _GPL2], _GPL2_LATER, _GPL2_LATER),
        ([(*row, 1.0, "yes") for row in _GPL2], _GPL2_LATER, _GPL2_LATER),
        ([(*row, 1.0, 1) for row in _GPL2], _GPL2_LATER, _GPL2_LATER),
        # the text states "or later": its own variant over the stated -only
        (
            [(_GPL2_LATER, 1.0, ["GPL-2.0-only"], 1.0, True)],
            "GPL-2.0-only",
            _GPL2_LATER,
        ),
        # two texts ranked first: a stated twin of one of them wins
        ([_GPL2[0], ("MIT", 1.0, None)], _GPL2_LATER, _GPL2_LATER),
        ([(*_GPL2[0], 0.1), ("MIT", 1.0, None)], _GPL2_LATER, None),
        ([(*_GPL2[1], 1.0, True), ("MIT", 1.0, None)], "GPL-2.0-only", _GPL2_LATER),
    ],
    ids=[
        "lead",
        "stated-below",
        "below-threshold",
        "at-threshold",
        "just-below-threshold",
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
        "grant-fragment",
        "grant-fragment-stated",
        "grant-fragment-stated-other",
        "fragment-alone-stated",
        "fragment-alone",
        "fragment-alone-stated-other",
        "notice",
        "notice-stated",
        "notice-stated-below",
        "notice-stated-name",
        "fragment-alone-stated-name",
        "notice-stated-unread-name",
        "fragment-alone-stated-unread-id",
        "mpl-header-twin-stated",
        "mpl-header-stated",
        "mpl-header",
        "lgpl-notice-twin-stated",
        "lgpl-notice-stated",
        "lgpl-notice-stated-other",
        "lgpl-notice",
        "stated-at-fragment-bound",
        "stated-fragment-just-below",
        "verbatim-twin-stated",
        "variant-not-bool-str",
        "variant-not-bool-int",
        "variant-stated-own",
        "tie-twin-stated",
        "tie-twin-stated-fragment",
        "tie-variant-stated-own",
    ],
)
def test_the_first_ranked_decide(
    rows: list[_Row], stated: str | None, expected: str | None
) -> None:
    assert _answer(_rows(rows), 0.85, stated) == expected


@pytest.mark.parametrize(
    ("rows", "stated", "notice"),
    [
        (_NOTICE, None, "Apache-2.0"),
        (_NOTICE, "MIT", "Apache-2.0"),  # stated, but not this licence
        (_NOTICE, "Apache-2.0", None),  # concluded
        (_NOTICE, "Apache License 2.0", None),  # a name read as that id
        (_MPL_HEADER, None, "MPL-2.0"),
        (_LGPL_NOTICE, "GPL-2.0-only", "LGPL-2.1-or-later"),
        (_GRANT, None, None),  # several texts: a tie, not a notice
        ([("MIT", 1.0, None, 1.0)], None, None),  # the whole text
        ([("MIT", 0.84, None, 0.1)], None, None),  # below the threshold
        ([], None, None),
    ],
    ids=[
        "notice",
        "notice-stated-other",
        "notice-stated",
        "notice-stated-name",
        "mpl-header",
        "lgpl-notice-stated-other",
        "grant-tie",
        "whole-text",
        "below-threshold",
        "no-match",
    ],
)
def test_a_notice_nothing_stated_agrees_with_is_named(
    rows: list[_Row], stated: str | None, notice: str | None
) -> None:
    """The licence a lone fragment ranked first reads as, when it is not
    concluded: what the ``INFO:`` line names."""
    assert _decide(_rows(rows), 0.85, stated).notice == notice


@pytest.mark.parametrize(
    ("stated", "file_licence", "expected"),
    [
        (None, "Apache-2.0", "Apache-2.0"),
        ("MIT", "Apache-2.0", "Apache-2.0"),
        (None, "MIT", None),
        (None, None, None),
    ],
    ids=["file", "file-beside-other-stated", "file-other", "none"],
)
def test_the_files_licence_counts_as_stated(
    stated: str | None, file_licence: str | None, expected: str | None
) -> None:
    """A notice in a stated text agrees with the licence the same
    package's own files give (``file_licence``)."""
    decision = _decide(_rows(_NOTICE), 0.85, stated, file_licence)
    assert decision.expression == expected


@pytest.mark.parametrize(
    ("texts", "expected"),
    [(["MIT"], "MIT"), (["ISC"], None), (None, None), ("MIT", None)],
    ids=["held", "other-held", "none", "str"],
)
def test_a_stated_text_held_whole_is_no_fragment(
    texts: object, expected: str | None
) -> None:
    """``coverage`` under 0.8, but ``texts`` says the input holds it whole."""
    rows = cast(
        "list[Detection]",
        [
            {"expression": "MIT", "score": 1.0, "coverage": 0.5, "texts": texts},
            {"expression": "JSON", "score": 1.0, "coverage": 0.9, "texts": texts},
        ],
    )
    assert _answer(rows, 0.85, "MIT") == expected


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
    found = expected if matched else None
    assert reading == LicenseTextReading(found, several_texts=several)


_BSD3 = ["BSD-3-Clause"]
_SEVERAL = LicenseTextReading(None, several_texts=True)


@pytest.mark.parametrize(
    ("rows", "texts", "stated", "expected"),
    [
        # python-dateutil: an Apache 2.0 notice, then the whole BSD-3-Clause
        (_NOTICE, _BSD3, None, _SEVERAL),
        (_NOTICE, _BSD3, "Apache-2.0", _SEVERAL),
        (_NOTICE, _BSD3, "BSD-3-Clause", _SEVERAL),
        # the whole text is the notice's own licence, or its twin
        (_NOTICE, ["Apache-2.0"], None, LicenseTextReading("Apache-2.0")),
        (_MPL_HEADER, [_MPL[1][0]], None, LicenseTextReading(None, notice="MPL-2.0")),
        # no whole text, or not a list: the notice alone
        (_NOTICE, [], None, LicenseTextReading(None, notice="Apache-2.0")),
        (_NOTICE, "BSD-3-Clause", None, LicenseTextReading(None, notice="Apache-2.0")),
        # ranked first is no fragment, or below the threshold: no notice
        ([("MIT", 1.0, None, 0.9)], _BSD3, None, LicenseTextReading("MIT")),
        ([("MIT", 0.84, None, 0.1)], _BSD3, None, LicenseTextReading(None)),
    ],
    ids=[
        "notice-and-text",
        "notice-and-text-notice-stated",
        "notice-and-text-text-stated",
        "own-text",
        "twin-text",
        "no-text",
        "texts-str",
        "lead-whole",
        "below-threshold",
    ],
)
def test_a_notice_beside_another_licence_text_is_several_texts(
    rows: list[_Row], texts: object, stated: str | None, expected: LicenseTextReading
) -> None:
    """A fragment ranked first beside the whole List text of a licence
    outside its text holds two licences: none, stated or not."""
    detector = create_autospec(LicenseDetector, instance=True)
    # a match carries the texts: LicenseID is not asked for them again
    detector.detect.return_value = [{**row, "texts": texts} for row in _rows(rows)]
    with patch(
        "pitloom.extract._license_text_match._get_detector", return_value=detector
    ):
        assert read_license_text("x " * 100, stated=stated) == expected
    detector.texts.assert_not_called()
