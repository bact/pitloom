# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A JSON statement Pitloom writes that cannot be read (cut short, a BOM, too
long a number) is read as text: each credential in it is told of, and one a
conflict record holds is masked
(:mod:`pitloom.export._spdx3_credentials._statements`).

See also: tests/export/test_spdx3_credentials_statements.py (a statement that
can be read) and tests/export/test_spdx3_credentials_old_form.py (one of
0.25.2 or earlier, any other text).
"""

from __future__ import annotations

import json
import logging
import time
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.unkept_params import shown_masked
from pitloom.export._spdx3_credentials import (
    _statements,
    check_graph_credentials,
    mask_graph_values,
)
from pitloom.export._spdx3_credentials._fields import Reading
from pitloom.logging_config import _WARNED_ONCE
from tests.export.test_spdx3_credentials_conflicts import _conflict

_S = "Zq7SECRETab12"
_TOKEN = "ghp_" + "a1B2" * 9
_SCP = f"alice:{_S}@h.example:o/r"
_URL = f"https://u:{_S}@h.example/x"
_SCHEMA = f"{SCHEMA_BASE}artifact-metadata/1"
_CODE = f"org/m?code={_S}"
_HEAD = f'"schema": "{_SCHEMA}"'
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


def _unreadable(value: str) -> dict[str, str]:
    """Each form of a statement holding *value* that cannot be read."""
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


@pytest.mark.parametrize("value", [f"https://h.example/?code={_S}", _URL, _TOKEN])
@pytest.mark.parametrize("form", _UNREADABLE)
def test_a_credential_is_said_once_and_the_statement_left(
    form: str, value: str, caplog: pytest.LogCaptureFixture
) -> None:
    """With no conflict record beside it."""
    text = _unreadable(value)[form]
    graph = [_statement(text)]
    said = _run(graph, caplog)
    assert graph[0]["statement"] == text
    assert ["as written" in line for line in said] == [True]


@pytest.mark.parametrize("form", _UNREADABLE)
def test_a_password_refuses(form: str, caplog: pytest.LogCaptureFixture) -> None:
    with pytest.raises(ValueError):
        _run([_statement(_unreadable(_URL)[form])], caplog, refuse=True)


@pytest.mark.parametrize("value", [_URL, _TOKEN], ids=["url", "token"])
@pytest.mark.parametrize("form", ["cut-short", "huge-number", "after-prose"])
def test_a_credential_of_a_conflict_record_is_masked(
    form: str, value: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = _unreadable(value)[form]
    graph = [_conflict(value, "x"), _statement(text)]
    said = _run(graph, caplog)
    assert graph[1]["statement"] != text
    assert _S not in str(graph) and _TOKEN not in str(graph)
    assert [_GONE in line for line in said] == [True]


@pytest.mark.parametrize(
    "head",
    [
        _HEAD,
        f"'schema':'{_SCHEMA}'",
        f"schema = {_SCHEMA}",
        f'"schema" "{_SCHEMA}"',
        _HEAD.replace("/", "\\/").replace("schema", "\\u0073chema", 1),
        f'\\"schema\\": \\"{_SCHEMA}\\"',
    ],
    ids=["plain", "single-quoted", "unquoted", "no-colon", "escaped", "nested"],
)
def test_any_spelling_of_the_schema_is_recognised(
    head: str, caplog: pytest.LogCaptureFixture
) -> None:
    """An scp-style address is told of in a statement of Pitloom only."""
    assert _run([_statement(f'{{{head}, "u": "{_SCP}"')], caplog)


@pytest.mark.parametrize(
    "text",
    [
        f'{{"home": "{SCHEMA_BASE}", "u": "{_SCP}"',
        f'{{"schema": "https://example.org/x", "d": "{SCHEMA_BASE} {_SCP}"',
    ],
    ids=["a-home-value", "another-schema"],
)
def test_text_that_only_mentions_the_address_is_another_tools(
    text: str, caplog: pytest.LogCaptureFixture
) -> None:
    assert not _run([_statement(text)], caplog)


@pytest.mark.parametrize("tail", ["\\", " ", '"', "schema "])
def test_recognising_the_schema_takes_linear_time(
    tail: str, caplog: pytest.LogCaptureFixture
) -> None:
    started = time.monotonic()
    assert not _run([_statement("schema" + tail * 1_000_000)], caplog)
    assert time.monotonic() - started < 60


@pytest.mark.parametrize(
    "prose",
    [
        "write to me@h.example, or clone git@h.example:o/r",
        "see https://h.example/x?q=1 (token: none) at 10:30@lab",
        "pkg:pypi/x@1.0 ssh://h.example/o/r user@h.example:8080",
    ],
    ids=["addresses", "query", "purl"],
)
def test_ordinary_text_is_no_credential(
    prose: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = json.dumps({"schema": _SCHEMA, "metadata": {"d": prose, prose: [prose]}})
    assert not _run([_statement(text[:-1])], caplog, refuse=True)


def test_each_text_is_read_once(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The statement is one word, and the word a URL: one text, one finding."""
    read: list[str] = []
    real = _statements._strength  # pylint: disable=protected-access

    def spy(text: str, reading: Reading) -> int:
        read.append(text)
        return real(text, reading)

    monkeypatch.setattr(_statements, "_strength", spy)
    broken = f'{{"schema":"{_SCHEMA}","u":"https://h.example/?code={_S}"'
    assert len(_run([_statement(broken)], caplog)) == 1
    assert broken in read and len(read) == len(set(read))


@pytest.mark.parametrize("refuse", [False, True])
def test_a_statement_only_the_reader_fails_on_is_an_unreadable_one(
    refuse: bool, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The reader's parse needs more stack than a plain one: at one depth of
    nesting only it fails."""

    def loads(text: str, **kwargs: Any) -> Any:
        if "object_pairs_hook" in kwargs:
            raise RecursionError
        return json.loads(text, **kwargs)

    monkeypatch.setattr(_statements, "json", SimpleNamespace(loads=loads))
    graph = [_statement(json.dumps({"schema": _SCHEMA, "u": f"see {_TOKEN}"}))]
    if refuse:
        with pytest.raises(ValueError):
            _run(graph, caplog, refuse=True)
    else:
        assert len(_run(graph, caplog)) == 1


@pytest.mark.parametrize(
    "value",
    [f"foo @ {_URL}.whl", f"{_URL} ", f"see {_URL} and {_URL}"],
    ids=["requirement", "trailing-space", "twice-in-prose"],
)
def test_one_url_is_one_finding(value: str, caplog: pytest.LogCaptureFixture) -> None:
    text = json.dumps({"schema": _SCHEMA, "u": value})[:-1]
    assert len(_run([_statement(text)], caplog)) == 1


@pytest.mark.parametrize(
    "text",
    [
        json.dumps({"schema": _SCHEMA, "metadata": {"d": _URL}}),
        f'{{{_HEAD}, "d": "Source: x | Note: {_URL}", "d": 1}}',
        json.dumps({"schema": _SCHEMA, "metadata": {"d": _URL}})[:-1],
    ],
    ids=["readable", "hidden-note", "cannot-be-read"],
)
def test_one_url_of_a_given_sbom_is_one_line(
    text: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        check_graph_credentials(
            [_statement(text)], CredentialPolicy(), every_string=True
        )
    assert len(caplog.records) == 1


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
    assert _run([_statement(text[:-1])], caplog)  # asserts the secret is in none


@pytest.mark.parametrize(
    "text, shown",
    [
        ("C:\\u0041 https://h.example/", "C:\\u0041 https://h.example/"),
        (
            "https\\u003a//u\\u003apw@h.example/\\u000a",
            "https://***:***@h.example/\\u000a",
        ),
    ],
    ids=["nothing-to-mask", "no-control-character"],
)
def test_escapes_are_undone_only_to_mask(text: str, shown: str) -> None:
    assert shown_masked(text) == shown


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
    assert any(": holds a code" in line and "as written" in line for line in said)
    assert not any(_S in line for line in said)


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
def test_a_large_statement_takes_bounded_time(
    unreadable: str, caplog: pytest.LogCaptureFixture
) -> None:
    # Processor time: a busy machine makes it no longer.
    started = time.process_time()
    _run([_conflict(_URL, "x"), _statement(unreadable)], caplog)
    assert time.process_time() - started < 30


@pytest.mark.parametrize("value", [f"https://h.example/?code={_S}", _URL])
def test_a_very_deep_statement_is_read_whether_or_not_it_can_be_parsed(
    value: str, caplog: pytest.LogCaptureFixture
) -> None:
    """The depth a JSON reader takes differs between versions and stack sizes.
    A token is left out: it is told of only where the statement is not parsed."""
    opened, closed = '{"url": ' * 100_000, "}" * 100_000
    text = f'{{{_HEAD}, "url": {opened}"{value}"{closed}}}'
    assert _run([_statement(text)], caplog)


@pytest.mark.parametrize("refuse", [False, True])
def test_a_long_pointer_is_cut_in_its_line(
    refuse: bool, caplog: pytest.LogCaptureFixture
) -> None:
    text = json.dumps({"schema": _SCHEMA, "k" * 600: {"url": _URL}})
    if refuse:
        with pytest.raises(ValueError):
            _run([_statement(text)], caplog, refuse=True)
        line = caplog.records[0].getMessage()
    else:
        (line,) = _run([_statement(text)], caplog)
    assert "/statement/kkk" in line and "..., sha256:" in line
    assert "/url" not in line


def test_an_escaped_slash_in_a_record_hides_no_part_of_a_credential(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = [_conflict(f"Authorization: Bearer Zq7\\/{_S}", "x")]
    _run(graph, caplog)
    assert _S not in graph[0]["statement"]
