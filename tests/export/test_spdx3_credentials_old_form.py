# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Provenance of Pitloom 0.25.2 or earlier is text of another tool to the
credential check: a statement under its address, and its comment line, are
masked and told of as the same text under any other address or word.

See also: tests/export/test_spdx3_credentials_statements.py and
tests/export/test_spdx3_credentials_comment.py (today's forms), and
tests/scripts/test_old_form_corpus_merge.py (whole files merged).
"""

from __future__ import annotations

import json
import logging
import re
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
#: Each mark of the old form, and one of the same length no Pitloom wrote.
_FOREIGN = {
    "https://pitloom.dev/": "https://another.dev/",
    "Metadata provenance: ": "Metadata provenancx: ",
}
_VALUES = {
    "url": _URL,
    "in-prose": f"foo @ {_URL} | see docs",
    "code": f"https://h.example/?code={_S}",
    "name-with-code": f"org/m?code={_S}",
    "token": _TOKEN,
    "header": f"Authorization: Bearer {_S}",
    "none": "https://h.example/x",
}


def _texts(value: str) -> dict[str, dict[str, str]]:
    """Each place of the old form that held *value*, as an element."""
    schema = "https://pitloom.dev/provenance/fields/1"
    entry = {"f": {"source": value, "note": f"a | {value}"}}
    text = json.dumps({"schema": schema, "kind": "fields", "fields": entry})
    change = {"changes": [{"field": f"datasets:{value}"}]}
    added = {"schema": schema.replace("fields", "enrichment"), **change}
    conflict = {"field": "f", "candidates": [{"value": value}], "kind": "conflict"}
    conflict["schema"] = schema.replace("fields", "conflict")
    statement = {"type": "Annotation", "contentType": "application/json"}
    line = f"Metadata provenance: f: Source: {value} | Note: {value}; g: Source: b"
    return {
        "statement": {**statement, "statement": text},
        "cut-short": {**statement, "statement": text[:-1]},
        "enrichment": {**statement, "statement": json.dumps(added)},
        "conflict": {**statement, "statement": json.dumps(conflict)},
        "comment": {"type": "software_Package", "comment": f"By hand.\n{line}"},
    }


def _foreign(text: str) -> str:
    for old, new in _FOREIGN.items():
        text = text.replace(old, new)
    return text


def _outcome(
    element: dict[str, str], beside: bool, caplog: pytest.LogCaptureFixture
) -> tuple[list[str], str]:
    """The lines said of an SBOM of *element*, a conflict record of the same
    credentials *beside* it, and the SBOM written, each as of another tool."""
    records = [_conflict(_URL, _TOKEN)] if beside else []
    graph: list[dict[str, Any]] = [*records, {"spdxId": "urn:o", **element}]
    _WARNED_ONCE.clear()
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        stated = mask_graph_values(graph)
        check_graph_credentials(graph, CredentialPolicy(), stated=stated)
    lines = [record.getMessage() for record in caplog.records]
    assert not [line for line in lines if _S in line or _TOKEN in line]
    # A fingerprint is of the whole text, which holds the mark.
    digest = re.compile("sha256:[0-9a-f]+")
    return [_foreign(digest.sub("#", line)) for line in lines], _foreign(str(graph))


@pytest.mark.parametrize("beside", [False, True], ids=["alone", "beside-a-record"])
@pytest.mark.parametrize("place", sorted(_texts("")))
@pytest.mark.parametrize("value", sorted(_VALUES))
def test_the_old_form_is_text_of_another_tool(
    value: str, place: str, beside: bool, caplog: pytest.LogCaptureFixture
) -> None:
    element = _texts(_VALUES[value])[place]
    other = {key: _foreign(text) for key, text in element.items()}
    assert other != element
    assert _outcome(element, beside, caplog) == _outcome(other, beside, caplog)


@pytest.mark.parametrize("place", sorted(_texts("")))
def test_a_password_in_a_url_is_still_told_of(
    place: str, caplog: pytest.LogCaptureFixture
) -> None:
    said, _ = _outcome(_texts(_URL)[place], False, caplog)
    assert ["https://***:***@h.example/x" in line for line in said] == [True]


@pytest.mark.parametrize("place", sorted(_texts("")))
def test_a_bare_token_is_told_of(place: str, caplog: pytest.LogCaptureFixture) -> None:
    """As in any text of another tool."""
    said, written = _outcome(_texts(_TOKEN)[place], False, caplog)
    assert ["URL=ghp_***: " in line for line in said] == [True] and _TOKEN in written


@pytest.mark.parametrize("place", sorted(_texts("")))
def test_a_credential_of_a_conflict_record_is_masked(
    place: str, caplog: pytest.LogCaptureFixture
) -> None:
    said, written = _outcome(_texts(_TOKEN)[place], True, caplog)
    assert _TOKEN not in written
    assert all("states it masked" in line for line in said) and said
