# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A text of several licences is no detection: two or more whole List
texts, or a notice ranked first beside the whole text of a licence
outside its text; said once per file and text, as a notice is.

See also: test_license_detection_ties.py (what the matches ranked first
decide), test_license_detection_corpus.py (real licence files).
"""

import logging
from typing import cast
from unittest.mock import create_autospec, patch

import pytest
from licenseid import Detection, LicenseDetector

from pitloom.extract._license_rules import SINGLE_TEXT
from pitloom.extract._license_text_match import (
    LicenseTextReading,
    _several_licences,
    read_license_text,
    say_reading,
)
from pitloom.logging_config import CODE_ATTR

from ._license_rows import MPL, MPL_HEADER, NOTICE, Row, rows

_TWO = ["Apache-2.0", "MIT"]


@pytest.mark.parametrize(
    ("texts", "expected"),
    [
        (None, ()),
        ([], ()),
        (["MIT"], ()),  # one text: the answer stands
        (_TWO, tuple(_TWO)),
        (["MIT", "Apache-2.0", "MIT"], tuple(_TWO)),  # sorted, once each
        ("MIT Apache-2.0", ()),  # not a list
    ],
    ids=["none", "empty", "one", "two", "unsorted", "str"],
)
@pytest.mark.parametrize("matched", [True, False], ids=["matched", "unmatched"])
def test_several_texts_are_two_or_more(
    texts: object, expected: tuple[str, ...], matched: bool
) -> None:
    """A match carries the texts: LicenseID is not asked again. With no
    match (numpy's text of several licences) it is asked for them."""
    detector = create_autospec(LicenseDetector, instance=True)
    detector.texts.return_value = texts
    results = [{"expression": "MIT", "score": 1.0, "texts": texts}] if matched else []
    found = _several_licences(
        detector, "the input", cast(list[Detection], results), 0.85
    )
    assert found == expected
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
    several = tuple(texts) if len(texts) > 1 else ()
    found = expected if matched else None
    rule = SINGLE_TEXT if found else None
    assert reading == LicenseTextReading(found, several=several, rule=rule)


_BSD3 = ["BSD-3-Clause"]
_SEVERAL = LicenseTextReading(None, several=("Apache-2.0", "BSD-3-Clause"))
_NOTICE_READ = LicenseTextReading(None, notice="Apache-2.0")
_SEVERAL_CODE = "license-ambiguous/several-texts"


@pytest.mark.parametrize(
    ("written", "texts", "stated", "expected"),
    [
        # python-dateutil: an Apache 2.0 notice, then the whole BSD-3-Clause
        (NOTICE, _BSD3, None, _SEVERAL),
        (NOTICE, _BSD3, "Apache-2.0", _SEVERAL),
        (NOTICE, _BSD3, "BSD-3-Clause", _SEVERAL),
        # the whole text is the notice's own licence, or its twin
        (
            NOTICE,
            ["Apache-2.0"],
            None,
            LicenseTextReading("Apache-2.0", rule=SINGLE_TEXT),
        ),
        (MPL_HEADER, [MPL[1][0]], None, LicenseTextReading(None, notice="MPL-2.0")),
        # no whole text, or not a list: the notice alone
        (NOTICE, [], None, _NOTICE_READ),
        (NOTICE, "BSD-3-Clause", None, _NOTICE_READ),
        # ranked first is no fragment, or below the threshold: no notice
        (
            [("MIT", 1.0, None, 0.9)],
            _BSD3,
            None,
            LicenseTextReading("MIT", rule=SINGLE_TEXT),
        ),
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
    written: list[Row], texts: object, stated: str | None, expected: LicenseTextReading
) -> None:
    """A fragment ranked first beside the whole List text of a licence
    outside its text holds two licences: none, stated or not."""
    detector = create_autospec(LicenseDetector, instance=True)
    # a match carries the texts: LicenseID is not asked for them again
    detector.detect.return_value = [{**row, "texts": texts} for row in rows(written)]
    with patch(
        "pitloom.extract._license_text_match._get_detector", return_value=detector
    ):
        assert read_license_text("x " * 100, stated=stated) == expected
    detector.texts.assert_not_called()


def test_a_reading_with_no_licence_is_said_once_per_file(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One line per file and text: a ``WARNING:`` for several licences, an
    ``INFO:`` for a notice; a licence, or no reading, says nothing."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for reading, file in [
            (_SEVERAL, "LICENSE"),
            (_SEVERAL, "LICENSE"),  # the same file again: said once
            (_SEVERAL, "COPYING"),
            (_NOTICE_READ, "NOTICE"),
            (LicenseTextReading("MIT", rule=SINGLE_TEXT), "LICENSE.MIT"),
            (LicenseTextReading(None), "README"),
        ]:
            say_reading(reading, "the text", file)
    lines = [
        (r.levelname, getattr(r, CODE_ATTR), r.getMessage()) for r in caplog.records
    ]
    assert lines == [
        (
            "WARNING",
            _SEVERAL_CODE,
            f"FILE={name}: holds several licences "
            "(Apache-2.0, BSD-3-Clause); none concluded from it",
        )
        for name in ("LICENSE", "COPYING")
    ] + [
        (
            "INFO",
            "license-ambiguous/notice",
            "FILE=NOTICE: only a notice or fragment of Apache-2.0; not "
            "concluded without a stated licence that agrees",
        )
    ]
