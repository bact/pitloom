# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A statement of an earlier release is left byte for byte, in any JSON form
and beside a conflict record, and what it holds is told of
(:mod:`pitloom.export._spdx3_credentials._mask`).

See also: tests/export/test_spdx3_credentials_statements.py (what the check
reads of one) and tests/export/test_spdx3_credentials_conflicts_pieces.py
(copies in other strings).
"""

from __future__ import annotations

import json
import logging
import time
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import (
    _statements,
    check_graph_credentials,
    mask_graph_values,
)
from pitloom.export._spdx3_credentials._conflicts import Records
from pitloom.logging_config import _WARNED_ONCE
from tests.export.test_spdx3_credentials_conflicts import _conflict

_S = "Zq7SECRETab12"
_TOKEN = "ghp_" + "a1B2" * 9
_URL = f"https://u:{_S}@h.example/x"
_SCHEMA = "https://pitloom.dev/provenance/artifact-metadata/2"
_CODE = f"org/m?code={_S}"
_HEAD = f'"schema": "{_SCHEMA}"'
_STILL = "a statement of an earlier release still states it"
_GONE = "the SBOM states it masked"


def _statement(text: str) -> dict[str, Any]:
    return {
        "spdxId": "urn:o",
        "type": "Annotation",
        "contentType": "application/json",
        "statement": text,
    }


def _run(
    graph: list[dict[str, Any]],
    caplog: pytest.LogCaptureFixture,
    *,
    refuse: bool = False,
) -> list[str]:
    """The lines said of *graph*, masked and checked; none shows a secret."""
    _WARNED_ONCE.clear()
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        stated = mask_graph_values(graph)
        check_graph_credentials(graph, CredentialPolicy(refuse=refuse), stated=stated)
    assert _S not in caplog.text and _TOKEN not in caplog.text
    return [record.getMessage() for record in caplog.records]


def _nested(value: str, depth: int) -> str:
    opened, closed = '{"a": ' * depth, "}" * depth
    return f'{{{_HEAD}, "metadata": {opened}"{value}"{closed}}}'


_METADATA = {"schema": _SCHEMA, "metadata": {"general.name": [_CODE], "n": 1}}

#: Each form of an earlier release's statement holding a ``code`` value.
_FORMS = {
    "spaced": json.dumps(_METADATA),
    "indented": json.dumps(_METADATA, indent=2),
    "repeated-key": (
        f'{{{_HEAD}, "metadata": {{"general.name": "{_CODE}"}}, "metadata": {{}}}}'
    ),
    "deep": _nested(f"https://h.example/?code={_S}", 1500),
    "escaped": json.dumps(_METADATA).replace("=", "\\u003d"),
}


@pytest.mark.parametrize("form", sorted(_FORMS))
def test_any_json_form_is_left_and_its_code_value_told_of(
    form: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = _FORMS[form]
    graph = [_conflict(_URL, "x"), _statement(text)]
    said = _run(graph, caplog)
    assert graph[1]["statement"] == text
    assert any("?code=***" in line and "as written" in line for line in said)


def _unreadable(value: str) -> dict[str, str]:
    """Each form of an earlier statement holding *value* that cannot be read."""
    plain = json.dumps({"schema": _SCHEMA, "u": value})
    return {
        "bom": f"\ufeff{plain}",
        "huge-number": f'{{{_HEAD}, "n": {"9" * 5000}, "u": "{value}"}}',
        "cut-short": plain[:-1],
        "cut-in-the-string": plain[:-2],
        "escaped-slashes": plain[:-1].replace("/", "\\/"),
        "escaped-key": plain[:-1].replace('"schema"', '"\\u0073chema"'),
        "after-prose": f'{{{_HEAD}, "d": "see {value} here"',
    }


_UNREADABLE = sorted(_unreadable(""))


@pytest.mark.parametrize("value", [f"https://h.example/?code={_S}", _URL])
@pytest.mark.parametrize("form", _UNREADABLE)
def test_a_url_in_a_statement_that_cannot_be_read_is_said(
    form: str, value: str, caplog: pytest.LogCaptureFixture
) -> None:
    """With no conflict record beside it."""
    text = _unreadable(value)[form]
    graph = [_statement(text)]
    said = _run(graph, caplog)
    assert graph[0]["statement"] == text
    assert ["as written" in line or "as-is" in line for line in said] == [True]


@pytest.mark.parametrize("form", _UNREADABLE)
def test_a_password_in_a_statement_that_cannot_be_read_refuses(
    form: str, caplog: pytest.LogCaptureFixture
) -> None:
    with pytest.raises(ValueError):
        _run([_statement(_unreadable(_URL)[form])], caplog, refuse=True)


@pytest.mark.parametrize("form", _UNREADABLE)
def test_a_statement_that_cannot_be_read_is_left(
    form: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = _unreadable(_TOKEN)[form]
    graph = [_conflict(_TOKEN, "x"), _statement(text)]
    said = _run(graph, caplog)
    assert graph[1]["statement"] == text
    assert len(said) == 1
    assert _STILL in said[0] or "as written" in said[0]
    assert _GONE not in said[0]


@pytest.mark.parametrize(
    "text",
    [
        f'{{"other": {{{_HEAD}}}, "u": "{_URL}"',
        f'[{{{_HEAD}, "u": "{_URL}"}}',
    ],
    ids=["nested", "in-a-list"],
)
def test_an_unreadable_statement_in_doubt_is_an_earlier_one(
    text: str, caplog: pytest.LogCaptureFixture
) -> None:
    graph = [_conflict(_URL, "x"), _statement(text)]
    said = _run(graph, caplog)
    assert graph[1]["statement"] == text
    assert not any(_GONE in line for line in said)


#: A conflict value, and the string of an earlier statement that holds its
#: credential.
_KEPT = {
    "url-in-prose": (_URL, f"see {_URL} here"),
    "escaped-slash-value": (_URL.replace("/", "\\/"), f"see {_URL} here"),
    "bare-header-token": (f"Authorization: Bearer {_S}", _S),
    "header": (f"Authorization: Bearer {_S}", f"Authorization: Bearer {_S}"),
    "token": (_TOKEN, f"key {_TOKEN}"),
    "encoded": (_URL, f"see u%3A{_S}%40h.example"),
    "escape-as-text": (_URL, f"u:{_S[:-1]}\\u0032@h.example/x"),
    "json-in-a-string": (_URL, f'{{"u": "https:\\/\\/u:{_S}@h.example\\/x"}}'),
    "token-in-json-in-a-string": (_TOKEN, f'{{"k": "\\u0067{_TOKEN[1:]}"}}'),
}


@pytest.mark.parametrize("case", sorted(_KEPT))
def test_a_conflict_credential_an_earlier_statement_keeps_is_said(
    case: str, caplog: pytest.LogCaptureFixture
) -> None:
    value, held = _KEPT[case]
    text = json.dumps({"schema": _SCHEMA, "metadata": {"d": held}})
    graph = [_conflict(value, "x"), _statement(text)]
    said = _run(graph, caplog)
    assert graph[1]["statement"] == text
    assert [_STILL in line for line in said] == [True]
    assert not any(_GONE in line for line in said)


def test_an_escaped_slash_in_a_record_hides_no_part_of_a_credential(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = [_conflict(f"Authorization: Bearer Zq7\\/{_S}", "x")]
    _run(graph, caplog)
    assert _S not in graph[0]["statement"]


def test_a_credential_held_as_a_key_is_said(
    caplog: pytest.LogCaptureFixture,
) -> None:
    text = json.dumps({"schema": _SCHEMA, "metadata": {_TOKEN: 1}})
    graph = [_conflict(_TOKEN, "x"), _statement(text)]
    assert [_STILL in line for line in _run(graph, caplog)] == [True]
    assert graph[1]["statement"] == text


def test_only_the_credential_kept_is_said_to_stay(
    caplog: pytest.LogCaptureFixture,
) -> None:
    text = json.dumps({"schema": _SCHEMA, "metadata": {"d": f"key {_TOKEN}"}})
    graph = [_conflict(_URL, _TOKEN), _statement(text)]
    said = _run(graph, caplog)
    assert [(_STILL in line, "ghp_" in line) for line in said] == [
        (False, False),
        (True, True),
    ]
    assert _GONE in said[0]


@pytest.mark.parametrize(
    "value, refused",
    [(_URL, True), (_TOKEN, False)],
    ids=["url-value", "token-in-no-url-field"],
)
def test_in_refuse_mode(
    value: str, refused: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """The conflict's URL value refuses as it does with no earlier statement;
    a copy in prose adds no refusal of its own."""
    text = json.dumps({"schema": _SCHEMA, "metadata": {"d": f"key {value}"}})
    graph = [_conflict(value, "x"), _statement(text)]
    if refused:
        with pytest.raises(ValueError):
            _run(graph, caplog, refuse=True)
    else:
        assert any(_STILL in line for line in _run(graph, caplog, refuse=True))
    assert graph[1]["statement"] == text


def test_an_earlier_schema_nested_in_another_statement_keeps_nothing(
    caplog: pytest.LogCaptureFixture,
) -> None:
    text = json.dumps({"other": {"schema": _SCHEMA, "d": _URL}})
    graph = [_conflict(_URL, "x"), _statement(text)]
    said = _run(graph, caplog)
    assert _S not in graph[1]["statement"]
    assert not any(_STILL in line for line in said)


_PLAIN = "https://u:Zq7PLAINab12@a.example/x"


@pytest.mark.parametrize(
    "other",
    [
        "https://v:Zq7SECRET%252541b@b.example/x",
        "https://v:Zq7SECRET\\u0034b@b.example/x",
        "https://v:Zq7SECRET\u200bb@b.example/x",
        "https://v:p%E9ssZq7SECRET@b.example/x",
        "https://b.example/x?token=Zq7SECRET%2541b",
    ],
    ids=["twice-encoded", "escape-as-text", "zero-width", "not-utf-8", "parameter"],
)
def test_each_credential_one_old_string_holds_is_said(
    other: str, caplog: pytest.LogCaptureFixture
) -> None:
    held = json.dumps({"schema": _SCHEMA, "d": f"{_PLAIN} and {other}"})
    graph = [_conflict(_PLAIN, other), _statement(held)]
    said = _run(graph, caplog)
    assert graph[1]["statement"] == held
    assert [_STILL in line for line in said if "conflict" in line] == [True, True]
    assert not any(_GONE in line for line in said)


@pytest.mark.parametrize(
    "value, held",
    [
        (f"https://h.example/?token={_S}", f"the key is {_S}."),
        ("https://h.example/?token=test", "test"),
        (_URL, f"u:{_S}"),
    ],
    ids=["random-value-in-prose", "whole-string", "userinfo-alone"],
)
def test_a_credential_standing_alone_is_said_to_stay(
    value: str, held: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = json.dumps({"schema": _SCHEMA, "metadata": {"d": held}})
    said = _run([_conflict(value, "x"), _statement(text)], caplog)
    assert [_STILL in line for line in said if "conflict" in line] == [True]


@pytest.mark.parametrize(
    "value, held",
    [
        ("https://h.example/?token=test", "the latest test run"),
        ("https://u:pass@a.example/", "https://u:password1@b.example/"),
        (_URL, "nothing of it"),
    ],
    ids=["ordinary-word", "prefix-of-another", "unrelated"],
)
def test_a_record_the_old_statement_does_not_hold_is_said_to_be_masked(
    value: str, held: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = json.dumps({"schema": _SCHEMA, "metadata": {"d": held}})
    said = _run([_conflict(value, "x"), _statement(text)], caplog)
    assert [_GONE in line for line in said if "conflict" in line] == [True]


def test_finding_what_stays_takes_linear_time() -> None:
    records = Records()
    values = [f"https://u:Zq7s{i}x@h.example/{i}" for i in range(6000)]
    for value in values:
        records.pieces.learn(value)
        records.add(value, f"https://***:***@h.example/{value.rsplit('/', 1)[1]}")
    started = time.monotonic()
    records.note([f"see {value}" for value in values])
    records.note(["word " * 200_000])
    assert len(records.staying()) == len(values)
    assert time.monotonic() - started < 20


@pytest.mark.parametrize("refuse", [False, True])
def test_a_statement_only_the_reader_fails_on_is_an_unreadable_one(
    refuse: bool,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The reader's parse needs more stack than a plain one: at one depth of
    nesting only it fails."""

    def loads(text: str, **kwargs: Any) -> Any:
        if "object_pairs_hook" in kwargs:
            raise RecursionError
        return json.loads(text, **kwargs)

    monkeypatch.setattr(_statements, "json", SimpleNamespace(loads=loads))
    text = json.dumps({"schema": _SCHEMA, "u": _URL})
    graph = [_conflict(_URL, "x"), _statement(text)]
    if refuse:
        with pytest.raises(ValueError):
            _run(graph, caplog, refuse=True)
    else:
        assert not any(_GONE in line for line in _run(graph, caplog))
    assert graph[1]["statement"] == text


@pytest.mark.parametrize(
    "value",
    [f"foo @ {_URL}.whl", f"{_URL} ", f"see {_URL} and {_URL}"],
    ids=["requirement", "trailing-space", "twice-in-prose"],
)
def test_one_url_of_an_unreadable_statement_is_one_finding(
    value: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = json.dumps({"schema": _SCHEMA, "u": value})[:-1]
    assert len(_run([_statement(text)], caplog)) == 1


def test_a_weak_url_hides_no_password_beside_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    value = f"https://h.example/?session=1 then {_URL}"
    text = json.dumps({"schema": _SCHEMA, "u": value})[:-1]
    with pytest.raises(ValueError):
        _run([_statement(text)], caplog, refuse=True)


#: A URL with a password only its escapes hide, as JSON text in a string.
_ESCAPED = f"https\\u003a\\/\\/u\\u003a{_S}@h.example\\/?code=X"


@pytest.mark.parametrize(
    "text",
    [
        f'{{{_HEAD}, "d": {json.dumps(_ESCAPED)}, "d": 1}}',
        f'{{{_HEAD}, "d": {json.dumps(json.dumps(_ESCAPED))}, "d": 1}}',
        json.dumps({"schema": _SCHEMA, "url": _ESCAPED}),
        json.dumps({"schema": _SCHEMA, "url": json.dumps({"a": _ESCAPED})}),
        json.dumps({"schema": _SCHEMA, _ESCAPED: _URL}),
    ],
    ids=["hidden", "hidden-json", "value", "value-json", "pointer"],
)
def test_no_line_shows_a_password_that_escapes_hide(
    text: str, caplog: pytest.LogCaptureFixture
) -> None:
    assert _run([_statement(text)], caplog)  # asserts the secret is in none


#: Text that is no JSON around a credential; each must be told of.
_BROKEN = {
    "after-a-quote": '{{{head}, "d": "say "{value}" here"}}',
    "after-the-end": "{{{head}}} {value}",
    "unquoted": '{{{head}, "u": {value}}}',
    "single-quoted": "{{{head}, 'u': '{value}'}}",
    "bad-escape": '{{{head}, "d": "C:\\dir {escaped}"}}',
    "cut-escape": '{{{head}, "d": "caf\\u00 {escaped}"}}',
    "lines-as-escapes": '{{{head}, "d": "see\\n{escaped}\\nend"',
}
_STRONG = [_URL, f"https://h.example/?token={_S}", f"u:{_S}@h.example:o/r"]


def _broken(form: str, value: str) -> str:
    escaped = value.replace("/", "\\u002f")
    return _BROKEN[form].format(head=_HEAD, value=value, escaped=escaped)


@pytest.mark.parametrize("every_string", [False, True])
@pytest.mark.parametrize("value", _STRONG, ids=["url", "parameter", "scp"])
@pytest.mark.parametrize("form", sorted(_BROKEN))
def test_broken_text_hides_no_credential(
    form: str, value: str, every_string: bool, caplog: pytest.LogCaptureFixture
) -> None:
    graph = [_statement(_broken(form, value))]
    _WARNED_ONCE.clear()
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        with pytest.raises(ValueError):
            check_graph_credentials(
                graph, CredentialPolicy(refuse=True), every_string=every_string
            )
    assert _S not in caplog.text


@pytest.mark.parametrize("value", [f"https://h.example/?code={_S}", _CODE])
@pytest.mark.parametrize("form", sorted(_BROKEN))
def test_broken_text_hides_no_code_value(
    form: str, value: str, caplog: pytest.LogCaptureFixture
) -> None:
    said = _run([_statement(_broken(form, value))], caplog)
    assert any("?code=***" in line and "as written" in line for line in said)


def test_a_password_with_a_space_in_broken_text_is_no_worse_than_whole(
    caplog: pytest.LogCaptureFixture,
) -> None:
    text = f'{{"schema":"{_SCHEMA}","u":"https://u:{_S}\'x@h.example/"'
    assert _run([_statement(text)], caplog)


@pytest.mark.parametrize(
    "unreadable",
    [
        f'{{{_HEAD}, "u": "{_URL}", "v": "' + "word " * 400_000,
        f"{{{_HEAD}, " + '"a",' * 667_000,
        f"{{{_HEAD}, " + " ".join(f"https://h{i}.example/" for i in range(20_000)),
        f"{{{_HEAD}," + '"a":1,' * 350_000,
    ],
    ids=["2-megabytes", "tiny-strings", "distinct-urls", "one-word"],
)
def test_a_large_unreadable_statement_takes_bounded_time(
    unreadable: str, caplog: pytest.LogCaptureFixture
) -> None:
    started = time.monotonic()
    _run([_conflict(_URL, "x"), _statement(unreadable)], caplog)
    assert time.monotonic() - started < 30


def test_a_given_sbom_reads_a_readable_old_statement_as_one_value_too(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A ``code`` value that no string of it shows alone."""
    text = f'{{"schema":"{_SCHEMA}", "u":"{_CODE}"}}'
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        check_graph_credentials(
            [_statement(text)], CredentialPolicy(), every_string=True
        )
    assert "?code=***" in caplog.text and _S not in caplog.text


@pytest.mark.parametrize("value", [f"https://h.example/?code={_S}", _URL, _TOKEN])
def test_a_very_deep_statement_holds_whether_or_not_it_can_be_read(
    value: str, caplog: pytest.LogCaptureFixture
) -> None:
    """The depth a JSON reader takes differs between versions."""
    text = _nested(value, 100_000)
    graph = [_conflict(value, "x"), _statement(text)]
    said = _run(graph, caplog)
    assert graph[1]["statement"] == text
    assert said
    assert not any(_GONE in line for line in said)


@pytest.mark.parametrize("refuse", [False, True])
def test_a_long_pointer_is_cut_in_its_line(
    refuse: bool, caplog: pytest.LogCaptureFixture
) -> None:
    text = json.dumps({"schema": _SCHEMA, "k" * 600: {"deeper": _URL}})
    if refuse:
        with pytest.raises(ValueError):
            _run([_statement(text)], caplog, refuse=True)
        line = caplog.records[0].getMessage()
    else:
        (line,) = _run([_statement(text)], caplog)
    assert "/statement/kkk" in line and "..., sha256:" in line
    assert "deeper" not in line
