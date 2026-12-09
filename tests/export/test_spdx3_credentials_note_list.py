# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The notes of an entry of today's form in a ``fields`` statement: a JSON
list of exact strings (owner's ruling 1A), written and read back equal,
and checked note by note with the fingerprint the comment line gives.

See also: tests/export/test_spdx3_credentials_comment_notes.py (the comment
line) and tests/export/test_spdx3_credentials_claims.py (an old record
holding its notes joined).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import random
from typing import Any

import pytest

from pitloom.assemble.spdx3._provenance_comment import build_provenance_comment
from pitloom.assemble.spdx3._provenance_encoders import PitloomV2Encoder
from pitloom.core.credential_policy import fingerprint
from pitloom.core.provenance import provenance_note
from pitloom.export._spdx3_credentials import find_graph_credentials

_FIELD = "declared_constraint"
_CRED = "foo @ https://u:PW@h.example/x"


def _value(notes: list[str]) -> str:
    return " | ".join(provenance_note(note) for note in notes)


def _record(notes: list[str]) -> dict[str, Any]:
    statement = json.loads(PitloomV2Encoder().encode({_FIELD: _value(notes)}))
    entry: dict[str, Any] = statement["legacy"][_FIELD]
    return entry


@pytest.mark.parametrize(
    "notes",
    [["a |", "b"], ["a", "| b"], ["|"], ["a | b"], ["a"]],
    ids=["pipe-end", "pipe-start", "pipe-alone", "pipe-inside", "one"],
)
def test_notes_are_a_list_written_and_read_back_equal(notes: list[str]) -> None:
    assert _record(notes)["note"] == notes


def test_no_note_writes_no_key() -> None:
    statement = json.loads(PitloomV2Encoder().encode({_FIELD: "Source: s"}))
    assert "note" not in statement["legacy"][_FIELD]


_PIECES = ["a", " ", "|", "\\", "foo @ ", "x:y", "\\u0020", "u007c"]


@pytest.mark.parametrize("seed", range(4))
def test_seeded_notes_are_read_back_equal(seed: int) -> None:
    """500 seeded lists a seed (2,000 in all) of notes holding ``|``, a
    backslash and spaces, at their edges too."""
    rng = random.Random(seed)
    for _ in range(500):
        notes = [
            "".join(rng.choice(_PIECES) for _ in range(rng.randint(1, 6))).strip()
            or "z"
            for _ in range(rng.randint(1, 5))
        ]
        notes = [note for note in notes if ":" not in note.split(" ", 1)[0]]
        if notes:
            assert _record(notes)["note"] == notes, notes


def _graph(notes: list[str], fmt: str) -> list[dict[str, Any]]:
    provenance = {_FIELD: _value(notes)}
    graph: list[dict[str, Any]] = []
    if fmt in ("annotation", "both"):
        graph.append(
            {
                "spdxId": "urn:a",
                "contentType": "application/json",
                "statement": PitloomV2Encoder().encode(provenance),
            }
        )
    if fmt in ("comment", "both"):
        graph.append(
            {"spdxId": "urn:b", "comment": build_provenance_comment(provenance)}
        )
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
