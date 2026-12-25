# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where only one way of looking finds a conflict credential still in an old
statement, and where a line must not be said twice or gain a character.

See also: tests/export/test_spdx3_credentials_earlier.py (the statement is
left as written and what it holds is told of).
"""

from __future__ import annotations

import json
import logging

import pytest

from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.unkept_params import shown_masked
from pitloom.export._spdx3_credentials import check_graph_credentials
from tests.export.test_spdx3_credentials_conflicts import _conflict
from tests.export.test_spdx3_credentials_earlier import (
    _HEAD,
    _S,
    _SCHEMA,
    _STILL,
    _URL,
    _run,
    _statement,
)

_BEARER = f"Authorization: Bearer {_S}"
#: The URL with a character escaped, and the escape's backslash escaped too.
_TWICE = _URL.replace("7", "\\u005cu0037")


def _old(value: object) -> str:
    return json.dumps({"schema": _SCHEMA, "metadata": {"d": value}})


@pytest.mark.parametrize(
    "value, text",
    [
        (_BEARER, f'{{{_HEAD}, "d": "{_S}"'),
        (_URL, f'{{{_HEAD}, "d": "see {_URL}", "d": 1}}'),
        (_URL, _old(_TWICE)),
        (_BEARER, _old(f"use {_S} today")),
    ],
    ids=["cannot-be-read", "repeated-key", "escaped-twice", "token-in-a-sentence"],
)
def test_the_record_is_said_to_stay(
    value: str, text: str, caplog: pytest.LogCaptureFixture
) -> None:
    said = _run([_conflict(value, "x"), _statement(text)], caplog)
    assert [_STILL in line for line in said if "conflict" in line] == [True]


@pytest.mark.parametrize(
    "text",
    [
        _old(_URL),
        f'{{{_HEAD}, "d": "Source: x | Note: {_URL}", "d": 1}}',
        _old(_URL)[:-1],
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


@pytest.mark.parametrize("of", ["home_page_url", "description"])
def test_the_words_beside_a_secret_are_looked_for_as_the_field_reads_them(
    of: str, caplog: pytest.LogCaptureFixture
) -> None:
    value = f"https://h.example/?token={_S}9 more"
    old = _old(value.removeprefix("https://"))  # no URL a line of its own names
    said = _run([_conflict(value, "x", of=of), _statement(old)], caplog)
    assert [_STILL in line for line in said if "conflict" in line] == [True]
