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
from typing import Any

import pytest

from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import (
    check_graph_credentials,
    mask_graph_values,
)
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


#: Each statement that cannot be read, told as an earlier one by its text.
_UNREADABLE = {
    "too-deep": _nested(_URL, 100_000),
    "huge-number": f'{{{_HEAD}, "n": {"9" * 5000}, "u": "{_URL}"}}',
    "cut-short": f'{{{_HEAD}, "u": "{_URL}"',
}


@pytest.mark.parametrize("form", sorted(_UNREADABLE))
def test_a_statement_that_cannot_be_read_is_left(
    form: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = _UNREADABLE[form]
    graph = [_conflict(_URL, "x"), _statement(text)]
    said = _run(graph, caplog)
    assert graph[1]["statement"] == text
    assert any(_STILL in line for line in said)


#: A conflict value, and the string of an earlier statement that holds its
#: credential.
_KEPT = {
    "url-in-prose": (_URL, f"see {_URL} here"),
    "bare-header-token": (f"Authorization: Bearer {_S}", _S),
    "header": (f"Authorization: Bearer {_S}", f"Authorization: Bearer {_S}"),
    "token": (_TOKEN, f"key {_TOKEN}"),
    "encoded": (_URL, f"see u%3A{_S}%40h.example"),
    "escape-as-text": (_URL, f"u:{_S[:-1]}\\u0032@h.example/x"),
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
