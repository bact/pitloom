# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a text states a credential of a conflict record
(:meth:`pitloom.export._spdx3_credentials._pieces.Pieces.found`), which says
if the record's own line is of a value the SBOM states as written.

See also: tests/export/test_spdx3_credentials_conflicts_pieces.py (a copy
masked).
"""

from __future__ import annotations

from typing import Any

import pytest

from pitloom.export._spdx3_credentials._conflicts import mask_conflict_records
from pitloom.export._spdx3_credentials._pieces import Pieces
from tests.export.test_spdx3_credentials_conflicts import _annotation, _conflict

_S = "Zq7SECRETab12"
_URL = f"https://u:{_S}@h.example/x"
_BEARER = f"Authorization: Bearer {_S}"
_TOKEN = f"https://h.example/?token={_S}"


@pytest.mark.parametrize(
    ("value", "text", "held"),
    [
        (_URL, f"see {_URL}", True),
        (_URL, f"u:{_S}", True),
        (_URL, f"about u:{_S}2", False),
        (_BEARER, f"use {_S}. Then", True),
        (_BEARER, _S, True),
        (_BEARER, f"use {_S}x", False),
        (_TOKEN, _S, True),
        (_TOKEN, f"the {_S}. More", True),
        (_TOKEN, "the token", False),
        ("https://h.example/?token=word", "a word here", False),
        ("nothing", _URL, False),
        ("Authorization: Digest response=***", "response=***", False),
    ],
)
def test_a_text_states_a_credential_of_a_record(
    value: str, text: str, held: bool
) -> None:
    pieces = Pieces()
    pieces.learn(value)
    found = pieces.found(text)
    assert bool(found) is held and found <= pieces.keys()


@pytest.mark.parametrize("depth", [2_000, 100_000])
def test_a_record_nested_too_deeply_is_passed_on(depth: int) -> None:
    """For the reader of JSON, or for the walk of what it read."""
    record = _conflict(_URL, "x")
    deep: dict[str, Any] = {**record}
    nested = '{"a": ' * depth + "1" + "}" * depth
    deep["statement"] = record["statement"][:-1] + f', "n": {nested}}}'
    graph = [deep, _annotation({"kind": "other"})]
    records = mask_conflict_records(graph)
    assert graph[0] is deep and not records.masks
