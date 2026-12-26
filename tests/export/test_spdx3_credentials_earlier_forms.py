# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a URL stands in an earlier release's statement, and which text that
cannot be read counts as one.

See also: tests/export/test_spdx3_credentials_earlier.py (the statement is
left as written and what it holds is told of).
"""

from __future__ import annotations

import json
import logging

import pytest

from pitloom.export._spdx3_credentials import _statements
from pitloom.export._spdx3_credentials._fields import Reading
from tests.export.test_spdx3_credentials_conflicts import _conflict
from tests.export.test_spdx3_credentials_earlier import (
    _GONE,
    _HEAD,
    _S,
    _SCHEMA,
    _STILL,
    _URL,
    _run,
    _statement,
)

_LINK = f"https://h.example/?code={_S}"


@pytest.mark.parametrize(
    "metadata",
    [{_URL: 1}, {"d": f"see {_URL} here"}, {"d": [f'{{"pin":"Kw9","u":"{_URL}"}}']}],
    ids=["key", "prose", "json-in-a-string"],
)
def test_a_readable_old_statement_is_read_as_text(
    metadata: dict[str, object], caplog: pytest.LogCaptureFixture
) -> None:
    text = json.dumps({"schema": _SCHEMA, "metadata": metadata})
    (line,) = _run([_statement(text)], caplog)
    assert line.startswith("URL=https://***:***@h.example/x: ")
    assert "Kw9" not in line
    with pytest.raises(ValueError):
        _run([_statement(text)], caplog, refuse=True)


@pytest.mark.parametrize(
    "prose",
    [
        "write to me@h.example, or clone git@h.example:o/r",
        "see https://h.example/x?q=1 (token: none) at 10:30@lab",
        "pkg:pypi/x@1.0 ssh://h.example/o/r user@h.example:8080",
    ],
    ids=["addresses", "query", "purl"],
)
def test_ordinary_text_of_an_old_statement_is_no_credential(
    prose: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = json.dumps({"schema": _SCHEMA, "metadata": {"d": prose, prose: [prose]}})
    assert not _run([_statement(text)], caplog, refuse=True)


@pytest.mark.parametrize(
    "metadata",
    [
        {"metadata": {_LINK: 1}},
        {"field": f"see {_LINK}", "value": "x"},
        {"metadata": {"model_key": {f"a {_LINK}": 1}}},
    ],
    ids=["key", "before-the-colon-of-field", "nested-key"],
)
@pytest.mark.parametrize("escaped", [False, True])
def test_a_code_url_anywhere_in_an_old_statement_is_said_once(
    metadata: dict[str, object], escaped: bool, caplog: pytest.LogCaptureFixture
) -> None:
    text = json.dumps({"schema": _SCHEMA, **metadata})
    if escaped:
        text = text.replace("=", "\\u003d").replace("/", "\\/")
    graph = [_statement(text)]
    said = _run(graph, caplog)
    assert graph[0]["statement"] == text
    assert ["?code=***" in line and "as written" in line for line in said] == [True]


@pytest.mark.parametrize(
    "text",
    [
        f'{{"home": "https://pitloom.dev/", "u": "{_URL}"',
        f'{{"schema": "https://example.org/x", "d": "https://pitloom.dev/ {_URL}"',
    ],
    ids=["a-home-value", "another-schema"],
)
def test_text_that_only_mentions_the_old_address_is_masked(
    text: str, caplog: pytest.LogCaptureFixture
) -> None:
    graph = [_conflict(_URL, "x"), _statement(text)]
    said = _run(graph, caplog)
    assert _S not in graph[1]["statement"]
    assert not any(_STILL in line for line in said)
    assert any(_GONE in line for line in said)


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
def test_any_spelling_of_the_schema_of_broken_text_is_recognised(
    head: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = f'{{{head}, "u": "{_URL}"'
    graph = [_conflict(_URL, "x"), _statement(text)]
    said = _run(graph, caplog)
    assert graph[1]["statement"] == text
    assert not any(_GONE in line for line in said)


@pytest.mark.parametrize("tail", ["\\", " ", '"', "schema "])
def test_recognising_the_schema_takes_linear_time(
    tail: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = "schema" + tail * 1_000_000
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        _run([_statement(text)], caplog)


def test_each_text_of_a_statement_that_cannot_be_read_is_read_once(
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
    said = _run([_statement(broken)], caplog)
    assert len(said) == 1
    assert broken in read and len(read) == len(set(read))
