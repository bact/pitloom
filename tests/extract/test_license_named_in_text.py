# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a licence file in words of its own names the licence stated beside it.

See also: test_license_own_words.py (what else such a file may say).
"""

from __future__ import annotations

import re
import time
from pathlib import Path

import pytest

from pitloom.extract._license_named_in_text import names_one_of_licences
from pitloom.extract._license_own_words import tells_licence_beside

_PAGE = Path(__file__).parents[2] / "docs" / "licence-files.md"

_NOTICE_GPL2 = (
    "Released under the GNU General Public License as published by the Free Software "
    "Foundation, either version 2 or (at your option) any later version."
)

#: The licence, and texts that name it.
_NAMES: list[tuple[str, str]] = [
    ("LGPL-3.0-only", "Released under the GNU Lesser GPL v3."),
    ("Apache-2.0", "Licensed under the Apache License, Version 2.0."),
    ("Apache-2.0", "Licensed under version 2.0 of the Apache License."),
    ("Apache-2.0", "Licensed under the Apache License."),
    ("GPL-3.0-only", "Licensed under the GNU General Public License, version 3."),
    ("GPL-3.0-only", "Licensed under the GNU General Public License v3."),
    (
        "LGPL-2.1-only",
        "Licensed under the GNU Lesser General Public License, version 2.1.",
    ),
    ("MPL-2.0", "Licensed under the Mozilla Public License 2.0."),
    ("MPL-2.0", "Licensed under the MPL 2.0."),
    ("CC-BY-4.0", "Licensed under Creative Commons Attribution 4.0 International."),
    (
        "CC-BY-SA-4.0",
        "Licensed under Creative Commons Attribution-ShareAlike 4.0 International.",
    ),
    ("MIT", "Licensed under the MIT license. It comes with no warranty."),
    ("MIT", "This is MIT software."),
    ("BSD-3-Clause", "Released under the BSD license."),
    ("Python-2.0", "Python License, Version 2."),
    ("Apache-2.0", "Copyright 2020 Acme\n\nApache License 2020"),
    (
        "GPL-3.0-or-later",
        "Licensed under the GNU General Public License version 3 or later.",
    ),
    ("GPL-2.0-only", "Licensed under the GNU General Public License version 2 only."),
    (
        "GPL-2.0-or-later",
        _NOTICE_GPL2,
    ),
    ("GPL-3.0", "Licensed under the GNU GPL, version 3."),
    (
        "AGPL-3.0-only",
        "Licensed under the GNU Affero General Public License (AGPL), ver. 3.",
    ),
    ("EPL-2.0 OR GPL-2.0-only", "Licensed under the Eclipse Public License v2.0."),
]
#: The licence, and texts that deny it, or name another or another version of it.
_NAMES_ANOTHER: list[tuple[str, str]] = [
    ("Apache-2.0", "Copyright (c) 2020 Ann Example, Apache\n\nAsk."),
    ("MIT", "This is not under the MIT license."),
    ("MIT", "This software is not MIT licensed."),
    ("MIT", "The licence is no longer MIT."),
    ("Apache-2.0", "This is not under Apache-2.0."),
    ("Apache-2.0", "Licensed under the Apache License, Version 1.1."),
    ("Apache-2.0", "Licensed under version 1.1 of the Apache License."),
    ("GPL-3.0-only", "Licensed under the GNU General Public License, version 2."),
    ("GPL-3.0-only", "Licensed under the GNU General Public License v. 2."),
    ("GPL-3.0-only", "Licensed under the GNU General Public License (GPL) version 2."),
    (
        "LGPL-3.0-only",
        "Licensed under the GNU Lesser General Public License, version 2.1.",
    ),
    ("MPL-2.0", "Licensed under the Mozilla Public License 1.1."),
    (
        "CC-BY-4.0",
        "Licensed under Creative Commons Attribution-NoDerivatives 4.0 International.",
    ),
    (
        "CC-BY-4.0",
        "Licensed under Creative Commons Attribution-ShareAlike 4.0 International.",
    ),
    ("CC-BY-4.0", "Licensed under Creative Commons Attribution 3.0 Unported."),
    ("BSD-3-Clause", "This is not under the BSD license."),
    ("MIT", "This isn't MIT."),
    ("Apache-2.0", "Licensed under Apache 1.1."),
    ("GPL-3.0-only", "Licensed under GPLv2."),
    ("GPL-3.0-only", "Licensed under the GPL version 2."),
    ("GPL-3.0-only", "This is under the GNU GPL, version 2."),
    ("MPL-2.0", "Released under the MPL, version 1.1."),
    ("GPL-3.0-only", "Licensed under the GNU GPL version 3 or later."),
    (
        "GPL-3.0-only",
        "Licensed under the GNU General Public License version 3 or later.",
    ),
    ("BSD-3-Clause", "Released under the BSD 2-clause license."),
    (
        "GPL-3.0-or-later",
        "Licensed under the GNU General Public License version 3 only.",
    ),
    (
        "GPL-3.0-or-later",
        _NOTICE_GPL2,
    ),
    (
        "GPL-3.0-only",
        "Licensed under the GNU Affero General Public License (AGPL), ver. 3.",
    ),
]


@pytest.mark.parametrize(
    ("licence", "text", "expected"),
    [(*row, True) for row in _NAMES] + [(*row, False) for row in _NAMES_ANOTHER],
)
def test_what_names_the_licence(licence: str, text: str, expected: bool) -> None:
    assert names_one_of_licences(text, [licence]) is expected


def test_the_table_of_the_page() -> None:
    """Each row of docs/licence-files.md that shows a text."""
    page = _PAGE.read_text(encoding="utf-8")
    table = page.partition("| The `LICENSE` beside a stated `MIT` |")[2]
    rows = re.findall(r"^\| `([^`]+)`.* \| (.+) \|$", table.partition("\n\n")[0], re.M)
    assert len(rows) >= 8
    for text, concluded in rows:
        told = tells_licence_beside(text, ["MIT"], [])
        assert told is (concluded == "`MIT`"), text


def test_the_bounds_of_what_is_asked() -> None:
    name = "Released under the BSD license"
    assert names_one_of_licences(f"{name}. Ask Ann.", ["BSD-3-Clause"])
    far = " ".join(["BSD"] * 40)
    assert not names_one_of_licences(f"{far} {name}. Ask Ann.", ["BSD-3-Clause"])
    many = "".join(f"BSD part {n}. " for n in range(60))
    assert not names_one_of_licences(f"{many}{name}.", ["BSD-3-Clause"])


@pytest.mark.parametrize(
    "unit", ["apache license ", "v 1 1 ", "a.", "\n", "\n ", ", version ", "not "]
)
def test_a_long_text_takes_no_longer(unit: str) -> None:
    """A bound far above what it takes, and far below what a second scan from each
    of its places does."""
    start = time.monotonic()
    names_one_of_licences(unit * (200_000 // len(unit)), ["Apache-2.0"])
    assert time.monotonic() - start < 10
