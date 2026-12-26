# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A tab, CR or LF inside a URL, raw or as an escape, which a URL parser
deletes, hides no credential from any masker of a printed line.

See also: tests/test_credential_surfaces_spaces.py (the command line).
"""

from __future__ import annotations

import pytest

from pitloom.core.quote_source import quote_source
from pitloom.core.unkept_params import shown_masked
from pitloom.core.url_masking import masked_given_path, without_url_spaces
from pitloom.log_masking import masked_text
from pitloom.logging_config import escape_controls, loggable
from tests._linear_time import assert_linear_time

pytestmark = pytest.mark.platform  # the time taken depends on the OS

_S = "Zq7SECRETab12"
#: A URL holding :data:`_S`, white space at each place a parser deletes it.
PLACES = {
    "scheme": f"ht{{}}tps://u:{_S}@h.example/x",
    "last-letter": f"http{{0}}s{{0}}://u:{_S}@h.example/x",
    "before-colon": f"https{{}}://u:{_S}@h.example/x",
    "after-colon": f"https:{{}}//u:{_S}@h.example/x",
    "separator": f"https:/{{}}/u:{_S}@h.example/x",
    "one-slash": f"https:{{}}/u:{_S}@h.example/x",
    "backslashes": f"https:\\{{}}\\u:{_S}@h.example/x",
    "git": f"git+https:/{{}}/u:{_S}@h.example/x",
    "purl": f"pkg:pypi/a@1?download_url=https:/{{}}/u:{_S}@h.example/x",
    "userinfo": f"https://{{}}u:{_S}@h.example/x",
    "user-only": f"https:/{{}}/{_S}@h.example/x",
    "password": f"https://u:{{}}{_S}@h.example/x",
    "host": f"https://u:{_S}@h{{}}.example/x",
    "query-start": f"https://h.example/x?{{}}token={_S}",
    "query-name": f"https://h.example/x?tok{{}}en={_S}",
    "query-equals": f"https://h.example/x?token{{}}={_S}",
    "query-value": f"https://h.example/x?token={{}}{_S}",
    "query-next": f"https://h.example/x?a=1&{{}}token={_S}",
    "leading": f"{{}}https:/\t/u:{_S}@h.example/x",
}
SPACES = {
    "tab": "\t",
    "lf": "\n",
    "cr": "\r",
    "several": "\r\n\t",
    "esc-tab": r"\t",
    "esc-lf": r"\n",
    "esc-cr": r"\r",
    "esc-u": r"\u0009",
    "esc-x": r"\x0a",
    "esc-twice": r"\\t",
}
_MASKERS = {
    "shown": shown_masked,
    "given": masked_given_path,
    "line": lambda text: masked_given_path(text, line=True),
    "log": masked_text,
    "loggable-logged": lambda text: masked_text(loggable(text)),
    "controls": escape_controls,
    "source": quote_source,
}


@pytest.mark.parametrize("masker", _MASKERS)
@pytest.mark.parametrize("place", PLACES)
def test_no_white_space_a_parser_deletes_hides_a_credential(
    place: str, masker: str
) -> None:
    leading = {"c0": "\x01", "blank": " "} if place == "leading" else {}
    for name, space in {**SPACES, **leading}.items():
        shown = _MASKERS[masker](PLACES[place].format(space))
        assert _S not in shown and "***" in shown, name


@pytest.mark.parametrize("space", SPACES)
def test_a_value_shows_no_credential_that_is_no_url(space: str) -> None:
    gap = SPACES[space]
    shown = shown_masked(f"u:{gap}{_S}@h.example:o/r")
    assert _S not in shown and "***" in shown
    token = f"gh{gap}p_" + "aB3" * 12
    assert "aB3aB3" not in shown_masked(token)


@pytest.mark.parametrize("space", ["\t", "\n", "\r\n"], ids=["tab", "lf", "crlf"])
def test_a_request_line_shows_no_value_behind_white_space(space: str) -> None:
    assert _S not in masked_text(f"GET /x?token={space}{_S} HTTP/1.1")


@pytest.mark.parametrize(
    "text",
    [
        "failed:\n/srv/a\nat https://h.example/x?q=\nnext: a@b.example",
        "url ?a=1&b\n=2 and C:\\temp\\new?x=1",
        "https://***:***@h.example/x\nnext:\t/line",
        "\\\\host\\token\\name",
    ],
    ids=["message", "names", "masked", "unc"],
)
def test_a_text_with_no_hidden_credential_keeps_its_line_breaks(text: str) -> None:
    assert masked_given_path(text, line=True) == text


@pytest.mark.parametrize(
    ("text", "plain"),
    [
        ("https:/\\u000d/h?to\\tken=\\nT", "https://h?token=T"),
        ("error:\nx", "error:\nx"),  # no slash: no separator
        ("?a\nb=\n1", "?a\nb=\n1"),  # no name of a secret
        ("a\n: b", "a\n: b"),
        ("ab\ts\r://h", "abs://h"),
        ("line\nC:\\x", "line\nC:\\x"),  # a drive
        ("nothing", "nothing"),
    ],
)
def test_only_white_space_of_a_url_is_dropped(text: str, plain: str) -> None:
    assert without_url_spaces(text) == plain


@pytest.mark.parametrize("unit", ["\\", r"\t", "\t", r"?a\t", ":\\", "?token=\t"])
def test_the_white_space_is_found_in_linear_time(unit: str) -> None:
    assert_linear_time(
        lambda text: masked_given_path(text, line=True),
        lambda size: unit * (size // len(unit)) + "x",
        100_000,
    )
