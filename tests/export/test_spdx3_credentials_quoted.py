# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests of what a credential line quotes of a text that holds more than the
credential: the URL, address or token alone, never a part of a password.

See also: tests/export/test_spdx3_credentials_unreadable.py (what is found in a
statement that cannot be read) and tests/core/test_unkept_params_shown.py (the
masking of a line). All credentials are made up.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest

from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.unshown import holds_masks_alone
from pitloom.core.url_masking import find_url_credentials
from pitloom.export._spdx3_credentials import _hit, check_graph_credentials
from pitloom.export._spdx3_credentials._fields import STATEMENT_TEXT_READING
from pitloom.export._spdx3_credentials._hit import quoted
from pitloom.export._spdx3_credentials._places import (
    POINTER_CHARACTERS,
    At,
    Pointers,
    pointer_text,
)

_TOKEN = "ghp_" + "a1B2" * 9
_NOT_SHOWN = "(not shown, in a statement read as text)"


def _statement(text: str) -> str:
    return json.dumps({"schema": SCHEMA_BASE + "run/1", "a": text})


def _note(text: str) -> dict[str, Any]:
    text = f"see {text} now"
    return {"contentType": "application/json", "statement": _statement(text)}


def _unreadable(text: str) -> dict[str, Any]:
    cut = _statement(text)[:-1]
    return {"contentType": "application/json", "statement": cut}


def _home(text: str) -> dict[str, Any]:
    return {"software_homePage": text}


def _lines(element: dict[str, Any], caplog: pytest.LogCaptureFixture) -> list[str]:
    """What each line on *element* names."""
    caplog.clear()
    check_graph_credentials([{"spdxId": "urn:a", **element}], CredentialPolicy())
    return [
        line.partition("URL=")[2].partition(": holds")[0] for line in caplog.messages
    ]


@pytest.mark.parametrize("place", [_note, _unreadable])
@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("docker://ubuntu:22.04?token=ab", "docker://ubuntu:***?token=***"),
        ("ssh://h.example:o/r?token=ab", "ssh://h.example:***?token=***"),
        ("https://h.example/a//b:c/d?token=ab", "https://h.example/a//b:c/d?token=***"),
        # What a delimiter parts from the host may be a neighbour.
        ("https://h.example/x?a=1,NEAR&token=ab", None),
        (r"https://h.example/x\nPW=NEAR\nCB=/cb?token=ab", None),
        ("https://h.example/x|NEAR|/cb?token=ab", None),
        ("https://h.example/x,NEAR?token=ab", None),
        (r"env:\nPW=NEAR?token=ab", None),
        (r"env:\\nPW=NEAR?token=ab", None),
        ("https://h.example/x:/[bead]/y?token=ab", None),
        ("https://h.example/x(1)?token=ab", None),
        ("https://h/x,PW=NEAR,U=https%3A%2F%2Fu%3Ap%40h.example/x", None),
        (f"https://h.example/x,PW=NEAR,TOKEN={_TOKEN}", "ghp_***"),
        ("o/m?a=b:NEAR&r=https%3A%2F%2Fu%3Ap%40h/x", None),
        ("https://[::1]:80/x?token=ab", "https://[::1]:80/x?token=***"),
        (
            "https://h/?r=https://[::1]/x?token=ab",
            "https://h/?r=https://[::1]/x?token=***",
        ),
        ("https://u:p@[::1]:80/x", "https://***:***@[::1]:80/x"),
        ("https://u:p@[fe80::1%25eth0]/x", "https://***:***@[fe80::1%25eth0]/x"),
        ("https://u:P%40S3'S4@h.example/x", "https://***:***"),
        ("db://u:P%40S3/S4@h.example/x", "db://***:***@h.example/x"),
        ("https://h.example:/x?token=ab", "https://h.example:/x?token=***"),
        ("https://h/?r=https://u:p@h2/x", "https://h/?r=https://***:***@h2/x"),
        ("https://u:p@h/x,pw:NEAR", "https://***:***@h/x"),
        ("https://u%3Ap%40h.example/x", "https://***:***@h.example/x"),
        ("https://a.example/PWNEAR,https://u:p@h/x", "https://***:***@h/x"),
        ("K=PW//NEAR,X=https://u:p@h/x", "https://***:***@h/x"),
        ("bob:PWNEAR?next=https://u:p@h/x", "https://***:***@h/x"),
        ("//u%3Ap%40h.example/x", "//***:***@h.example/x"),
        ("o/m?r=https%3A%2F%2Fu%3Ap%40h/x", "o/m?r=https://***:***@h/x"),
        ("//u:S3://S4@h/x?code=ab", "//***:***@h/x?code=***"),
        # The masker reads no scheme of one letter: nothing is shown.
        ("x://S3CRET@h.example:o/x", None),
        (
            "https://u:p@h/" + "x" * 500,
            "https://***:***@h/" + "x" * 482 + "...",
        ),
    ],
)
def test_the_url_alone_is_quoted(
    place: Callable[[str], dict[str, Any]],
    text: str,
    shown: str | None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    (line,) = _lines(place(text), caplog)
    assert line == shown or (shown is None and line.startswith("(not shown"))


def test_a_token_and_an_address_are_quoted_alone(
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert _lines(_unreadable(f"NEAR {_TOKEN} NEAR"), caplog) == ["ghp_***"]
    found = _lines(_unreadable("u:p@h.example:o/r"), caplog)
    assert found == ["***:***@h.example:o/r"]
    found = _lines(_unreadable("PWNEAR,u:p@h.example:o/r"), caplog)
    assert found == ["***:***@h.example:o/r"]


def test_a_relative_address_is_quoted_from_its_start(
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert _lines(_unreadable("org/m?code=ab"), caplog) == ["org/m?code=***"]


def test_text_between_a_url_and_its_credential_is_left_out(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """White space stands in the URL as the detector reads the whole text."""
    found = _lines(_unreadable("https://h.example/x? NEAR&token=ab"), caplog)
    assert found == [_NOT_SHOWN]


def test_a_url_that_is_not_the_one_found_is_left_out() -> None:
    """Only a decode shows the URL with the credential; the others hold none."""
    text = "https://a.example/x https://b.example/x https:%2F%2Fu:p@h"
    found = find_url_credentials(text, embedded=True)[0]
    assert quoted(found, STATEMENT_TEXT_READING) == _NOT_SHOWN


_MIDDLES = ["", ",", ";", "{", "[", ":", "://", "%2F", "="]
_URLS = {
    "https://u:{}@h.example/x": [*_MIDDLES, "/", "?", "@", "'", '"', " ", "<"],
    "https://h.example/x?token={}": [*_MIDDLES, "/", "?", "@", "'", '"', "<"],
    "https://h.example/?next=https%3A%2F%2Fu%3A{}%40h2.example": _MIDDLES,
    "//u:{}@h.example/x": _MIDDLES,
}


@pytest.mark.parametrize("place", [_home, _note, _unreadable])
@pytest.mark.parametrize(
    ("url", "middle"),
    [(url, middle) for url, middles in _URLS.items() for middle in middles],
)
def test_every_part_of_a_secret_is_masked(
    place: Callable[[str], dict[str, Any]],
    url: str,
    middle: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    lines = _lines(place(url.format(f"Kw9FIRST{middle}HIDDENzz")), caplog)
    assert lines
    assert not any("Kw9FIRST" in line or "HIDDENzz" in line for line in lines)


@pytest.mark.parametrize("place", [_home, _unreadable])
@pytest.mark.parametrize(
    "text",
    [
        "postgres://u:Kw9FIRST/HIDDENzz@h.example/db?token=ab",
        "mysql://root:Kw9FIRST/HIDDENzz?ssl=1&password=ab",
        "https://u:Kw9FIRST?HIDDENzz&token=ab",
        "https://u:Kw9FIRST/HIDDENzz?code=1 two@h.example/x",
        "build:42@u:Kw9FIRST@h.example:o/r",
        "org/m?code=Kw9FIRST:/HIDDENzz@h.example",
    ],
)
def test_a_password_is_masked_whole(
    place: Callable[[str], dict[str, Any]],
    text: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """What the masker reads as a path, a query or a second address."""
    lines = _lines(place(text), caplog)
    assert lines
    assert not any("Kw9FIRST" in line or "HIDDENzz" in line for line in lines)


def test_a_finding_masks_only_when_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def masked(text: str) -> str:
        calls.append(text)
        return "***"

    monkeypatch.setattr("pitloom.core.url_masking._detect.masked_given_path", masked)
    found = find_url_credentials("https://u:p@h/x")[0]
    assert not calls
    assert found.shown == "***"
    assert calls == ["https://u:p@h/x"]


@pytest.mark.parametrize("key", ["k", "a/b~c", "https://u:p@h/x", "k" * 1_500])
@pytest.mark.parametrize("depth", [0, 3, 700])
def test_a_pointer_is_the_start_of_the_whole_one(key: str, depth: int) -> None:
    """Also of a second place under a parent met before."""
    above = At(None, "statement")
    for _ in range(depth):
        above = At(above, key)
    pointers = Pointers()
    for last in ("a", "b"):
        place = At(above, last)
        whole = pointer_text(place.keys(), {})
        assert pointers.text(place) == whole[:POINTER_CHARACTERS]


def test_two_repositories_of_one_host_are_two_lines(
    caplog: pytest.LogCaptureFixture,
) -> None:
    urls = ["ssh://git@h.example:o/r", "ssh://git@h.example:o/s"]
    graph = [{"spdxId": f"urn:{url}", "software_homePage": url} for url in urls]
    check_graph_credentials(graph, CredentialPolicy())
    shown = [url.replace("git@", "***:***@") for url in urls]
    assert [any(f"URL={one}: " in m for m in caplog.messages) for one in shown] == [
        True,
        True,
    ]


def test_masks_are_read_once_a_word(monkeypatch: pytest.MonkeyPatch) -> None:
    """Else a word of many masked URLs takes the square of its length."""
    read: list[str] = []

    def spy(word: str) -> bool:
        read.append(word)
        return holds_masks_alone(word)

    monkeypatch.setattr(_hit, "holds_masks_alone", spy)
    word = ",".join(f"https://***:***@h/{at}" for at in range(50))
    check_graph_credentials([{"spdxId": "urn:a", "comment": word}], CredentialPolicy())
    assert 0 < len(read) < 10
