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


_TEXTS = FIXTURES / "license-texts"
_LGPL21 = (_TEXTS / "astroid-4.3.2-LICENSE").read_bytes()
_LGPL3 = (_TEXTS / "fickling-0.1.13-LICENSE").read_bytes()
_MIT_0 = MIT_TEXT.replace(
    MIT_TEXT[MIT_TEXT.index(b", subject to") : MIT_TEXT.index(b"THE SOFTWARE IS")],
    b".\n\n",
)
_REDISTRIBUTION = b"""Copyright (c) 2020 %s
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are
met:

%s
THIS SOFTWARE IS PROVIDED BY THE %s "AS IS" AND ANY
EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE %s BE LIABLE FOR
ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
"""
_TWO = (
    b"%s Redistributions of source code must retain the above copyright notice,\n"
    b"   this list of conditions and the following disclaimer.\n"
    b"%s Redistributions in binary form must reproduce the above copyright notice,\n"
    b"   this list of conditions and the following disclaimer in the documentation\n"
    b"   and/or other materials provided with the distribution.\n"
)
_BSD2 = _REDISTRIBUTION % (
    b"Ann Example",
    _TWO % (b"1.", b"2."),
    b"AUTHOR AND CONTRIBUTORS",
    b"AUTHOR OR CONTRIBUTORS",
)
_BSD3 = _REDISTRIBUTION % (
    b"Acme Inc.",
    _TWO
    % (b"   *", b"   *")
    + b"   * Neither the name of Acme Inc. nor the names of its contributors may be\n"
    b"   used to endorse or promote products derived from this software without\n"
    b"   specific prior written permission.\n",
    b"COPYRIGHT HOLDERS AND CONTRIBUTORS",
    b"COPYRIGHT OWNER OR CONTRIBUTORS",
)


@pytest.mark.parametrize("is_changed", [False, True], ids=["whole", "changed"])
@pytest.mark.parametrize("is_first", [False, True], ids=["after", "before"])
@pytest.mark.parametrize(
    ("stated", "text", "term", "beside"),
    [
        ("LGPL-3.0-only", _LGPL3, b"convey a covered work", _GPL2),
        ("LGPL-3.0-or-later", _LGPL3, b"convey a covered work", _LGPL21),
        ("BSD-2-Clause", _BSD2, b"with or without", _BSD3),
        ("MIT-0", _MIT_0, b"free of charge", _GPL2),
    ],
    ids=["GPL-LGPL", "LGPL-LGPL", "BSD", "MIT-0"],
)
def test_the_text_beside_one_does_not_change_it(  # pylint: disable=too-many-arguments
    tmp_path: Path,
    *,
    stated: str,
    text: bytes,
    term: bytes,
    beside: bytes,
    is_first: bool,
    is_changed: bool,
) -> None:
    own = text.replace(term, b"for a small fee")
    assert own != text
    pair = [own if is_changed else text, beside]
    file = b"\n\n".join(pair if is_first else reversed(pair))
    sources = Sources(*_stated(stated), {"LICENSE": file})
    found = said(ROUTES["directory"](tmp_path, sources))
    assert found.concluded == ([] if is_changed else [stated])


@pytest.mark.parametrize("is_changed", [False, True], ids=["whole", "changed"])
@pytest.mark.parametrize("is_first", [False, True], ids=["after", "before"])
def test_two_like_texts_beside_one_do_not_change_it(
    tmp_path: Path, is_first: bool, is_changed: bool
) -> None:
    own = _BSD2.replace(b"with or without", b"without") if is_changed else _BSD2
    texts = [own, _BSD3, _BSD3.replace(b"Acme Inc.", b"Beta Org")]
    file = b"\n\n".join(texts if is_first else reversed(texts))
    sources = Sources(*_stated("BSD-2-Clause"), {"LICENSE": file})
    found = said(ROUTES["directory"](tmp_path, sources))
    assert found.concluded == ([] if is_changed else ["BSD-2-Clause"])
