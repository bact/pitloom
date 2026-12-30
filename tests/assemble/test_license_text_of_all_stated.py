# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One licence file with the texts of several licences, beside a licence stated:
it agrees when it holds the text of each the metadata states, on each route.

See also: test_root_licences.py (the other cases) and
test_license_several_level.py (the level of its line).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from tests._code_records import coded
from tests._root_licence import (
    APACHE_TEXT,
    LGPL_TEXT,
    MIT_TEXT,
    ROUTES,
    Said,
    Sources,
    folded,
    said,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
_SEVERAL = MIT_TEXT + b"\n\n" + APACHE_TEXT


def _stated(value: str) -> tuple[str, str]:
    return f'license = "{value}"\n', f"License-Expression: {value}\n"


_CASES: dict[str, tuple[Sources, Said]] = {
    # The text of all that is stated, and one of code the package bundles.
    "several-texts-one-stated": (
        Sources(*_stated("MIT"), {"LICENSE": _SEVERAL}),
        Said(["MIT"], ["MIT"], "sole-statement", [["Apache-2.0", "MIT"]]),
    ),
    "several-texts-all-stated": (
        Sources(*_stated("MIT AND Apache-2.0"), {"LICENSE": _SEVERAL}),
        Said(["Apache-2.0 AND MIT"], ["Apache-2.0 AND MIT"], "sole-statement", []),
    ),
    "several-texts-one-stated-of-two": (
        Sources(*_stated("MIT AND ISC"), {"LICENSE": _SEVERAL}),
        Said(["ISC AND MIT"], [], None, [["Apache-2.0", "ISC AND MIT"]]),
    ),
    "several-texts-a-variant-stated": (
        Sources(
            *_stated("LGPL-2.1-or-later"),
            {"LICENSE": LGPL_TEXT + b"\n\n" + APACHE_TEXT},
        ),
        Said(
            ["LGPL-2.1-or-later"],
            ["LGPL-2.1-or-later"],
            "sole-statement",
            [["Apache-2.0", "LGPL-2.1-or-later"]],
        ),
    ),
    # Another file differs still.
    "several-texts-and-another-file": (
        Sources(*_stated("MIT"), {"LICENSE": _SEVERAL, "LICENSE-APACHE": APACHE_TEXT}),
        Said(["Apache-2.0", "MIT"], [], None, [["Apache-2.0", "MIT"]]),
    ),
}


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("case", _CASES)
def test_a_file_agrees_when_it_holds_all_that_is_stated(
    tmp_path: Path, case: str, route: str
) -> None:
    sources, expected = _CASES[case]
    assert said(ROUTES[route](tmp_path, sources)) == expected


@pytest.mark.parametrize("route", ROUTES)
def test_a_file_table_of_several_texts_is_said(
    tmp_path: Path, route: str, caplog: pytest.LogCaptureFixture
) -> None:
    sources = Sources(
        'license = {file = "LICENSE"}\n', folded(_SEVERAL), {"LICENSE": _SEVERAL}
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert said(ROUTES[route](tmp_path, sources)).concluded == []
    assert [c for c, _ in coded(caplog)].count("license-ambiguous/several-texts") == 1


_CHANGED_MIT = MIT_TEXT.replace(b"free of charge", b"for a small fee")
_GPL2 = (FIXTURES / "license-texts" / "pylint-4.1.1-LICENSE").read_bytes()
_CHANGED_GPL2 = _GPL2.replace(b"verbatim copies", b"altered copies")


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("stated", "text", "concluded"),
    [
        ("MIT", _CHANGED_MIT + b"\n\n" + APACHE_TEXT, []),
        ("MIT OR Apache-2.0", _CHANGED_MIT + b"\n\n" + APACHE_TEXT, []),
        # the changed text is of code the package bundles
        ("Apache-2.0", _CHANGED_MIT + b"\n\n" + APACHE_TEXT, ["Apache-2.0"]),
        # List texts have the ids of the variants alone
        ("GPL-2.0-only", MIT_TEXT + b"\n\n" + _CHANGED_GPL2, []),
        ("GPL-2.0-only", MIT_TEXT + b"\n\n" + _GPL2, ["GPL-2.0-only"]),
    ],
    ids=["one-stated", "one-of-two-stated", "bundled", "bare-id", "bare-id-whole"],
)
def test_a_changed_text_of_a_licence_stated_is_a_near_miss(
    tmp_path: Path,
    route: str,
    stated: str,
    text: bytes,
    concluded: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    sources = Sources(*_stated(stated), {"LICENSE": text})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert said(ROUTES[route](tmp_path, sources)).concluded == concluded
    code = "several-texts" if concluded else "near-miss"
    assert [c for c, _ in coded(caplog)].count(f"license-ambiguous/{code}") == 1
