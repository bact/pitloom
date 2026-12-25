# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each specification the table of licence lists quotes still answers at its
address and still holds the words. A failure is a row to read again: the page
moved, or the format changed.

See also: ``docs/licence-lists.md`` (generated from the table).
"""

from __future__ import annotations

import gzip
import html
import re
import urllib.request
from collections.abc import Callable

import pytest

from pitloom.core.licence_list import LIST_READINGS
from tests._network import skip_on_network_error

_SPECS = {kind: row.spec for kind, row in LIST_READINGS.items() if row.spec.url}
_BLOB = re.compile(r"https://github\.com/([^/]+/[^/]+)/blob/(.+)")
_PLAIN = str.maketrans(
    {"\u201c": '"', "\u201d": '"', "\u2019": "'", "`": None, "*": None}
)


def _source(url: str) -> str:
    """Where the text of *url* is: for a file on GitHub, the file itself."""
    page = url.partition("#")[0]
    blob = _BLOB.fullmatch(page)
    if blob is None:
        return page
    return f"https://raw.githubusercontent.com/{blob[1]}/{blob[2]}"


def _flat(text: str) -> str:
    """*text* on one line: no comment marks, emphasis or curly quotes."""
    text = re.sub(r"\n\s*(?:#|//)+", " ", text).translate(_PLAIN)
    return " ".join(text.split())


def _decoded(body: bytes) -> str:
    """The text of *body*, which a host may send in gzip unasked."""
    if body.startswith(b"\x1f\x8b"):
        body = gzip.decompress(body)
    return body.decode("utf-8", errors="replace")


def _words_of(body: str, *, is_page: bool) -> str:
    if is_page:
        body = html.unescape(re.sub(r"<[^>]+>", "", body))
    else:  # a Markdown link reads as its text
        body = re.sub(r"\[([^\]\n]*)\]\([^)\n]*\)", r"\1", body)
    return _flat(body)


def _quoted_in(words: str, text: str) -> bool:
    """Whether *text* holds each part of *words*, ``...`` marking a cut, in
    that order."""
    at = 0
    for part in filter(None, map(_flat, words.split("..."))):
        found = text.find(part, at)
        if found < 0:
            return False
        at = found + len(part)
    return True


@pytest.mark.parametrize(
    ("body", "is_page", "words"),
    [
        ("<p>All <b>apply</b>,\n  or&nbsp;not</p>", True, "All apply, or not"),
        ("if a < b\n  // then `c` > d", False, "if a < b then c > d"),
        ("as an [id](https://e.org/x) (`A`)", False, "as an id (A)"),
    ],
    ids=["page", "file", "markdown-link"],
)
def test_the_words_of_a_page_and_of_a_file(
    body: str, is_page: bool, words: str
) -> None:
    assert _words_of(body, is_page=is_page) == words


@pytest.mark.parametrize("pack", [bytes, gzip.compress], ids=["plain", "gzip"])
def test_a_page_sent_in_gzip_is_read(pack: Callable[[bytes], bytes]) -> None:
    assert _decoded(pack("a \u2019 b".encode())) == "a \u2019 b"


@pytest.mark.parametrize(
    ("words", "quoted"),
    [
        ("one two", True),
        ("one ... four ...", True),
        ("four ... one", False),
        ("one ... five", False),
    ],
)
def test_a_cut_quotation_is_found_in_order(words: str, quoted: bool) -> None:
    assert _quoted_in(words, "one two three four") is quoted


@pytest.mark.parametrize(
    ("url", "source"),
    [
        ("https://example.org/a#b", "https://example.org/a"),
        (
            "https://github.com/o/r/blob/main/d/f.md#x",
            "https://raw.githubusercontent.com/o/r/main/d/f.md",
        ),
    ],
)
def test_a_file_on_github_is_read_as_it_is(url: str, source: str) -> None:
    assert _source(url) == source


@pytest.mark.network
@pytest.mark.parametrize("kind", _SPECS)
def test_the_specification_still_says_it(kind: str) -> None:
    spec = _SPECS[kind]
    source = _source(str(spec.url))
    # A plain library agent is refused by some of the hosts.
    request = urllib.request.Request(source, headers={"User-Agent": "Mozilla/5.0"})
    with skip_on_network_error():
        # URL is a fixed https literal of the table.
        with urllib.request.urlopen(request, timeout=60.0) as answer:  # nosec B310
            assert answer.status == 200
            body = _decoded(answer.read())
    is_page = not source.startswith("https://raw.githubusercontent.com/")
    assert _quoted_in(spec.words, _words_of(body, is_page=is_page))
