# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The exporter's masking of the credentials of a conflict record
(:mod:`pitloom.export._spdx3_credentials._conflicts`).

See also: tests/test_credential_surfaces_conflicts.py (the routes).
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import pytest

from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy, full_fingerprint
from pitloom.export._spdx3_credentials import (
    check_graph_credentials,
    mask_graph_values,
)
from pitloom.export._spdx3_credentials._pieces import Pieces

_S = "Zq7SECRET"
_URL = f"https://u:{_S}@h.example/x"
_MASKED = "https://***:***@h.example/x"
_SCHEMA = "https://bact.github.io/pitloom/provenance/"
_TOKEN = "ghp_" + "a" * 36


def _annotation(statement: object, **more: Any) -> dict[str, Any]:
    if not isinstance(statement, str):
        statement = json.dumps(statement, separators=(",", ":"), sort_keys=True)
    return {
        "type": "Annotation",
        "spdxId": "https://e.example/d#Annotation-1",
        "contentType": "application/json",
        "statement": statement,
        **more,
    }


def _conflict(
    *values: str, schema: str = "conflict/1", of: str = "f"
) -> dict[str, Any]:
    candidates = [{"source": "Source: a", "value": value} for value in values]
    return _annotation(
        {
            "candidates": candidates,
            "field": of,
            "kind": "conflict",
            "schema": _SCHEMA + schema,
        }
    )


def _values(element: dict[str, Any]) -> list[str]:
    return [c["value"] for c in json.loads(element["statement"])["candidates"]]


@pytest.mark.parametrize(
    "value, written",
    [
        (_URL, _MASKED),
        (f"see {_URL} now", f"see {_MASKED} now"),
        (f"line\nsee {_URL}", f"line\nsee {_MASKED}"),
        (f"foo @ {_URL}", f"foo @ {_MASKED}"),
        (f"https\\u200b://u:{_S}@h.example/x", "https\\u200b://***:***@h.example/x"),
        (f"https://u:{_S}@h.example\\u200b/x", "https://***:***@h.example\\u200b/x"),
        (f"{_URL}?code={_S}", f"{_MASKED}?code=***"),
        (f"key {_TOKEN}", "key ghp_***"),
        ("ssh://git@github.com/o/m", "ssh://git@github.com/o/m"),
        ("https://h.example/x?session=abc", "https://h.example/x?session=abc"),
        ("A B <a@b.example>, C <c@d.example>", "A B <a@b.example>, C <c@d.example>"),
        ("GPL-2.0-only", "GPL-2.0-only"),
        (">=1.2,<2", ">=1.2,<2"),
    ],
    ids=[
        "url",
        "prose",
        "lines",
        "direct-reference",
        "escape-in-scheme",
        "escape-in-host",
        "with-code",
        "token",
        "ssh-account",
        "weak-name",
        "emails",
        "licence",
        "specifier",
    ],
)
def test_a_candidate_s_value_is_masked_once(value: str, written: str) -> None:
    graph = [_conflict(value)]
    mask_graph_values(graph)
    assert _values(graph[0]) == [written]
    before = graph[0]["statement"]
    mask_graph_values(graph)
    assert graph[0]["statement"] == before


@pytest.mark.parametrize(
    "of, whole",
    [
        *(
            ("home_page_url", True),
            ("download_url", True),
            ("project_url.Docs", True),
            ("home_page_url.Docs", False),
        ),
        *(("package_url", True), ("config_source_uri", True), ("locator", True)),
        *(("name", False), ("version", False), ("description", False)),
        *(
            ("licence", False),
            ("hyperparameter.url", False),
            ("metric.accuracy", False),
        ),
    ],
)
def test_white_space_is_part_of_a_url_field_s_value_alone(of: str, whole: bool) -> None:
    """A URL ends at white space in text: no word after it is lost, and an
    address after it is no password, but a password may hold some."""
    values = (
        f"https://h.example/?token={_S} x",
        f"https://u:{_S} x@h.example/x?token={_S} y",
        "https://h.example: ask me@x.example",
        "https://h.example:80 or me@x.example",
    )
    graph = [_conflict(*values, of=of)]
    mask_graph_values(graph)
    if whole:
        masks = ["https://h.example/?token=***", f"{_MASKED}?token=***"]
        assert _values(graph[0]) == [*masks, *["https://***:***@x.example"] * 2]
    else:
        masks = ["https://h.example/?token=*** x", f"{_MASKED}?token=*** y"]
        assert _values(graph[0]) == [*masks, *values[2:]]


@pytest.mark.parametrize("first", ["home_page_url", "description"])
def test_one_value_is_read_as_each_field_that_holds_it(first: str) -> None:
    value = f"https://h.example/?token={_S} x"
    second = {"home_page_url": "description", "description": "home_page_url"}[first]
    package = {"software_homePage": value, "description": value, "summary": value}
    graph = [_conflict(value, of=first), _conflict(value, of=second), package]
    mask_graph_values(graph)
    masks = {
        "home_page_url": "https://h.example/?token=***",
        "description": "https://h.example/?token=*** x",
    }
    assert [_values(one) for one in graph[:2]] == [[masks[first]], [masks[second]]]
    assert package == {
        "software_homePage": masks["home_page_url"],
        "description": masks["description"],
        "summary": masks["description"],
    }


@pytest.mark.parametrize(
    "value, written",
    [
        (f"{_URL} b?code={_S}", f"{_MASKED} b?code=***"),
        (f"{_URL}?code={_S} b", f"{_MASKED}?code=*** b"),
        (f"https://h.example/?token={_S}\tb", "https://h.example/?token=***\tb"),
        (f"https://h.example/?token={_S}\fb", "https://h.example/?token=***\fb"),
        (
            f"https://h.example/?token={_S}\\u000cb",
            "https://h.example/?token=***\\u000cb",
        ),
        (
            f"https://h.example/?token={_S}\\u2028b",
            "https://h.example/?token=***\\u2028b",
        ),
        (f"https://h.example/?token={_S}\\u200bb", "https://h.example/?token=***"),
    ],
    ids=["code-later", "code", "tab", "feed", "escaped-feed", "2028", "zero-width"],
)
def test_a_text_that_starts_with_a_url_keeps_its_words(
    value: str, written: str
) -> None:
    graph = [_conflict(value, of="description"), {"description": value}]
    mask_graph_values(graph)
    assert _values(graph[0]) == [written]
    assert graph[1]["description"] == written


_SPACED = [
    # value, as text, as the value of a URL field
    (f"?token={_S} S5x word", "?token=*** S5x word", "?token=***"),
    (f"?token= {_S} word", "?token=*** word", "?token=***"),
    (f"?token= {_S}", "?token=***", "?token=***"),
    (f"?token=***{_S} word", "?token=*** word", "?token=***"),
]


@pytest.mark.parametrize("of", ["description", "home_page_url"])
@pytest.mark.parametrize(
    "tail, text, page", _SPACED, ids=["words", "gap", "gap-only", "stars"]
)
def test_each_copy_is_masked_as_its_own_field(
    tail: str, text: str, page: str, of: str
) -> None:
    at = "https://h.example/"
    copy = {"software_homePage": at + tail, "description": at + tail}
    other = {"software_homePage": f"{at}z{tail}"}
    graph = [_conflict(at + tail, of=of), copy, other]
    mask_graph_values(graph)
    assert _values(graph[0]) == [at + (page if of == "home_page_url" else text)]
    assert copy == {"software_homePage": at + page, "description": at + text}
    assert other == {"software_homePage": f"{at}z{page}"}


@pytest.mark.parametrize("own", [True, False], ids=["pitloom", "foreign"])
@pytest.mark.parametrize("of", ["description", "home_page_url"])
def test_a_statement_that_copies_a_value_is_masked_by_its_key(
    of: str, own: bool
) -> None:
    value = f"https://h.example/?token={_S} S5x word"
    schema = f"{SCHEMA_BASE}unification/2" if own else "https://o.example/1"
    said = {"home_page_url": value, "description": [value], "schema": schema}
    note = {
        "type": "Annotation",
        "contentType": "application/json",
        "statement": canonical_json(said),
    }
    mask_graph_values([_conflict(value, of=of), note])
    assert json.loads(note["statement"]) == {
        "home_page_url": "https://h.example/?token=***",
        "description": ["https://h.example/?token=*** S5x word"],
        "schema": schema,
    }


@pytest.mark.parametrize(
    "user",
    [
        f"u:1234 {_S}",
        f"u: {_S}",
        f"us er:{_S}",
        f"{_S} Zq6@x",
        f"first.last:{_S} pw",
        f"u:{_S} pw",
    ],
)
@pytest.mark.parametrize("of", ["description", "home_page_url"])
def test_a_user_information_with_white_space_is_masked(user: str, of: str) -> None:
    graph = [_conflict(f"https://{user}@h.example/x", of=of)]
    mask_graph_values(graph)
    assert _values(graph[0]) == [_MASKED]


@pytest.mark.parametrize(
    "host",
    ["h.example", "h.example:", "h.example:80", "h.example,", "localhost", "[::1]:80"],
)
def test_an_address_after_a_host_is_text(host: str) -> None:
    value = f"https://{host} ask me@x.example ?token={_S}"
    graph = [_conflict(value, of="description"), {"summary": value}]
    mask_graph_values(graph)
    assert _values(graph[0]) == [value.replace(_S, "***")]
    assert graph[1]["summary"] == value.replace(_S, "***")


def test_a_secret_that_starts_like_a_mask_is_masked_in_a_copy() -> None:
    value = f"https://h.example/?token=***{_S}"
    graph = [_conflict(value, of="description"), {"description": f"see {value}"}]
    mask_graph_values(graph)
    assert graph[1]["description"] == "see https://h.example/?token=***"


def test_many_openings_of_a_text_take_linear_time() -> None:
    """The start of the text is looked at once, not once per URL in it."""
    value = " https://a:b" + " c@h.example/ https://u:p q@h/" * 15_000
    started = time.monotonic()
    Pieces().learn(value, prose=True)
    assert time.monotonic() - started < 30


def test_values_that_differ_in_the_credential_stay_two_and_ids_stay() -> None:
    graph = [_conflict(_URL, _URL.replace(_S, _S + "2"), schema="conflict/2")]
    graph[0]["spdxId"] = _URL
    mask_graph_values(graph)
    assert _values(graph[0]) == [_MASKED, _MASKED]
    assert graph[0]["spdxId"] == _URL


def test_every_copy_of_a_value_is_masked_but_for_an_id() -> None:
    text = f"see {_URL} " + "x" * 90
    fields = {"field": {"a": {"note": _URL}}, "kind": "fields"}
    fields["schema"] = _SCHEMA + "fields/2"
    foreign = json.dumps({"kind": "other", "url": _URL})
    graph: list[dict[str, Any]] = [
        _annotation(fields, spdxId="https://e.example/d#a"),
        _annotation(foreign, spdxId="https://e.example/d#b"),
        {
            "type": "software_Package",
            "spdxId": _URL,
            "software_homePage": _URL,
            "software_downloadLocation": _URL + "/y",
            "name": f"see {_URL}...",
            "comment": f"Metadata provenance: url: Source: a | Value: {_URL}",
            "description": f"about {_URL}.",
        },
        {"type": "simplelicensing_SimpleLicensingText", "name": text[:30] + "..."},
        {"type": "software_Package", "name": f"see https://u:{_S[:4]}..."},
        _conflict(_URL, text),
    ]
    mask_graph_values(graph)
    assert graph[2]["spdxId"] == _URL
    rest = json.dumps([*graph[:2], graph[2] | {"spdxId": ""}, *graph[3:]])
    assert _S[:4] not in rest
    assert graph[2]["software_downloadLocation"] == _MASKED + "/y"


@pytest.mark.parametrize(
    "element",
    [
        _annotation({"kind": "conflict", "schema": "urn:other", "value": _URL}),
        _annotation({"kind": "unification", "schema": _SCHEMA + "x", "value": _URL}),
        _annotation(f"conflict {_URL}"),
        _annotation([_URL]),
        _conflict(_URL) | {"contentType": "text/plain"},
    ],
    ids=["schema", "kind", "not-json", "not-object", "content-type"],
)
def test_what_is_no_conflict_record_of_pitloom_is_passed_on(
    element: dict[str, Any],
) -> None:
    before = dict(element)
    mask_graph_values([element])
    assert element == before


@pytest.mark.parametrize(
    "refuse, accept", [(False, False), (True, False), (True, True)]
)
def test_the_lines_of_a_masked_value(
    refuse: bool, accept: bool, caplog: pytest.LogCaptureFixture
) -> None:
    accepted = frozenset({full_fingerprint(_URL)} if accept else ())
    policy = CredentialPolicy(accepted=accepted, refuse=refuse)
    graph = [_conflict(_URL, f"see {_URL}")]
    stated = mask_graph_values(graph)
    caplog.set_level(logging.WARNING)
    if refuse and not accept:
        with pytest.raises(ValueError):
            check_graph_credentials(graph, policy, stated=stated)
    else:
        check_graph_credentials(graph, policy, stated=stated)
    said = "\n".join(caplog.messages)
    assert _S not in said
    masked = [m for m in caplog.messages if "the SBOM states it masked" in m]
    assert len(masked) == (1 if refuse and not accept else 2)
    assert "as written" not in said
    assert "matches no" not in said


@pytest.mark.parametrize(
    ("field", "key"),
    [("description", "description"), ("source_info", "software_sourceInfo")],
)
def test_a_bare_secret_of_free_text_is_masked_beside_its_header(
    field: str, key: str
) -> None:
    """In the other candidate, and in the element's own text."""
    secret = "dXNlcjpodW50ZXIyc2VjcmV0"
    bare = f"the value {secret} leaked"
    graph = [
        _conflict(f"why: Authorization: Basic {secret}", bare, of=field),
        {"type": "software_Package", key: bare},
    ]
    mask_graph_values(graph)
    assert graph[1][key] == "the value *** leaked"
    assert _values(graph[0])[1] == "the value *** leaked"
