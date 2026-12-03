# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""When LicenseID's matches decide a licence: when every match ranked
first has one text, a stated id among them wins, else the first unless the
input is only a fragment of its text; of several texts, a stated licence
wins unless the input is a fragment of its text. A text holding several
licence texts is no detection. Each decision names its rule.

See also: test_license_detection.py (detection, mocked),
test_license_detection_corpus.py (real licence files),
test_license_detection_several.py (a text of several licences).
"""

from typing import cast

import pytest
from licenseid import Detection

from pitloom.extract._license_rules import (
    SINGLE_TEXT,
    STATED_AGREES,
    STATED_TIE,
    STATED_TWIN,
    TEXT_VARIANT,
    VARIANT_DEFAULT,
)
from pitloom.extract._license_text_match import (
    _answer,
    _decide,
)

from ._license_rows import MPL as _MPL
from ._license_rows import MPL_HEADER as _MPL_HEADER
from ._license_rows import NOTICE as _NOTICE
from ._license_rows import Row as _Row
from ._license_rows import rows as _rows

_GPL2 = [
    ("GPL-2.0-only", 1.0, ["GPL-2.0-or-later"]),
    ("GPL-2.0-or-later", 1.0, ["GPL-2.0-only"]),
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
    ("rows", "stated", "rule"),
    [
        ([("MIT", 0.95, None)], None, SINGLE_TEXT),
        ([("MIT", 0.95, None)], "MIT", SINGLE_TEXT),  # no twin to pick
        (_GPL2, None, VARIANT_DEFAULT),
        (_GPL2, "GPL-2.0", VARIANT_DEFAULT),  # names neither twin
        (_GPL2, _GPL2_LATER, STATED_TWIN),
        (_GPL2, "GPL-2.0-only", STATED_TWIN),  # LicenseID's default, stated
        ([(_GPL2_LATER, 1.0, ["GPL-2.0-only"], 1.0, True)], None, TEXT_VARIANT),
        (
            [(_GPL2_LATER, 1.0, ["GPL-2.0-only"], 1.0, True)],
            "GPL-2.0-only",
            TEXT_VARIANT,
        ),
        (_NOTICE, "Apache-2.0", STATED_AGREES),
        # the notice states "or later": its own variant over the stated twin
        (_LGPL_NOTICE, "LGPL-2.1-only", TEXT_VARIANT),
        (_LGPL_NOTICE, "LGPL-2.1-or-later", STATED_AGREES),
        (_FRAGMENT, "Apache-2.0", STATED_TIE),
        (_NOTICE, None, None),  # a notice alone: none
        (_FRAGMENT, None, None),  # a tie: none
    ],
    ids=[
        "single",
        "single-stated",
        "twins",
        "twins-stated-neither",
        "twins-stated",
        "twins-stated-default",
        "text-variant",
        "text-variant-other-stated",
        "notice-stated",
        "lgpl-notice-twin-stated",
        "lgpl-notice-stated",
        "tie-stated",
        "notice",
        "tie",
    ],
)
def test_each_decision_names_its_rule(
    rows: list[_Row], stated: str | None, rule: str | None
) -> None:
    assert _decide(_rows(rows), 0.85, stated).rule == rule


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
        list[Detection],
        [
            {"expression": "MIT", "score": 1.0, "coverage": 0.5, "texts": texts},
            {"expression": "JSON", "score": 1.0, "coverage": 0.9, "texts": texts},
        ],
    )
    assert _answer(rows, 0.85, "MIT") == expected


def test_a_match_without_same_text_is_its_own_text_only() -> None:
    """``same_text`` absent (a tag or name match) or not a list."""
    rows = cast(
        list[Detection],
        [
            {"expression": "MIT", "score": 1.0, "same_text": "MIT-0"},
            {"expression": "MIT-0", "score": 1.0},
        ],
    )
    assert _answer(rows, 0.85, None) is None
    assert _answer(rows[:1], 0.85, None) == "MIT"
