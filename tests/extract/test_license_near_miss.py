# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A match over the gate whose text LicenseID does not find whole in the file
(``texts``) is a near miss.

See also: tests/extract/test_license_statement.py (every other outcome),
tests/extract/test_license_statement_licenseid.py (with LicenseID itself) and
tests/extract/test_license_notice.py (what blocks a conclusion).
"""

from __future__ import annotations

import pytest
from licenseid import Detection

from pitloom.extract._license_statement import (
    ID,
    NEAR_MISS,
    NOTICE,
)
from tests.extract.license_statement_rows import read_rows, row, twins

_NO_TEXTS = {"variant_stated": False, "texts": None}


@pytest.mark.parametrize(
    ("rows", "outcome", "named"),
    [
        ([row("MIT")], ID, "MIT"),
        ([row("MIT", texts=None)], NEAR_MISS, "MIT"),
        ([row("MIT", texts=[])], NEAR_MISS, "MIT"),
        ([row("AFL-2.0", texts=["MIT"])], NEAR_MISS, "AFL-2.0"),
        # the texts may name the other id of one text
        ([row("X11", same_text=["ICU"], texts=["ICU"])], ID, "X11"),
        (twins("GPL-3.0"), ID, "GPL-3.0"),
        # a guessed variant is not named
        (twins("GPL-3.0", texts=None), NEAR_MISS, "GPL-3.0"),
        ([row("GPL-3.0-only", 0.8, **_NO_TEXTS)], NEAR_MISS, "GPL-3.0"),
        # one no bare id names keeps LicenseID's
        (
            [row("GFDL-1.3-no-invariants-only", 1.0, **_NO_TEXTS)],
            NEAR_MISS,
            "GFDL-1.3-no-invariants-only",
        ),
        # compared with no text: a name, a sentence that offers two licences
        ([row("MIT", method="name", texts=None)], ID, "MIT"),
        (
            [row("MIT OR Unlicense", similarity=None, coverage=None, texts=None)],
            ID,
            "MIT OR Unlicense",
        ),
    ],
    ids=[
        *("whole", "none", "empty", "another", "same-text"),
        *("gnu", "gnu-changed", "gnu-under", "no-bare-id", "name", "offer"),
    ],
)
def test_a_text_not_found_whole_is_a_near_miss(
    monkeypatch: pytest.MonkeyPatch,
    rows: list[Detection],
    outcome: str,
    named: str,
) -> None:
    found = read_rows(monkeypatch, rows)
    assert found.outcome == outcome
    is_id = outcome == ID
    assert found.expression == (named if is_id else None)
    assert found.candidates == (() if is_id else (named,))


_OFFER = row("MIT OR ISC", 0.92, similarity=None, coverage=None, texts=None)


@pytest.mark.parametrize(
    ("offer", "words", "outcome"),
    [
        (_OFFER, 100, ID),
        (_OFFER, 101, NEAR_MISS),
        # the text of one is found whole
        ({**_OFFER, "texts": ["MIT"]}, 101, ID),
        # no offer: an id, which has no similarity either; a fragment
        ({**_OFFER, "method": "id"}, 101, ID),
        (row("MIT", similarity=1.0, coverage=0.1, texts=None), 101, NOTICE),
    ],
    ids=["short", "long", "whole", "id", "fragment"],
)
def test_an_offer_long_enough_to_hold_a_changed_text_is_a_near_miss(
    monkeypatch: pytest.MonkeyPatch, offer: Detection, words: int, outcome: str
) -> None:
    """A sentence that offers licences is compared with no text, so that of one
    below it goes unseen."""
    found = read_rows(monkeypatch, [offer], text="word " * words)
    assert found.outcome == outcome
