# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The notes of an entry of the older form in a ``fields`` statement: a JSON
list of exact strings, checked note by note with the fingerprint the comment
line gives.

See also: tests/export/test_spdx3_credentials_comment_notes.py (the comment
line) and tests/export/test_spdx3_credentials_claims.py (an old record
holding its notes joined).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import Any

import pytest

from pitloom.core.credential_policy import fingerprint
from pitloom.export._spdx3_credentials import find_graph_credentials
from tests.provenance_helpers import old_comment, old_note, old_statement

_FIELD = "declared_constraint"
_CRED = "foo @ https://u:PW@h.example/x"


def _value(notes: list[str]) -> str:
    return " | ".join(old_note(note) for note in notes)


def _graph(notes: list[str], fmt: str) -> list[dict[str, Any]]:
    provenance = {_FIELD: _value(notes)}
    graph: list[dict[str, Any]] = []
    if fmt in ("annotation", "both"):
        graph.append(
            {
                "spdxId": "urn:a",
                "contentType": "application/json",
                "statement": old_statement(provenance),
            }
        )
    if fmt in ("comment", "both"):
        graph.append({"spdxId": "urn:b", "comment": old_comment(provenance)})
    return graph


@pytest.mark.parametrize("fmt", ["annotation", "comment", "both"])
@pytest.mark.parametrize(
    "notes",
    [["x |", _CRED], ["| x", _CRED], [_CRED + " | z"]],
    ids=["pipe-end", "pipe-start", "pipe-inside"],
)
def test_one_finding_with_one_fingerprint_in_either_layer(
    notes: list[str], fmt: str
) -> None:
    """The witness (a note ending in a pipe before the credential) and its
    kin: one finding in each format, the same fingerprint in the
    statement and on the comment line."""
    found = find_graph_credentials(_graph(notes, fmt))
    text = next(note for note in notes if _CRED in note)
    assert [(f.value, f.fingerprint) for f in found] == [(text, fingerprint(text))]
