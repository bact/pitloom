# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each route reads a licence file that is an HTML page, and each of two licence files
whose names differ only in case.

See also: tests/extract/test_license_file_names.py (the names).
"""

from __future__ import annotations

import html
import logging
from pathlib import Path

import pytest

from pitloom.extract._license_file_name import pick_license_names
from tests._code_records import coded
from tests._root_licence import APACHE_TEXT, MIT_TEXT, ROUTES, Sources, said

pytestmark = pytest.mark.platform  # files written and read

_LIMIT = b"\n\nNot for commercial use.\n"


def _page(text: bytes) -> bytes:
    """*text* as a page of a website, with its menu and its foot."""
    parts = (html.escape(part) for part in text.decode().split("\n\n"))
    body = "".join(f"<p>{part}</p>\n" for part in parts)
    menu = '<nav><a href="/">Home</a> <a href="/docs">Documentation</a></nav>'
    style = "<style>p { margin: 0 }</style>"
    page = f"<html><head>{style}</head><body>{menu}{body}<p>Built with Acme.</p>"
    return f"<!DOCTYPE html>{page}</body></html>".encode()


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("files", "concluded"),
    [
        ({"LICENSE.html": _page(MIT_TEXT)}, ["MIT"]),
        ({"LICENSE": MIT_TEXT, "LICENSE.html": _page(MIT_TEXT)}, ["MIT"]),
        ({"LICENSE.html": _page(MIT_TEXT + _LIMIT)}, []),
    ],
    ids=["alone", "copy", "limit"],
)
def test_a_page(
    tmp_path: Path, route: str, files: dict[str, bytes], concluded: list[str]
) -> None:
    listed = "".join(f"License-File: {name}\n" for name in files)
    found = said(ROUTES[route](tmp_path, Sources("", listed, files)))
    assert found.concluded == concluded


@pytest.mark.parametrize("route", ROUTES)
def test_two_names_that_differ_in_case(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str
) -> None:
    (tmp_path / "Case").write_bytes(b"")
    if (tmp_path / "case").exists():
        pytest.skip("needs a file system that tells the case")
    files = {"LICENSE": MIT_TEXT, "license": APACHE_TEXT}
    listed = "License-File: LICENSE\nLicense-File: license\n"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, Sources("", listed, files)))
    assert (found.declared, found.concluded) == (["Apache-2.0", "MIT"], [])
    told = [code for code, _ in coded(caplog)]
    assert told.count("license-conflict/license-file") == 1


@pytest.mark.parametrize(
    ("names", "listed", "picked"),
    [
        (["license", "LICENSE", "License"], [], ["LICENSE", "License", "license"]),
        (["license", "LICENSE"], ["license"], ["license", "LICENSE"]),
        (["license-mit", "LICENSE-MIT"], [], ["LICENSE-MIT", "license-mit"]),
        (
            ["license-mit", "LICENSE-MIT"],
            ["license-mit"],
            ["license-mit", "LICENSE-MIT"],
        ),
        (["Legal.txt", "legal.txt"], ["legal.txt"], ["legal.txt"]),
    ],
    ids="plain plain-listed other other-listed listed-only".split(),
)
def test_the_order_of_such_names(
    names: list[str], listed: list[str], picked: list[str]
) -> None:
    for given in (names, names[::-1]):
        assert pick_license_names(given, listed) == picked
