# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file of one sentence, an offer with a changed text beside it, and a
text of the metadata that names no one licence.

See also: test_root_licences.py (the licences declared and concluded) and
test_license_text_of_all_stated.py (a file of several texts beside one stated).
"""

from __future__ import annotations

import logging
from dataclasses import replace
from pathlib import Path

import pytest

from pitloom.core.license_text_ref import same_words
from pitloom.extract import _license_offer
from pitloom.extract._license_root_files import Outcome
from pitloom.extract._license_root_metadata_text import say_metadata_text
from pitloom.extract._license_root_read import metadata_read
from pitloom.extract._license_statement import TIE
from pitloom.extract.project import read_project
from pitloom.logging_config import CODE_ATTR, detail_lines
from pitloom.messages.files import Cap
from tests import _installed_dependency as installed
from tests._root_licence import (
    APACHE_TEXT,
    LGPL_TEXT,
    MIT_TEXT,
    ROUTES,
    Said,
    Sources,
    said,
    write_project,
)
from tests.assemble._license_texts import BSD2, BSD3

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_EITHER = "Licensed under either of Apache License, Version 2.0 or MIT license."
_MIT = ('license = "MIT"\n', "License-Expression: MIT\n")
_ISC = b"""Copyright (c) 2020 Ann Example

Permission to use, copy, modify, and/or distribute this software for any purpose
with or without fee is hereby granted, provided that the above copyright notice
and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND
FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS
OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER
TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF
THIS SOFTWARE.
"""
#: Changed so much that LicenseID finds the MIT text alone to be whole.
_CHANGED_ISC = _ISC.replace(
    b"provided that the above",
    b"provided that no copy is sold, that no company of over ten people uses it, "
    b"that all changes are sent to the author within thirty days, and that the above",
)


def _codes(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    """The level and the code of each line, ``-`` for a summary."""
    return [
        (record.levelname, getattr(record, CODE_ATTR, "-"))
        for record in caplog.records
        if record.levelno >= logging.INFO and "licen" in record.getMessage().lower()
    ]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("line", "alone", "beside"),
    [
        ("Licensed under the MIT license.", [], ["MIT"]),
        # another licence than the one stated: which one applies is open
        (_EITHER, [], []),
        (_EITHER.replace(" or ", "\nor "), [], []),
        ("dual licensed under MIT or Apache-2.0", [], []),
        ("Apache-2.0 or MIT, at your option", [], []),
        # names joined by operators: an expression with a name not known
        ("MIT OR Foo", ["MIT OR Foo"], []),
        ("MIT OR Foo License", ["MIT OR Foo License"], []),
        ("GPL-2.0 WITH linking exception", ["GPL-2.0 WITH linking exception"], []),
        ("AGPL-3.0 or commercial license", ["AGPL-3.0 or commercial license"], []),
        # an offer of names that are no ids, and not of the one stated
        ("Dual-licensed under BSD or GPL.", [], []),
    ],
    ids=[
        "stated-alone",
        "one-line",
        "two-lines",
        "dual",
        "option",
        "broken",
        "name",
        "exception",
        "lower",
        "family",
    ],
)
def test_a_sentence_on_one_line_is_read_as_on_two(
    tmp_path: Path,
    route: str,
    line: str,
    alone: list[str],
    beside: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    files = {"LICENSE": f"{line}\n".encode()}
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        only = said(ROUTES[route](tmp_path / "a", Sources(files=files)))
    assert (only.declared, only.concluded) == (alone, [])
    assert _codes(caplog) == [("INFO", "-")]
    stated = said(ROUTES[route](tmp_path / "b", Sources(*_MIT, files)))
    assert stated.concluded == beside


def test_a_field_that_holds_a_broken_expression_is_still_warned_of(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    ROUTES["directory"](tmp_path, Sources('license = {text = "MIT OR Foo"}\n'))
    assert ("WARNING", "license-expression-invalid") in _codes(caplog)


_OFFER = b"This software is dual-licensed under MIT OR ISC.\n\n"
_UNLICENSE_OFFER = _OFFER.replace(b"ISC", b"Unlicense")
_LONG = b"""You may choose either of the two at your option. Unless you explicitly
state otherwise, any contribution intentionally submitted for inclusion in the work
by you shall be dual licensed as above, without any additional terms or conditions.

"""
_UNLICENSE = b"""This is free and unencumbered software released into the public domain.

Anyone is free to copy, modify, publish, use, compile, sell, or
distribute this software, either in source code form or as a compiled
binary, for any purpose, commercial or non-commercial, and by any
means.

In jurisdictions that recognize copyright laws, the author or authors
of this software dedicate any and all copyright interest in the
software to the public domain. We make this dedication for the benefit
of the public at large and to the detriment of our heirs and
successors. We intend this dedication to be an overt act of
relinquishment in perpetuity of all present and future rights to this
software under copyright law.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
IN NO EVENT SHALL THE AUTHORS BE LIABLE FOR ANY CLAIM, DAMAGES OR
OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,
ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR
OTHER DEALINGS IN THE SOFTWARE.

For more information, please refer to <https://unlicense.org>
"""


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("text", "concluded"),
    [
        (_OFFER + MIT_TEXT, ["ISC OR MIT"]),
        (_OFFER + MIT_TEXT + b"\n\n" + _CHANGED_ISC, []),
        (_OFFER + _CHANGED_ISC + b"\n\n" + MIT_TEXT, []),
        # the text of MIT is not a changed one of X11, which it is like
        (_OFFER.replace(b"ISC", b"X11") + MIT_TEXT, ["MIT OR X11"]),
        # nor is the offer above it a changed start of the Unlicense
        (_UNLICENSE_OFFER + _LONG + MIT_TEXT, ["MIT OR Unlicense"]),
        (_UNLICENSE_OFFER + _UNLICENSE, ["MIT OR Unlicense"]),
        (_OFFER + _LONG + MIT_TEXT + b"\n\n" + _CHANGED_ISC, []),
        # a bare id has the text of its variants
        (_OFFER.replace(b"ISC", b"GPL-3.0") + MIT_TEXT, ["GPL-3.0-only OR MIT"]),
    ],
    ids=[
        "one-text",
        "changed",
        "changed-first",
        "alike",
        "long",
        "as-text",
        "long-changed",
        "bare-id",
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_changed_text_after_an_offer_is_a_near_miss(
    tmp_path: Path,
    route: str,
    text: bytes,
    concluded: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = ROUTES[route](tmp_path, Sources(files={"LICENSE": text}))
    assert said(graph).concluded == concluded
    near = ("WARNING", "license-ambiguous/near-miss")
    assert _codes(caplog).count(near) == (not concluded)


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("is_stated", [False, True], ids=["found", "stated"])
@pytest.mark.parametrize(
    ("offered", "bundled"),
    [
        ("BSD-3-Clause", BSD2.replace(b"must retain", b"must not retain")),
        ("BSD-2-Clause", BSD3.replace(b"are permitted", b"are not permitted")),
    ],
    ids=["must-not", "not-permitted"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_bundled_text_with_a_limit_leaves_an_offer_open(
    tmp_path: Path,
    route: str,
    is_stated: bool,
    offered: str,
    bundled: bytes,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Whose licence the words of limit change is not told."""
    text = _OFFER.replace(b"ISC", offered.encode()) + MIT_TEXT + b"\n\n" + bundled
    choice = f"{offered} OR MIT"
    sources = Sources(files={"LICENSE": text})
    if is_stated:
        sources = Sources(
            f'license = "{choice}"\n',
            f"License-Expression: {choice}\n",
            {"LICENSE": text},
        )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    assert found.concluded == []
    assert (choice in found.declared) == is_stated
    level = "WARNING" if is_stated else "INFO"
    codes = [one for one in _codes(caplog) if one[1].startswith("license-")]
    assert [one[0] for one in codes] == [level], codes


_LATER = _OFFER.replace(b"ISC", b"LGPL-2.1-or-later")
_BSD = _OFFER.replace(b"ISC", b"BSD-3-Clause")


@pytest.mark.parametrize(
    ("text", "old", "new"),
    [
        # LicenseID takes the words for a name when the text is not alone
        (_BSD + MIT_TEXT + b"\n\n" + BSD3, b"Neither the name", b"The name"),
        (_BSD + BSD3 + b"\n\n" + MIT_TEXT, b"Neither the name", b"The name"),
        # both variants have one text
        (_LATER + LGPL_TEXT, b"is not allowed", b"is never not allowed"),
        (
            b"\n\n" + _UNLICENSE_OFFER + _LONG + MIT_TEXT,
            b"is hereby granted",
            b"is not hereby granted",
        ),
    ],
    ids=["name", "name-first", "or-later", "blank-lines"],
)
@pytest.mark.parametrize("line_end", [b"\n", b"\r\n"], ids=["lf", "crlf"])
def test_the_text_offered_is_concluded_only_unchanged(
    tmp_path: Path, text: bytes, old: bytes, new: bytes, line_end: bytes
) -> None:
    assert text.count(old) == 1
    counts = []
    for number, one in enumerate((text, text.replace(old, new))):
        (root := tmp_path / str(number)).mkdir()
        files = {"LICENSE": one.replace(b"\n", line_end)}
        concluded = said(ROUTES["directory"](root, Sources(files=files))).concluded
        counts.append(len(concluded))
    assert counts[1] == 0
    # two whole texts are several
    assert counts[0] == (BSD3 not in text)


@pytest.mark.parametrize("texts", [1, 2, 4])
def test_an_offered_text_past_the_cap_is_not_taken_as_whole(
    tmp_path: Path,
    texts: int,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Nor when only part of what tells a changed text is compared."""
    text = _OFFER + MIT_TEXT + b"\n\n" + _CHANGED_ISC
    cap = Cap(texts * len(text), "character", "per-file-license-comparison")
    monkeypatch.setattr(_license_offer, "FILE_CAP", cap)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = ROUTES["directory"](tmp_path, Sources(files={"LICENSE": text}))
    assert said(graph).concluded == []
    assert ("WARNING", "over-cap") in _codes(caplog)


_NOTICE = b"""What the author has to say about this program and who may use it.

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0
"""


@pytest.mark.parametrize("route", ["directory", "hook", "sdist", "wheel"])
@pytest.mark.parametrize("with_file", [False, True], ids=["alone", "with-file"])
@pytest.mark.parametrize(
    ("text", "level", "code", "words"),
    [
        (
            MIT_TEXT + b"\n\n" + APACHE_TEXT,
            "WARNING",
            "license-ambiguous/several-texts",
            "holds several licences (Apache-2.0, MIT)",
        ),
        (
            _NOTICE,
            "INFO",
            "license-ambiguous/notice",
            "only a notice or fragment of Apache-2.0",
        ),
    ],
    ids=["several-texts", "notice"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_text_of_the_metadata_has_one_line(
    tmp_path: Path,
    route: str,
    with_file: bool,
    text: bytes,
    level: str,
    code: str,
    words: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    written = text.decode()
    folded = written.replace("\n", "\n        ")
    sources = Sources(
        f"license = {{text = '''{written}'''}}\n",
        f"License: {folded}\n",
        {"LICENSE": text} if with_file else {},
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    assert (len(found.declared), found.concluded) == (1, [])
    assert _codes(caplog) == [(level, code)]
    (line,) = [r.getMessage() for r in caplog.records if words in r.getMessage()]
    assert ("; declared as LicenseRef-loom-text-" in line) != with_file


@pytest.mark.parametrize("verbose", [False, True])
def test_the_text_of_a_dependency_is_a_detail(
    tmp_path: Path,
    verbose: bool,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    header = "License: " + _NOTICE.decode().replace("\n", "\n        ") + "\n"
    site = installed.install(tmp_path / "s", header, {})
    monkeypatch.syspath_prepend(str(site))
    with caplog.at_level(logging.INFO), detail_lines(verbose):
        installed.library_graph(tmp_path, read_files=True)
    line = f"PACKAGE={installed.DEP}: license: only a notice or fragment of Apache-2.0;"
    found = [r.getMessage() for r in caplog.records if line in r.getMessage()]
    assert len(found) == verbose


def test_a_tie_in_the_metadata_has_its_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A text of ids that share it (the GFDL's) is long, so its reading is given."""
    text = f"{_NOTICE.decode()}\n"
    project = write_project(tmp_path, Sources(f"license = {{text = '''{text}'''}}\n"))
    read = metadata_read(read_project(project)[0])
    assert read is not None
    tie = replace(read.statement, outcome=TIE, candidates=("GFDL-1.2-only", "Z"))
    given = Outcome(written=frozenset({same_words(read.text)}))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        say_metadata_text([replace(read, statement=tie)], [], given)
    assert _codes(caplog) == [("INFO", "license-ambiguous/tie")]
    assert "matches several licences alike (GFDL-1.2-only, Z); d" in caplog.text


def test_what_the_record_says_of_a_sentence(tmp_path: Path) -> None:
    sources = Sources(*_MIT, {"LICENSE": f"{_EITHER}\n".encode()})
    found = said(ROUTES["directory"](tmp_path, sources))
    assert found == Said(["MIT"], [], None, [])
