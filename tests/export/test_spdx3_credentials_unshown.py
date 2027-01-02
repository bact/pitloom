# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A line that says a value holds a credential never shows it, also where the
detector finds what the masker of a line does not mask.

See also: test_spdx3_credentials_quoted.py (a credential in a statement).
"""

from __future__ import annotations

import itertools
import json
import logging
from collections.abc import Callable
from typing import Any
from urllib.parse import quote

import pytest

from pitloom.core import unshown
from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy, fingerprint
from pitloom.core.shown_address import shown_address
from pitloom.core.unshown import UNSHOWN, address_shown, bare, raw_start, shows_token
from pitloom.export._spdx3_credentials import (
    check_graph_credentials,
    mask_graph_values,
)
from pitloom.export._spdx3_credentials._unshown import shown_or_hidden
from pitloom.logging_config import configure_logging
from pitloom.messages.url_credentials import registry_key_credentials_error

_S = "Zq7SECRETab12"
_SPACES = ("", " ", "\n", "\u200b", r"\u000b")
_TAILS = ("x", "y" * 400)  # an id that is cut too
_USERS = (_S, f"u:{_S}", f"us\ner:{_S}", f"u:\n{_S}", f"u :{_S}", f"u\u200b:{_S}")
_SCHEMES = ("https", "db", "C", "ht\u200btps", "see-https")
_POLICIES: dict[str, Callable[[str], CredentialPolicy]] = {
    "warn": lambda _value: CredentialPolicy(),
    "refuse": lambda _value: CredentialPolicy(refuse=True),
    "accept": lambda value: CredentialPolicy(accepted=frozenset({fingerprint(value)})),
}


#: A made-up token whose parts no line may show, in texts that break it or hold
#: a masked value beside it.
_BODY = "Ab3cDe5fGh7jKl9mNp2q"
_FIXED = f"ghp_{_BODY[:8]}{'x' * 20}{_BODY[-8:]}"  # of a kind with one length
_MORE = "?token=made-up"
_WEAK = "?code=made-up"
_BROKEN = {
    "escape-in-it": f"glpat-{_BODY[:9]}\\u200b{_BODY[9:]}{_MORE}",
    "escape-in-its-prefix": f"gl\\u200bpat-{_BODY} {_MORE}",
    "escaped-letter": f"glpat-{_BODY[:9]}\\u0068{_BODY[10:]}{_MORE}",
    "character-before-it": f"x\u200bglpat-{_BODY}{_MORE}",
    "character-before-and-in-it": f"x\u200bglpat-{_BODY[:9]}\n{_BODY[9:]}{_MORE}",
    "line-break-in-it": f"glpat-{_BODY[:9]}\n{_BODY[9:]}{_MORE}",
    "return-in-it": f"glpat-{_BODY[:9]}\r{_BODY[9:]}{_MORE}",
    "backslash-before-it": f"\\npm_{_BODY}\\u200b{_BODY[:16]}{_MORE}",
    "control-in-it": f"glpat-{_BODY[:9]}\x01{_BODY[9:]}{_MORE}",
    "delete-in-it": f"glpat-{_BODY[:9]}\x7f{_BODY[9:]}{_MORE}",
    "control-after-it": f"x-{_FIXED}\x01MIT{_MORE}",
    "line-break-after-it": f"x-{_FIXED}\nMIT{_MORE}",
    "in-a-word-too": f"glpat-{_BODY} xglpat-{_BODY}{_MORE}",
}
#: The same beside what may be a credential only.
_WEAKLY = {
    "later-control-in-it": f"glpat-{_BODY[:9]}\x9f{_BODY[9:]}{_WEAK}",
    "weak-beside-it": f"x-glpat-{_BODY}{_WEAK}",
    "weak-beside-a-broken-one": f"glpat-{_BODY[:9]}\n{_BODY[9:]}{_WEAK}",
    "masked-weak-beside-it": f"x-glpat-{_BODY}-&code=***",
    "weak-beside-an-ended-one": f"x-{_FIXED}\x01MIT{_WEAK}",
}
_PARTS = (_BODY[:8], _BODY[-8:])


def _graph(value: str) -> list[dict[str, Any]]:
    made = f"https://spdx.example/m#AIPackage-{quote(value, safe=':@')}-1"
    return [
        {"type": "SpdxDocument", "spdxId": "https://spdx.example/m"},
        {"type": "ai_AIPackage", "spdxId": made, "name": value},
    ]


@pytest.mark.parametrize("policy", _POLICIES)
@pytest.mark.parametrize("scheme", _SCHEMES)
def test_no_line_shows_the_credential(
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    scheme: str,
    policy: str,
) -> None:
    configure_logging()
    said = 0
    for first, second, user, tail in itertools.product(
        _SPACES[:2], _SPACES, _USERS, _TAILS
    ):
        value = f"{scheme}:{first}/{second}/{user}@h.example/{tail}"
        try:
            check_graph_credentials(_graph(value), _POLICIES[policy](value))
        except ValueError as exc:
            assert _S not in str(exc)
        printed = capsys.readouterr().err + caplog.text
        said += "[credentials-unsafe/" in printed
        assert _S not in "".join(printed.split()), ascii(value)
        caplog.clear()
    assert said > 40  # not vacuous


@pytest.mark.parametrize(
    ("text", "value", "shown"),
    [
        ("https://***:***@h/x", f"https://u:{_S}@h/x", "https://***:***@h/x"),
        ("https://h/m#a", f"https://u:{_S}@h/x", "https://h/m#a"),
        (f"C:/\u200b/\tu :{_S}@h", f"C:/\u200b/\tu :{_S}@h", UNSHOWN),
        (f"/f/C:~1 ~1a :{_S}@h", f"C:/ /a :{_S}@h", UNSHOWN),
        (f"m#a-C:%252F%2520%252Fa%2520:{_S}@h", f"C:/ /a :{_S}@h", UNSHOWN),
        (f"m#a-https:%2F%2Fu%20:{_S}@h/yy...", f"https://u :{_S}@h/yyyy", UNSHOWN),
        (f"db:/\\ \u200b{_S}@h", "another value", UNSHOWN),
        (f"m#a-db: /\\u000b/ u:{_S}@h/yy...", f"db: /\\u000b/ u:{_S}@h/yyyy", UNSHOWN),
        (f"m#x{_S}", _S, UNSHOWN),
        ("m#a-pkg:a/b?x=https://***:***@h", f"pkg:a/b?x=https://u:{_S}@h", None),
        ("m#a-pkg:a/b?x=https://h?token=***", f"pkg:a/b?x=https://h?token={_S}", None),
        (f"m#a-pkg:a/b?x=http:/ /u :{_S}@h", f"pkg:a/b?x=http:/ /u :{_S}@h", UNSHOWN),
        (f"a:{_S}", f"b:{_S}@h:o/r", f"a:{_S}"),
    ],
    ids=(
        "masked no-credential whole pointer encoded-twice cut found-again"
        " cut-unmasked no-at nested nested-query nested-left other"
    ).split(),
)
def test_a_text_is_hidden_when_masking_leaves_it(
    text: str, value: str, shown: str | None
) -> None:
    start = raw_start(value, shown_address(value))
    assert shown_or_hidden(text, start, value) == (shown or text)


@pytest.mark.parametrize(
    ("key", "shown"),
    [
        (f"https://u:{_S}@h/x", "https://***:***@h/x"),
        (f"https:/ /u :{_S}%40h.example/x", UNSHOWN),
        (f"C://u:{_S} b@h/x", UNSHOWN),
    ],
    ids=["masked", "encoded-at", "drive"],
)
def test_a_registry_line_hides_a_key_masking_leaves(key: str, shown: str) -> None:
    assert f"URL={shown}:" in str(registry_key_credentials_error(key))


@pytest.mark.parametrize("key", _BROKEN.values(), ids=list(_BROKEN))
def test_a_registry_line_shows_no_part_of_a_token(key: str) -> None:
    line = bare(str(registry_key_credentials_error(key)))
    assert not [part for part in _PARTS if part in line]


@pytest.mark.parametrize(
    "value",
    [
        f"glpat-{_BODY}",
        f"glpat-{_BODY[:4]}\u200b{_BODY[4:]}",
        f"{_FIXED}\u200bx",
    ],
    ids=["as-written", "broken", "word-after-it"],
)
@pytest.mark.parametrize(
    ("shown", "shows"), [(_PARTS[0], True), (_PARTS[1], True), ("glpat-***", False)]
)
def test_a_start_or_an_end_of_a_token_shows_it(
    shown: str, shows: bool, value: str
) -> None:
    assert shows_token(f"see {shown}", value) is shows


@pytest.mark.parametrize(("rounds", "shows"), [(1, True), (3, True), (4, False)])
def test_a_token_is_read_as_often_encoded_as_a_line_is(
    rounds: int, shows: bool
) -> None:
    value = f"glpat-{_BODY}".replace("D", "%" + "25" * (rounds - 1) + "44")
    assert shows_token(_PARTS[0], value) is shows


def _candidate(value: str) -> list[dict[str, Any]]:
    """A conflict record that states *value*."""
    values = [{"source": "a", "value": value}, {"source": "b", "value": "2"}]
    record = {"field": "version", "candidate": values, "kind": "conflict"}
    text = json.dumps({"schema": f"{SCHEMA_BASE}conflict/1", **record})
    return [
        {"type": "Annotation", "contentType": "application/json", "statement": text}
    ]


@pytest.mark.parametrize("value", _BROKEN.values(), ids=list(_BROKEN))
@pytest.mark.parametrize("made", [_graph, _candidate], ids=["name", "conflict"])
@pytest.mark.parametrize("policy", _POLICIES)
def test_no_line_of_any_kind_shows_a_part_of_a_token(
    caplog: pytest.LogCaptureFixture,
    policy: str,
    made: Callable[[str], list[dict[str, Any]]],
    value: str,
) -> None:
    graph = made(value)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        stated = mask_graph_values(graph)
        try:
            check_graph_credentials(graph, _POLICIES[policy](value), stated=stated)
        except ValueError:
            assert policy == "refuse"
    said = bare(" ".join(record.getMessage() for record in caplog.records))
    assert "credential" in said
    assert not [part for part in _PARTS if part in said]


#: What stands in a token that starts in a URL of a text and ends past it.
_GOES_ON = {
    "escaped-control": r"\u0001",
    "escaped-format": r"\u200b",
    "printed-control": r"\x01",
    "line-break": "\n",
    "two": r"\u0001" + "\n",
}


def _after(between: str) -> str:
    return f"p{_WEAK}&x=glpat-{_BODY[:9]}{between}{_BODY[9:]}"


def _text(value: str) -> list[dict[str, Any]]:
    return [{"type": "P", "description": f"see https://h.example/{value}"}]


def _comment(value: str) -> list[dict[str, Any]]:
    return [{"type": "P", "comment": f"see https://h.example/{value}"}]


@pytest.mark.parametrize(
    ("made", "value"),
    [(_graph, value) for value in _WEAKLY.values()]
    + [(_graph, _after(r"\x01"))]
    + [(_comment, value) for value in list(_WEAKLY.values())[:2]]
    + [(_comment, _after(between)) for between in _GOES_ON.values()]
    + [(_text, _after(between)) for between in _GOES_ON.values()],
    ids=[*_WEAKLY, "printed-control-in-it"]
    + ["comment-control-in-it", "comment-weak-beside-it"]
    + [f"comment-{name}" for name in _GOES_ON]
    + [f"text-{name}" for name in _GOES_ON],
)
def test_no_line_of_a_weak_value_shows_a_part_of_a_token(
    caplog: pytest.LogCaptureFixture,
    made: Callable[[str], list[dict[str, Any]]],
    value: str,
) -> None:
    graph = made(value)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        check_graph_credentials(
            graph, CredentialPolicy(), stated=mask_graph_values(graph)
        )
    said = [record.getMessage() for record in caplog.records]
    assert said and len(said) == len(set(said))
    assert any(line.startswith(f"URL={UNSHOWN}: ") for line in said)
    assert not [part for part in _PARTS if part in bare(" ".join(said))]


def test_the_text_after_a_url_is_read_only_where_needed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Else a text of many URLs takes many times as long."""
    read: list[str] = []

    def spy(shown: str, _value: str) -> bool:
        read.append(shown)
        return False

    monkeypatch.setattr(unshown, "shows_token", spy)
    urls = [f"https://h.example/{at}{_WEAK}" for at in range(9)]
    urls.append("https://h.example/p?code=***&x=glpat-Ab3")
    graph = [{"type": "P", "description": " ".join(urls).replace("***", "made-up")}]
    assert len(mask_graph_values(graph).as_written) == len(urls)
    assert read == urls[-1:]


def test_a_line_shows_a_url_when_the_text_after_it_adds_nothing(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = _comment(f"p{_WEAK}&x=Ab3cDe5fG\nh7jKl9mNp2q and glpat-{_BODY}")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        stated = mask_graph_values(graph)
        check_graph_credentials(graph, CredentialPolicy(), stated=stated)
    said = [record.getMessage() for record in caplog.records]
    shown = "URL=https://h.example/p?code=***&x=Ab3cDe5fG: "
    assert [line for line in said if line.startswith(shown)]


@pytest.mark.parametrize(
    ("made", "text", "ends", "shown"),
    [
        (_candidate, f"x-{_BROKEN['control-in-it']}", ("", "&a=1"), UNSHOWN),
        (_comment, _WEAKLY["weak-beside-it"], ("", "&a=1"), UNSHOWN),
        (_candidate, "see https://u:made-up@h.example/x y", ("", "\n"), None),
    ],
    ids=["records", "weak", "last-line-break"],
)
def test_two_values_shown_alike_are_said_once(
    caplog: pytest.LogCaptureFixture,
    made: Callable[[str], list[dict[str, Any]]],
    text: str,
    ends: tuple[str, str],
    shown: str | None,
) -> None:
    graph = [*made(text + ends[0]), *made(text + ends[1])]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        check_graph_credentials(
            graph, CredentialPolicy(), stated=mask_graph_values(graph)
        )
    said = [record.getMessage() for record in caplog.records]
    assert len(said) == 1
    assert said[0].startswith(f"URL={shown or 'see https://***:***@h.example/x y'}: ")


def test_an_address_is_shown_unless_a_text_it_was_made_of_is_in_it() -> None:
    shown = f"https://h.example/{_BODY}?code=***"
    assert address_shown(shown) == shown
    assert address_shown(shown, "other", f"glpat-{_BODY}") == UNSHOWN
