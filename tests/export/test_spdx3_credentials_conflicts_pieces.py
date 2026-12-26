# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A credential of a conflict record is masked wherever a copy of it stands
(:mod:`pitloom.export._spdx3_credentials._pieces`).

See also: tests/export/test_spdx3_credentials_conflicts.py (the records),
tests/test_credential_surfaces_conflicts_copies.py (end to end).
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import pytest

from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import (
    _conflicts,
    check_graph_credentials,
    mask_graph_values,
)
from pitloom.export._spdx3_credentials._conflicts import mask_conflict_records
from pitloom.export._spdx3_credentials._pieces import Pieces
from tests.export.test_spdx3_credentials_conflicts import (
    _SCHEMA,
    _annotation,
    _conflict,
)

_S = "Zq7SECRET"
_URL = f"https://u:{_S}@h.example/x"
_MASKED = "https://***:***@h.example/x"


def _masked(graph: list[dict[str, Any]], caplog: pytest.LogCaptureFixture) -> str:
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        stated = mask_graph_values(graph)
        check_graph_credentials(graph, CredentialPolicy(), stated=stated)
    assert _S not in caplog.text
    return json.dumps(graph)


@pytest.mark.parametrize(
    "value, copy, written",
    [
        (_URL, f"{_URL}/", f"{_MASKED}/"),
        (_URL + "\x07q", _URL + "%07q", _MASKED + "%07q"),
        (_URL, f"pkg:pypi/d@1.0%2B{_URL}", f"pkg:pypi/d@1.0%2B{_MASKED}"),
        (
            _URL,
            "see https%3A%2F%2Fu%3AZq7SECRET%40h.example now",
            "see https%3A%2F%2F***:***%40h.example now",
        ),
        (_URL, f"a\\u003b {_URL}\\u007cb", f"a\\u003b {_MASKED}\\u007cb"),
        (_URL, f"u:{_S}@h.example:o/r", "***:***@h.example:o/r"),
        ("key ghp_" + _S * 4, "with ghp_" + _S * 4, "with ghp_***"),
        (f"?password={_S}", f"a &password={_S}, b", "a &password=***, b"),
        (_URL, "Zq7 and u@h.example stay", "Zq7 and u@h.example stay"),
        (
            "key ghp_" + _S * 4,
            f"ghp_{'b' * 36} and ghp_{_S * 4}",
            f"ghp_{'b' * 36} and ghp_***",
        ),
        (
            f"Authorization: Bearer {_S}",
            f"Authorization: Bearer Other9kLmX2\\nAuthorization: Bearer {_S}",
            "Authorization: Bearer Other9kLmX2\\nAuthorization: Bearer ***",
        ),
    ],
    ids=[
        "slash",
        "encoded-control",
        "purl",
        "percent-encoded",
        "comment-escapes",
        "scp",
        "token",
        "parameter",
        "unrelated",
        "another-token",
        "another-header",
    ],
)
def test_a_copy_is_masked_where_it_stands(
    value: str, copy: str, written: str, caplog: pytest.LogCaptureFixture
) -> None:
    graph = [_conflict(value, "x"), {"type": "P", "comment": copy}]
    _masked(graph, caplog)
    assert graph[1]["comment"] == written


def test_a_text_of_lines_masks_its_first_line_and_a_cut_name(
    caplog: pytest.LogCaptureFixture,
) -> None:
    first = f"  See {_URL} for " + "y " * 60
    text = f"{first}\nrest"
    graph = [
        _conflict(text, "MIT"),
        {"type": "P", "name": first.strip(), "description": text},
        {"type": "P", "name": first.strip()[:30] + "..."},
    ]
    assert _S not in _masked(graph, caplog)
    assert graph[1]["name"] == first.strip().replace(_URL, _MASKED)
    assert graph[1]["description"] == text.replace(_URL, _MASKED)


@pytest.mark.parametrize(
    "statement",
    [
        '{{"kind":"conflict","schema":"{s}","value":"{u}","value":"x"}}',
        '{{"kind":"conflict","schema":"{s}","candidates":[{{"{u}":"x"}}]}}',
        '{{"candidates":[{{"{u}":1,"{v}":2}}],"kind":"conflict","schema":"{s}"}}',
    ],
    ids=["repeated-key", "key", "keys-alike-once-masked"],
)
def test_a_record_s_keys_hold_no_credential(
    statement: str, caplog: pytest.LogCaptureFixture
) -> None:
    filled = statement.format(s=_SCHEMA + "conflict/1", u=_URL, v=_URL + "2"[:0])
    filled = filled.replace(f'"{_URL}":2', f'"https://v:{_S}2@h.example/x":2')
    graph = [_annotation(filled)]
    assert _S not in _masked(graph, caplog)
    assert json.loads(graph[0]["statement"])["kind"] == "conflict"


def test_another_json_statement_keeps_its_form_and_other_values(
    caplog: pytest.LogCaptureFixture,
) -> None:
    other = {"url": _URL, "u2": "https://h.example/?token=other", "n": [1, {_URL: 2}]}
    kept = '{ "z": "see?k=1&a=2" }'
    graph = [_conflict(_URL, "x"), _annotation(json.dumps(other)), _annotation(kept)]
    _masked(graph, caplog)
    assert json.loads(graph[1]["statement"]) == {
        "url": _MASKED,
        "u2": "https://h.example/?token=other",
        "n": [1, {_MASKED: 2}],
    }
    assert graph[2]["statement"] == kept


def test_prose_after_a_secret_parameter_stays(
    caplog: pytest.LogCaptureFixture,
) -> None:
    text = f"See {_URL}?code=1 for the terms. All other text stays."
    graph = [_conflict(text, "x"), {"type": "P", "description": text}]
    _masked(graph, caplog)
    assert graph[1]["description"] == (
        f"See {_MASKED}?code=*** for the terms. All other text stays."
    )


@pytest.mark.parametrize(
    "unit",
    [
        f"https://u:{_S}@h{{}}.example/x ",
        f"?password={_S}{{}} ",
        "u:p{}@h ",
        "a//@b{} ",
    ],
    ids=["urls", "parameters", "words", "slashes"],
)
def test_a_hostile_fragment_is_masked_in_time(unit: str) -> None:
    values = [unit.format(i) for i in range(2000)]
    graph = [_conflict(*values), {"type": "P", "description": "".join(values)}]
    graph += [{"type": "P", "name": "n..."} for _ in range(2000)]
    started = time.monotonic()
    mask_graph_values(graph)
    assert time.monotonic() - started < 30


@pytest.mark.parametrize(
    "value, copy, written",
    [
        (
            f"Authorization: Bearer {_S}abc",
            f"then Authorization: Bearer {_S}abc.",
            "then Authorization: Bearer ***.",
        ),
        (
            f"Authorization: Basic {_S}//a==",
            f"a Basic {_S}//a== b",
            "a Basic *** b",
        ),
        (f"X-Api-Key: {_S[:5]}", f"see X-Api-Key: {_S[:5]}", "see X-Api-Key: ***"),
        (f"Cookie: a={_S}; b=c", f"Cookie: a={_S} now", "Cookie: a=*** now"),
        (
            "Authorization: Bearer documentation",
            "the documentation in no header",
            "the documentation in no header",
        ),
        (_URL, f"{_URL} and {_URL}", f"{_MASKED} and {_MASKED}"),
        (_URL, f"{_URL}?next={_URL}", f"{_MASKED}?next={_MASKED}"),
        (_URL, "%2525252525252540 " + _URL, "%2525252525252540 " + _MASKED),
        ("x", f"{_URL} of no record", f"{_URL} of no record"),
    ],
    ids=[
        "bearer",
        "basic-with-slashes",
        "short-key",
        "cookie",
        "plain-word",
        "twice",
        "inside",
        "encoded-past-the-rounds",
        "no-record",
    ],
)
def test_each_piece_of_any_record_is_masked_elsewhere(
    value: str, copy: str, written: str, caplog: pytest.LogCaptureFixture
) -> None:
    graph = [_conflict("y"), _conflict(value), {"type": "P", "comment": copy}]
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        mask_graph_values(graph)
    assert graph[2]["comment"] == written


def test_an_id_in_a_record_is_never_masked() -> None:
    ids = {"element": _URL, "namespace": [_URL], "ref": _URL, "unified": [_URL]}
    statement = {"kind": "conflict", "schema": _SCHEMA + "conflict/1", **ids}
    graph = [_annotation({**statement, "value": _URL}), {"type": "P", "spdxId": _URL}]
    mask_graph_values(graph)
    assert json.loads(graph[0]["statement"]) == {**statement, "value": _MASKED}
    assert graph[1]["spdxId"] == _URL


_HUGE = "1" + "0" * 400


@pytest.mark.parametrize(
    "statement",
    [
        '{{ "kind": "conflict", "schema": "{s}", "value": "a", "value": "b" }}',
        f'{{{{"kind":"conflict","schema":"{{s}}","n":{_HUGE}}}}}',
        "[" * 100_000 + "]" * 100_000,
        '"a plain string"',
        "not JSON",
    ],
    ids=["plain-form", "huge-integer", "deep", "no-container", "not-json"],
)
def test_a_statement_that_is_not_rewritten_stays_as_it_is(statement: str) -> None:
    filled = statement.format(s=_SCHEMA + "conflict/1")
    graph = [_conflict(_URL), _annotation(filled)]
    mask_graph_values(graph)
    assert graph[1]["statement"] == filled
    assert _S not in graph[0]["statement"]


def test_keys_alike_once_masked_in_another_statement_are_both_kept() -> None:
    other = {_URL: 1, _URL.replace(_S, _S + "2"): 2}
    graph = [_conflict(_URL, _URL.replace(_S, _S + "2")), _annotation(other)]
    mask_graph_values(graph)
    assert list(json.loads(graph[1]["statement"]).values()) == [2, 1]


def test_a_cut_name_is_masked_and_a_mere_prefix_is_not() -> None:
    line = f"see {_URL} for more"
    graph = [
        _conflict(line),
        {"type": "P", "name": "see https://u:Zq7S...", "summary": "see ..."},
        {"type": "P", "name": "see https://u:Zq7S", "comment": "zzz..."},
    ]
    mask_graph_values(graph)
    assert graph[1] == {
        "type": "P",
        "name": "see https://***:**...",
        "summary": "see ...",
    }
    assert graph[2]["name"] == "see https://u:Zq7S"


@pytest.mark.parametrize(
    "values, lines",
    [
        ([_URL, _URL.replace(_S, _S + "2")], 1),
        ([f"https://u:{_S}@h.example/{'p' * 9000}"], 1),
        ([f"{_URL}?session=abc"], 1),
        (["https://h.example/x?session=abc"], 0),
    ],
    ids=["one-mask-two-values", "long", "with-weak", "weak-only"],
)
def test_each_mask_is_said_once(
    values: list[str], lines: int, caplog: pytest.LogCaptureFixture
) -> None:
    graph = [_conflict(*values)]
    _masked(graph, caplog)
    said = [r for r in caplog.messages if "a conflict record holds" in r]
    assert len(said) == lines
    assert all("p" * 9000 not in line for line in said)


def test_a_value_that_a_line_of_its_own_names_is_not_said_again(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = [_conflict(_URL), {"type": "P", "software_homePage": _URL + "2"}]
    _masked(graph, caplog)
    assert caplog.text.count("conflict-masked") <= 1


@pytest.mark.parametrize(
    "value, written",
    [
        (
            f"{_URL}?code=&password={_S} x",
            f"{_MASKED}?code=***&password=***",
        ),
        (
            f"https://h.example/x y?password={_S}&session=abc",
            "https://h.example/x y?password=***&session=***",
        ),
    ],
    ids=["empty-code", "session-with-space"],
)
def test_a_url_with_a_space_is_masked_whole(
    value: str, written: str, caplog: pytest.LogCaptureFixture
) -> None:
    graph = [_conflict(value, of="download_url")]
    _masked(graph, caplog)
    assert json.loads(graph[0]["statement"])["candidates"][0]["value"] == written


def test_a_record_that_cannot_be_written_is_left(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(_: object) -> str:
        raise RecursionError

    monkeypatch.setattr(_conflicts, "canonical_json", fail)
    graph = [_conflict(_URL)]
    before = graph[0]["statement"]
    mask_conflict_records(graph)
    assert graph[0]["statement"] == before


_PASSWORD = f"{_S}/a b"


def _url(password: str) -> str:
    return f"https://u:{password}@h.example/x"


@pytest.mark.parametrize(
    "value, copy, written",
    [
        (
            _url(f"{_S}%2Fq"),
            f"git%2Bhttps%3A%2F%2Fu%3A{_S}%252Fq%40h.example",
            "git%2Bhttps%3A%2F%2F***:***%40h.example",
        ),
        (_url(f"{_S}%2fq"), _url(f"{_S}%2Fq"), _MASKED),
        (_url(f"{_S}%5Cq"), _url(f"{_S}\\q"), _MASKED),
        (
            f"https://h.example/?token={_S}%26b",
            f"u=https%3A%2F%2Fh.example%2F%3Ftoken%3D{_S}%2526b",
            "u=https%3A%2F%2Fh.example%2F%3Ftoken%3D***",
        ),
        (_url(f"{_S}\\q"), _url(f"{_S}\\q") + "/", _MASKED + "/"),
        (
            "ssh://git@h.example/o https://git@h.example/o",
            "git+ssh://git@h.example/o",
            "git+ssh://git@h.example/o",
        ),
    ],
    ids=[
        "encoded-slash",
        "lower-case-hex",
        "encoded-backslash",
        "encoded-ampersand",
        "backslash",
        "account-name",
    ],
)
def test_an_encoded_copy_is_compared_decoded(
    value: str, copy: str, written: str, caplog: pytest.LogCaptureFixture
) -> None:
    graph = [_conflict(value, "x"), {"type": "P", "comment": copy}]
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        mask_graph_values(graph)
    assert graph[1]["comment"] == written


@pytest.mark.parametrize("mark", list("=([<\"'`>+]"))
@pytest.mark.parametrize("prefix", ["", "git+", "vcs_url=git+"])
def test_an_scp_password_with_a_mark_is_masked_in_a_copy(
    mark: str, prefix: str, caplog: pytest.LogCaptureFixture
) -> None:
    value = f"u:{_S}{mark}k@h.example:o/r"
    graph = [_conflict(value), {"type": "P", "comment": f"see {prefix}{value}"}]
    assert _S not in _masked(graph, caplog)
    assert graph[1]["comment"] == f"see {prefix}***:***@h.example:o/r"


def test_a_number_json_cannot_spell_is_not_rewritten_as_infinity(
    caplog: pytest.LogCaptureFixture,
) -> None:
    other = f'{{"n":1e400,"url":"{_URL}"}}'
    graph = [_conflict(_URL), _annotation(other)]
    _masked(graph, caplog)
    assert graph[1]["statement"] == other.replace(_URL, _MASKED)


def test_a_header_s_word_stays_outside_a_header(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = [
        _conflict("Handles the X-Api-Key: requests header"),
        {"type": "software_Package", "name": "requests"},
        {
            "type": "Relationship",
            "relationshipType": "dependsOn",
            "comment": "requests",
        },
    ]
    before = json.dumps(graph[1:])
    _masked(graph, caplog)
    assert json.dumps(graph[1:]) == before


@pytest.mark.parametrize(
    "value",
    [
        "u:%s@h.example:o/r",
        '{"repo":"u:%s@h.example:o/r","k":1}',
        "pkg:generic/x?vcs_url=git%%2Bu:%s@h.example:o%%2Fr",
        "repo=u:%s@h.example:o/r",
        "(u:%s@h.example:o/r)",
    ],
    ids=["plain", "json", "purl", "equals", "bracket"],
)
def test_the_text_before_an_scp_address_stays(
    value: str, caplog: pytest.LogCaptureFixture
) -> None:
    plain = f"u:{_S}@h.example:o/r"
    graph = [_conflict(value % _S), {"type": "P", "comment": plain}]
    _masked(graph, caplog)
    written = json.loads(graph[0]["statement"])["candidates"][0]["value"]
    assert written == (value % _S).replace(f"u:{_S}", "***:***")
    assert graph[1]["comment"] == "***:***@h.example:o/r"


_RANDOM = "Zq7Kx9Wm2Pv4"


def test_a_random_token_is_masked_alone_in_free_text_only() -> None:
    text = f"use {_RANDOM}. or k={_RANDOM}, not x{_RANDOM} or {_RANDOM}/y"
    record = {"kind": "conflict", "schema": _SCHEMA + "conflict/1"}
    other = {**record, "field": "description", "candidates": [{"value": text}]}
    named = {**record, "field": "name", "candidates": [{"value": _RANDOM}]}
    graph = [
        _conflict(f"Authorization: Bearer {_RANDOM}"),
        _annotation(other),
        _annotation(named),
        {"type": "simplelicensing_SimpleLicensingText", "name": text},
        {"type": "software_Package", "name": _RANDOM, "description": text},
    ]
    named_before = graph[2]["statement"]
    mask_graph_values(graph)
    shown = f"use ***. or k=***, not x{_RANDOM} or {_RANDOM}/y"
    assert json.loads(graph[1]["statement"])["candidates"][0]["value"] == shown
    assert graph[2]["statement"] == named_before
    assert graph[3]["name"] == graph[4]["description"] == shown
    assert graph[4]["name"] == _RANDOM


def test_a_header_token_before_an_exclamation_mark_is_masked() -> None:
    """``!`` ends a token in prose."""
    graph: list[dict[str, Any]] = [
        _conflict("Authorization: Bearer Zq7abcd1234"),
        {"type": "software_Package", "description": "Use Zq7abcd1234!"},
    ]
    mask_graph_values(graph)
    assert graph[1]["description"] == "Use ***!"


def test_a_credential_masked_already_is_no_copy_of_another() -> None:
    header = "Authorization: Digest response=***"
    held = mask_conflict_records([_conflict(f"{_URL}\n{header}", "x")])
    held.note([header])
    assert not held.staying()
    held.note([_URL])
    assert held.staying()


def test_two_credentials_that_overlap_are_masked_to_the_end_of_the_later() -> None:
    held = Pieces()
    held.learn(f"https://u:p?token={_S}@h.example/x")
    assert held.replaced(f"https://u:p?token={_S}@h.example/x") == "https://***:***"
