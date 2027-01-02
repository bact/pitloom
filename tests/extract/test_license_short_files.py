# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The short licence files that projects write, each beside the licence they state.

See also: test_license_own_words.py (what such a file may say) and
test_license_notices_in_use.py (the notices of the licences).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.extract._license_words_beside import tells_licence_beside
from pitloom.logging_config import CODE_ATTR
from tests._root_licence import ROUTES, Said, Sources, folded, said

pytestmark = pytest.mark.platform

_LGPL = "GNU LESSER GENERAL PUBLIC LICENSE"
_CC = "https://creativecommons.org/licenses"
_IN_USE = "You may not use this {} except in compliance with the Licence."


@pytest.mark.parametrize(
    ("licence", "text"),
    [
        ("AGPL-3.0-or-later", "https://www.gnu.org/licenses/agpl-3.0.html"),
        ("BSL-1.0", "http://www.boost.org/LICENSE_1_0.txt"),
        ("CC-BY-4.0", f"{_CC}/by/4.0/"),
        ("CC-BY-NC-4.0", f"{_CC}/by-nc/4.0/"),
        ("EUPL-1.2", "https://eupl.eu/1.2/en/"),
        ("PSF-2.0", "https://docs.python.org/3/license.html"),
        ("Unlicense", "https://unlicense.org"),
        ("WTFPL", "http://www.wtfpl.net/"),
    ],
)
def test_the_page_of_a_licence_names_it(licence: str, text: str) -> None:
    for form in ("{}", "Copyright (c) 2020 Ann\n{}\n", "License: {}.", "See <{}>."):
        assert tells_licence_beside(form.format(text), [licence], []), form
        assert not tells_licence_beside(form.format(text), ["ISC"], []), form


@pytest.mark.parametrize(
    ("licence", "text", "expected"),
    [
        ("BSD-3-Clause", "This project uses the BSD 3-Clause License.", True),
        (
            "BSD-3-Clause",
            "By a BSD 3-Clause license that is in LICENSE.",
            True,
        ),
        (
            "BSD-3-Clause",
            "By a BSD 2-Clause license that is in LICENSE.",
            False,
        ),
        ("Apache-2.0", "Use of this is governed by the Apache 2.0 license.", True),
        ("Apache-2.0", "Use of this is governed by the Apache 1.1 license.", False),
        ("0BSD", "Zero-Clause BSD", True),
        ("BSD-3-Clause", "Zero-Clause BSD", False),
        ("LGPL-2.0-only", _LGPL, True),
        ("LGPL-2.0-only", f"{_LGPL}\nVersion 2.1, February 1999", False),
        ("LGPL-3.0-only", "GNU LIBRARY GENERAL PUBLIC LICENSE\nVersion 2", False),
        ("GPL-2.0-only", _LGPL, False),
        ("EUPL-1.2", f"Under the EUPL-1.2. {_IN_USE.format('work')}", True),
        ("EUPL-1.2", f"Under the EUPL-1.2. {_IN_USE.format('source code')}", True),
        ("EUPL-1.2", "EUPL-1.2. You may not use this work.", False),
        (
            "EUPL-1.2",
            "EUPL-1.2. You may not use this work except in compliance with our rules.",
            False,
        ),
        (
            "Unlicense",
            "This is free and unencumbered software released into the public domain.",
            True,
        ),
    ],
)
def test_what_a_short_file_says(licence: str, text: str, expected: bool) -> None:
    assert tells_licence_beside(text, [licence], []) is expected


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("text", "trove", "expected"),
    [
        ("Copyright 2020 Ann Lee. MIT License.", "MIT License", "MIT"),
        (
            "Boost Software License - Version 1.0 - August 17th, 2003",
            "Boost Software License 1.0 (BSL-1.0)",
            "BSL-1.0",
        ),
        (_LGPL, "GNU Lesser General Public License v2 (LGPLv2)", "LGPL-2.0-only"),
        ("Ask for more, no copies.", "MIT License", None),
    ],
    ids="notice title lesser limit".split(),
)
def test_a_line_in_the_file_that_the_metadata_names(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    text: str,
    trove: str,
    expected: str | None,
) -> None:
    """It is a file's text, not a value with more than the name of the licence."""
    trove = f"License :: OSI Approved :: {trove}"
    sources = Sources(
        f'license = {{file = "LICENSE"}}\nclassifiers = ["{trove}"]\n',
        f"{folded(text.encode())}Classifier: {trove}\n",
        {"LICENSE": f"{text}\n".encode()},
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    if expected is not None:
        assert (found.concluded, found.conflicts) == ([expected], [])
    else:
        assert found.concluded == []
        assert any(one.levelno == logging.WARNING for one in caplog.records)


@pytest.mark.parametrize("route", ROUTES)
def test_a_name_that_is_the_value_and_the_file(tmp_path: Path, route: str) -> None:
    name = "GNU AGPLv3"
    sources = Sources(
        f'license = {{text = "{name}"}}\n',
        f"License: {name}\n",
        {"LICENSE": f"{name}\n".encode()},
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert (found.concluded, found.conflicts) == (["AGPL-3.0-only"], [])


@pytest.mark.parametrize("route", ROUTES)
def test_a_name_in_the_file_that_the_metadata_names(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str
) -> None:
    """``GPL`` is a value there, and its conflict is said as it is recorded."""
    trove = "License :: OSI Approved :: MIT License"
    sources = Sources(
        f'license = {{file = "LICENSE"}}\nclassifiers = ["{trove}"]\n',
        f"License: GPL\nClassifier: {trove}\n",
        {"LICENSE": b"GPL\n"},
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    assert found == Said(["GPL"], [], None, [["GPL", "MIT"]])
    lines = [one for one in caplog.records if one.levelno == logging.WARNING]
    assert [getattr(one, CODE_ATTR) for one in lines] == ["metadata-conflict"]
