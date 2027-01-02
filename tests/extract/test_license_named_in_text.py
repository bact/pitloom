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
from pitloom.extract._license_words_beside import tells_licence_beside

_PAGE = Path(__file__).parents[2] / "docs" / "licence-files.md"

_NOTICE_GPL2 = (
    "Released under the GNU General Public License as published by the Free Software "
    "Foundation, either version 2 or (at your option) any later version."
)

#: The licence, and texts that name it.
_NAMES: list[tuple[str, str]] = [
    # the name in the licence list, with words that deny or limit, whole
    ("CC-BY-3.0-AT", "Under Creative Commons Attribution 3.0 Austria. Ask Ann."),
    ("CC-BY-NC-4.0", "Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)"),
    (
        "MPL-2.0-no-copyleft-exception",
        "Under the Mozilla Public\n * License 2.0 (no copyleft exception). Ask.",
    ),
    ("BSD-3-Clause-No-Nuclear-License", "BSD 3-Clause No Nuclear License. Ask Ann."),
    ("MIT-0", "Licensed under the MIT No Attribution license. Ask Ann."),
    ("CC-BY-NC-4.0", "Under Creative Commons Attribution Non Commercial 4.0. Ask."),
    ("PolyForm-Noncommercial-1.0.0", "PolyForm Noncommercial License 1.0.0. Ask."),
    ("Zlib", "Released under the zlib/libpng license."),
    ("LGPL-3.0-only", "Acme is under the GNU Lesser GPL v3. Ask Ann."),
    ("GPL-3.0-or-later", "This software is released under the GPLv3+. Ask."),
    ("LGPL-2.1-or-later", "Under LGPL (>= 2.1). Ask Ann."),
    ("GPL-3.0-only", "C++ code, with CC-BY-4.0 data, under GPLv3. Ask."),
    ("MIT", "Under the MIT License, which is compatible with the GPLv3. Ask."),
    ("GPL-3.0-only", "GPLv3 only, no later version"),
    ("BSD-3-Clause", "A simplified parser. Released under the BSD license."),
    ("CC-BY-NC-4.0", "Under Creative Commons Attribution Non-Commercial 4.0. Ask."),
    ("BSD-2-Clause", "Under the BSD license (Simplified)."),
    ("BSD-3-Clause", "Under the BSD license (three-clause)."),
    (
        "CC-BY-SA-4.0",
        "This work is licensed under the Creative Commons "
        "Attribution-ShareAlike 4.0 International License. To view a copy, "
        "visit http://creativecommons.org/licenses/by-sa/4.0/.",
    ),
    (
        "EPL-1.0 OR GPL-2.0-only",
        "Under the Eclipse Public License 1.0 or the GNU General Public License 2.0.",
    ),
    ("Apache-2.0", "Acme version 3.1 is under the Apache License 2.0."),
    ("Apache-2.0", "Acme 3 is licensed under Apache-2.0."),
    (
        "LGPL-2.1-or-later",
        "Under the GNU Lesser General Public License, version 2.1 or later.",
    ),
    ("GPL-3.0-only", "Under the GPL, version 3, all of it."),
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
    ("GPL-2.0-or-later", _NOTICE_GPL2),
    ("GPL-3.0", "Licensed under the GNU GPL, version 3."),
    (
        "AGPL-3.0-only",
        "Licensed under the GNU Affero General Public License (AGPL), ver. 3.",
    ),
    ("EPL-2.0 OR GPL-2.0-only", "Licensed under the Eclipse Public License v2.0."),
]
#: The licence, and texts that deny it, or name another or another version of it.
_NAMES_ANOTHER: list[tuple[str, str]] = [
    ("MIT-0", "Licensed under the MIT License. Ask Ann."),
    ("CC-BY-4.0", "Attribution-NonCommercial 4.0 International"),
    ("MIT", "Licensed under the MIT No Attribution license."),
    ("MIT-0", "This is no longer under the MIT No Attribution license."),
    ("Zlib", "Released under the libpng license."),
    (
        "GPL-3.0-only",
        "Under the GNU General Public License v3 of the Free Software Foundation, or "
        "any later version.",
    ),
    (
        "LGPL-3.0-only",
        "Under the GNU Lesser General Public License. That is the Lesser GPL v2.1.",
    ),
    ("MIT", "It is licensed without MIT."),
    ("MIT", "Neither MIT applies."),
    (
        "GPL-3.0-only",
        "Acme is under the GNU General Public License (version 2). Ask Ann.",
    ),
    ("GPL-3.0-only", "Under the GNU General Public License (v2). Ask."),
    ("GPL-3.0-only", "Under the GNU General Public License (GPLv2). Ask."),
    ("GPL-3.0-only", "Under the GNU General Public License, v2. Ask."),
    ("GPL-3.0-only", "Under the GPL (version 2). Ask."),
    ("Apache-2.0", "Apache License, v1.1"),
    ("MPL-2.0", "Mozilla Public License (MPL) v1.1"),
    ("EPL-2.0", "Under the EPL, v1.0."),
    ("BSD-3-Clause", "Under the BSD license (2-clause)."),
    ("BSD-3-Clause", "Under the BSD license (Simplified)."),
    ("BSD-2-Clause", "Under the new BSD license."),
    ("GPL-3.0-only", "Under the GPL v3 (or later)."),
    ("GPL-3.0-only", "This software is released under the GPLv3+. Ask."),
    ("GPL-3.0-only", "Under the GPL (v3 +). Ask."),
    ("GPL-3.0-only", "Under the GNU GPL 3 plus. Ask."),
    ("GPL-3.0-only", "Under the GPL (>= 3.0). Ask."),
    ("GPL-3.0-only", "Acme is compatible with GPLv3. Ask."),
    ("GPL-3.0-only", "Under the GPLv3 or, at your option, any later version."),
    (
        "GPL-3.0-only",
        "Under the GNU General Public License, version 3, or (at your option) "
        "any later version.",
    ),
    ("GPL-3.0-only", "Under GPL-3.0, or any later version."),
    ("GPL-3.0-or-later", "Under the GPLv3, only."),
    (
        "GPL-3.0-only",
        "Acme is distributed under the GNU General Public License, version 2. "
        "See the GNU General Public License for more details.",
    ),
    (
        "GPL-3.0-only",
        "It is under the GNU General Public License as published by the FSF; "
        "either version 2 of the License, or any later version.",
    ),
    (
        "CC-BY-SA-4.0",
        "This work is licensed under the Creative Commons "
        "Attribution-ShareAlike 3.0 Unported License.",
    ),
    ("LGPL-3.0-only", "Under the GNU Lesser GPL v2.1."),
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
    ("GPL-3.0-or-later", _NOTICE_GPL2),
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
    "unit",
    [
        "apache license ",
        "v 1 1 ",
        "a.",
        "\n",
        "\n ",
        ", version ",
        "; ",
        "gpl or later ",
    ],
)
def test_a_long_text_takes_no_longer(unit: str) -> None:
    """A bound far above what it takes, and far below what a second scan from each
    of its places does."""
    start = time.monotonic()
    names_one_of_licences(unit * (200_000 // len(unit)), ["Apache-2.0", "GPL-3.0-only"])
    assert time.monotonic() - start < 10
