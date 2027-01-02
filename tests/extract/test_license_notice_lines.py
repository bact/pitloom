# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A copyright notice line that holds nothing else, and a text without
such lines (ruled 2026-12-08: a restriction on a copyright line stays in
the text).

See also: test_license_notice.py (a licence file by its name, the
licence a text names, rule X).
"""

from __future__ import annotations

import time

import pytest

from pitloom.extract._license_notice import is_plain_notice, without_copyright_lines

pytestmark = pytest.mark.platform


def test_the_copyright_lines_are_taken_out() -> None:
    text = "Copyright 2020 Jane Doe\n\nTerms.\n  \ufeffCopyright (c) 2021 Acme\nEnd."
    assert without_copyright_lines(text) == "\nTerms.\nEnd.\n"
    assert "Copyright" in text
    unchanged = "The terms.\nNo notice here.\n"
    assert without_copyright_lines(unchanged) is unchanged


_PLAIN = [
    "Copyright 2020 Jane Doe",
    "Copyright (c) 2010-2020, Google Inc. All rights reserved.",
    "Copyright 2014-2019 Grant Jenks.  ALL RIGHTS RESERVED",
    "Copyright (C) 2008-2011 INADA Naoki <songofacandy@gmail.com>",
    "Copyright (c) 2003-2011 - Gustavo Niemeyer <gustavo@niemeyer.net>",
    "Copyright (c) 2010 - 2023 Holger Krekel and others",
    "Copyright 2012 Google, Inc & contributors.",
    "Copyright 2020 ACME Corp. and contributors",
    "Copyright (c) Meta Platforms, Inc. and affiliates.",
    "Copyright (c) 2017 to present Pydantic Services Inc. and individual contributors.",
    "Copyright 2020 The Regents of the University of California",
    "Copyright (c) 2008-present J. R. Hacker and others",
    "Copyright (c) Jane Doe",
    "Copyright 2020 Jane Doe https://example.org/",
    "Copyright 2020 Jane Doe <https://example.org>.",
]
#: One reason each: a sentence that goes on, a word of a condition, a
#: word in small letters, a URL of a page, the length.
_NOT_PLAIN = [
    "Copyright 2020 Jane Doe; Acme Holdings",
    "Copyright 2020 Jane Doe: Acme Holdings",
    "Copyright 2020 Jane Doe | Acme Holdings",
    "Copyright 2020 Jane Doe. Acme Holdings",
    "Copyright 2020 Jane Doe / Acme Holdings",
    "Copyright 2020 Jane Doe -- Acme Holdings",
    "Copyright 2020 ACME CONFIDENTIAL",
    "Copyright 2020 Jane Doe NOT FOR RESALE",
    "Copyright 2020 Jane Doe All Rights Reserved Except Resale",
    "Copyright 2020 Jane Doe\tNo\tResale",
    "Copyright 2020 bell hooks",
    "Copyright (c) for sale 2020 Jane Doe",
    "Copyright 2020 Jane Doe <for sale here>",
    "Copyright 2020 Jane Doe https://example.org/terms.html",
    "Copyright 2020 Jane Doe <https://example.org/not-for-commercial-use>",
    "Copyright 2020 Jane Doe. Not for commercial use.",
    "Copyright 2020 Jane Doe. Not For Commercial Use.",
    "Copyright (c) 2020 ACME Corp; no military use permitted",
    "Copyright 2020 Jane Doe, not for commercial use",
    "Copyright 2020 Jane Doe, Non-Commercial Use Only",
    "Copyright 2020 Jane Doe. All rights reserved. No resale.",
    "Copyright 2020 " + "Jane Doe " * 32,
]


@pytest.mark.parametrize(
    ("line", "plain"),
    [*((line, True) for line in _PLAIN), *((line, False) for line in _NOT_PLAIN)],
)
def test_a_notice_line_that_holds_nothing_else(line: str, plain: bool) -> None:
    """Ruled 2026-12-08: a restriction on a copyright line stays in the
    text. The test errs towards "not plain"."""
    assert is_plain_notice(line) is plain
    text = f"{line}\nThe terms.\n"
    assert without_copyright_lines(text) == ("The terms.\n" if plain else text)


def test_a_plain_notice_is_a_test_of_shape_and_words() -> None:
    """Its limit, pinned so that a change is seen: a condition in words of
    no list, and in a script with no case, passes; the length is counted
    to the character."""
    assert is_plain_notice("Copyright 2020 Jane Doe Keep Out")
    # a number a word follows is a holder's (Studio 54 Ltd), so this passes
    assert is_plain_notice("Copyright 2020 Jane Doe Apache 2 and others")
    # a sentence goes on only after the first year: the word and its colon
    assert is_plain_notice("Copyright: 2020 Jane Doe")
    assert not is_plain_notice("Copyright: Jane Doe")
    # a URL of a page is none, whatever its letters
    assert not is_plain_notice("Copyright HTTPS://EXAMPLE.ORG/TERMS 2020 Jane Doe")
    assert is_plain_notice("Copyright 2020 " + "J" * 285)
    assert not is_plain_notice("Copyright 2020 " + "J" * 286)


_SIGN = chr(0xA9)
#: Licence talk in any case: a word of a statement or a condition, a
#: short licence name, a token shaped like an id, a token with ``@``
#: that is no e-mail address.
_LICENCE_TALK = {
    "licensed-under": "Copyright 2020 ACME Inc. Licensed Under Apache",
    "released-under": "Copyright 2020 ACME Inc. Released Under MIT",
    "cc-id": "Copyright 2020 Jane Doe, CC-BY-NC-4.0",
    "id": "Copyright 2020 Jane Doe, Apache-2.0",
    "id-in-brackets": "Copyright 2020 Jane Doe (Apache-2.0)",
    "id-of-parts": "Copyright 2020 Jane Doe, OGL-UK-3.0",
    "id-capitals": "Copyright 2020 Jane Doe, EUPL1.2",
    "id-capitals-v": "Copyright 2020 Jane Doe, EUPLv1.2",
    "noncommercial": "Copyright 2020 Jane Doe, NonCommercial",
    "public-domain": "Copyright 2020 Jane Doe, Public Domain",
    "trade-secret": "Copyright 2020 Jane Doe, Trade Secret",
    "free-to-redistribute": "Copyright 2020 Jane Doe, Free To Redistribute",
    "nc": "(c) 2020 Jane Doe, NC",
    "nc-sign": f"{_SIGN} 2020 Jane Doe, NC",
    "at-no-dot": "Copyright 2020 Jane Doe GPL@3",
    "at-end-dot": "Copyright 2020 Jane Doe, GPL@3.",
    "at-no-local": "Copyright 2020 Jane Doe @example.org",
    "at-twice": "Copyright 2020 Jane Doe NC@ACME@example.org",
    "at-in-url": "Copyright 2020 Jane Doe https://jane@example.org/terms",
    "at-slash": "Copyright 2020 Jane Doe GPL/jane@example.org",
    "free-software": "Copyright 2020 Free Software Foundation, Inc.",
    "sa": "Copyright 2020 Nestle SA",
    "name-version": "Copyright 2020 Jane Doe Apache 2.0",
    "name-version-on": "Copyright 2020 Jane Doe Apache 2.0 and others",
    "name-number-brackets": "Copyright 2020 Jane Doe (Apache 2)",
    "name-number-last": "Copyright 2020 Jane Doe, Apache 2",
    "name-digits": "Copyright 2020 Jane Doe Apache2",
    "epl": "Copyright 2020 Jane Doe EPL 2.0",
    "eupl-version": "Copyright 2020 Jane Doe EUPL 1.2",
    "asl": "Copyright 2020 Jane Doe ASL 2.0",
    "artistic": "Copyright 2020 Jane Doe Artistic 2",
    "sil-ofl": "Copyright 2020 Jane Doe SIL OFL 1.1",
    "isc": "Copyright 2020 Jane Doe ISC",
    "isc-brackets": "Copyright 2020 Jane Doe (ISC)",
    "zlib": "Copyright 2020 Jane Doe Zlib",
    "unlicense": "Copyright 2020 Jane Doe Unlicense",
    "unlicensed": "Copyright 2020 Jane Doe Unlicensed",
    "wtfpl": "Copyright 2020 Jane Doe WTFPL",
    "eupl": "Copyright 2020 Jane Doe EUPL",
    "cecill": "Copyright 2020 Jane Doe CeCILL",
    "cecill-b": "Copyright 2020 Jane Doe CeCILL-B",
    "ofl": "Copyright 2020 Jane Doe OFL",
    "copyleft": "Copyright 2020 Jane Doe Copyleft",
    "patented": "Copyright 2020 Jane Doe Patented",
    "patent": "Copyright 2020 Jane Doe US Patent 1234567",
    "id-before-year": "Copyright Jane Doe GPLv3 2020",
    "version-before-year": "Copyright Jane Doe Apache 2.0 2020",
}
#: A holder that ends in a number, or has none of the letters a notice
#: is read by, stays in the text: the cheap error.
_HOLDERS_KEPT = {
    "no-capital": "Copyright 2020 jane doe",
    "number-comma": "Copyright 2020 Studio 54, Inc.",
    "digit-last": "Copyright 2020 Web3",
    "ordinal": "Copyright 2020 20th Century Fox",
    "no-letter-sign": f"{_SIGN} 2020",
    "no-letter-empty": "",
    "no-letter-spaces": "   ",
    "no-letter-hyphens": "-" * 300,
    "no-letter-at": "@" * 300,
}
#: Holders the licence talk above must not catch.
_HOLDERS = {
    "digit-first": "Copyright 2020 3M Company",
    "number": "Copyright 2020 Studio 54 Ltd",
    "letters-digit": "Copyright 2020 Web3 Labs",
    "digit-hyphen": "Copyright 2020 7-Zip authors",
    "year-range": "Copyright 2019-2024 Jane Doe",
    "years": "Copyright 2020, 2021 Jane Doe",
    "capitals": "Copyright 2020 ACME Inc. and IBM Corp.",
    "nasa": "Copyright 2020 NASA",
    "llc-gmbh": "Copyright 2020 ACME LLC, ACME GmbH",
    "hyphen": "Copyright 2020 Jean-Paul Sartre",
    "foundation": "Copyright 2020 The Apache Software Foundation",
    "e-mail": "Copyright 2020 Jane Doe <jane@example.org>,",
    "sign": f"{_SIGN} 2020 Jane Doe",
    "years-comma": "Copyright (C) 1991, 1999 Jane Doe",
    "year-range-short": "Copyright 2020-21 Jane Doe",
    "two-holders": "Copyright (c) 2003 Jane Doe, 2005 John Smith",
    "number-words": "Copyright 2020 Area 51 Systems",
    "digit-words": "Copyright 2020 Level 3 Communications",
    "number-first": "1. Copyright 2020 Jane Doe",
    "inc": "Copyright 2020 ACME Inc.",
    "psf": "Copyright 2020 Python Software Foundation",
    "boost": "Copyright 2020 Boost authors",
    "host": "Copyright 2020 H2O.ai",
}


@pytest.mark.parametrize(
    ("line", "plain"),
    [
        *((line, False) for line in _LICENCE_TALK.values()),
        *((line, True) for line in _HOLDERS.values()),
        *((line, False) for line in _HOLDERS_KEPT.values()),
    ],
    ids=[*_LICENCE_TALK, *_HOLDERS, *_HOLDERS_KEPT],
)
def test_licence_talk_in_any_case_is_no_plain_notice(line: str, plain: bool) -> None:
    """Regression: a word in capitals, an id (before the year too), a
    version after a word, a token with ``@`` and a line with no letter
    passed as plain. A word of the list in a holder's name (``Free``,
    ``SA``) or a number that ends it keeps the line too: a line kept
    costs less than a condition lost."""
    assert is_plain_notice(line) is plain


def test_a_text_with_no_notice_line_is_returned_as_given() -> None:
    """Line ends and the missing last newline are kept, byte for byte."""
    restricted = "Copyright 2020 Jane Doe; no resale"
    assert not is_plain_notice(restricted)
    for text in (f"{restricted}\r\nThe terms.", "The terms.\r\nNo notice."):
        assert without_copyright_lines(text) == text


@pytest.mark.parametrize("filler", [" ", "-", "a", "<", "a.b ", "; ", "x@y "])
def test_a_long_notice_line_costs_no_time(filler: str) -> None:
    """Regression: a line of 100 kB took 20 s; it is not read at all."""
    line = "Copyright 2020 " + filler * (100_000 // len(filler))
    started = time.monotonic()
    rest = without_copyright_lines(f"{line}\nThe terms.\n")
    assert time.monotonic() - started < 5
    # trailing spaces are no part of a notice: that line is plain, and goes
    assert rest.startswith("Copyright") is bool(filler.strip())
