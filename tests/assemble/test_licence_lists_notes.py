# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The notes of ``docs/licence-lists.md`` are what the readers do.

See also: tests/scripts/test_generate_licence_lists.py (the page is what the
table says).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.licence_list import LIST_READINGS
from pitloom.extract._license_detect import _license_from_citation_cff
from tests._code_records import coded
from tests._root_licence import MIT_TEXT, ROUTES, Sources, said

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_APACHE_TEXT = Path(__file__).parents[2].joinpath("LICENSE").read_bytes()


def _note(kind: str) -> str:
    note = LIST_READINGS[kind].note
    assert note is not None
    return note


def test_a_license_is_compared_with_the_expression(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    assert "beside a `License-Expression` too" in _note("core-metadata-license")
    headers = "License-Expression: MIT\nLicense: Apache-2.0\n"
    found = said(ROUTES["sdist"](tmp_path, Sources("", headers, {})))
    assert (found.declared, found.concluded) == (["MIT"], [])
    assert "metadata-conflict" in [code for code, _ in coded(caplog)]


@pytest.mark.parametrize(
    ("value", "read"),
    [
        ("license: MIT OR ISC\n", None),
        ("license:\n- MIT OR ISC\n- Apache-2.0\n", "MIT OR ISC OR Apache-2.0"),
        ("license: MIT, ISC\n", None),
        ("license: MIT/ISC\n", "MIT OR ISC"),
        ("license: MIT/Foo\n", None),
        ("license: mit/isc\n", None),
    ],
)
def test_what_a_citation_file_gives(value: str, read: str | None) -> None:
    assert "only as an item of a list" in _note("citation-cff")
    assert "`mit/apache-2.0` is not" in _note("slash-in-one-value")
    assert _license_from_citation_cff(value.encode()) == read


@pytest.mark.parametrize("value", ["mit/apache-2.0", "MIT/Foo"])
def test_a_slash_that_is_no_choice_is_one_text(tmp_path: Path, value: str) -> None:
    sources = Sources(f'license = {{text = "{value}"}}\n', "", {})
    assert said(ROUTES["directory"](tmp_path, sources)).declared == [value]


def test_a_file_of_several_texts_gives_none(tmp_path: Path) -> None:
    assert "several licences gives none" in _note("licence-files")
    files = {"LICENSE": _APACHE_TEXT + b"\n\n" + MIT_TEXT}
    assert said(ROUTES["directory"](tmp_path, Sources("", "", files))).declared == []
