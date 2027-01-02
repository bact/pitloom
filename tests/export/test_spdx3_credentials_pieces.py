# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a text states a credential of a conflict record
(:meth:`pitloom.export._spdx3_credentials._pieces.Pieces.found`), which says
if the record's own line is of a value the SBOM states as written; and an access
token of a record, masked as one piece.

See also: tests/export/test_spdx3_credentials_conflicts_pieces.py (a copy
masked).
"""

from __future__ import annotations

from typing import Any

import pytest

from pitloom.export._spdx3_credentials import mask_graph_values
from pitloom.export._spdx3_credentials._conflicts import (
    mask_conflict_records,
    masked_record_value,
)
from pitloom.export._spdx3_credentials._pieces import Pieces
from tests.export.test_spdx3_credentials_conflicts import _annotation, _conflict

_S = "Zq7SECRETab12"
_URL = f"https://u:{_S}@h.example/x"
_BEARER = f"Authorization: Bearer {_S}"
_TOKEN = f"https://h.example/?token={_S}"
_BODY = "Ab3cDe5fGh7jKl9mNp2q"
_LINES = f"glpat-{_BODY[:8]}\n{_BODY[8:]}"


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
        (_LINES, f"see glpat-{_BODY}", True),
        (f"glpat-{_BODY}", f"see {_LINES}", True),
        (_LINES, f"see glpat-{_BODY[::-1][:8]}\n{_BODY[::-1][8:]}", False),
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


@pytest.mark.parametrize(
    ("value", "written"),
    [
        (f"a {_LINES} b", "a glpat-*** b"),
        (f"?token={_LINES}", "?token=glpat-***"),
        (f"?token={_LINES}&x=1", "?token=glpat-***&x=1"),
        (f"{_LINES}\n{_LINES}", "glpat-***\nglpat-***"),
        (f"?token={_S}\nplain words", "?token=***\nplain words"),
        ("a\tb\nc", "a\tb\nc"),
    ],
    ids=["text", "parameter", "another-after", "two", "not-a-token", "no-token"],
)
def test_a_token_of_a_record_is_masked_as_one_piece(value: str, written: str) -> None:
    assert masked_record_value(value, "version") == written
    graph = [_conflict(value, "x"), {"type": "P", "comment": f"see {value}"}]
    mask_graph_values(graph)
    assert graph[1]["comment"] == f"see {written}"
    assert _BODY[8:] not in str(graph)


@pytest.mark.parametrize(
    ("line", "written"),
    [
        ("first", "first"),
        (f"a glpat-{_BODY[:8]}", "a glpat-***"),
        (_BODY[8:], "***"),
        ("", ""),
        ("last words", "last words"),
    ],
    ids=["before", "start", "rest", "blank", "after"],
)
def test_a_copy_of_one_line_of_a_record_has_its_own_mask(
    line: str, written: str
) -> None:
    graph = [
        _conflict(f"first\na {_LINES}\nlast words", "x"),
        _conflict(f"glpat-{_BODY[:8]}\n\n{_BODY[8:]}", "x"),
        {"type": "P", "comment": f"{line}\nmore"},
    ]
    mask_graph_values(graph)
    assert graph[2]["comment"] == f"{written}\nmore"


@pytest.mark.parametrize(
    ("value", "written", "name"),
    [
        (f"glpat-{_BODY}\nMIT", "glpat-***\nMIT", "MIT"),
        (
            f"token glpat-{_BODY}\ndemo\nis used",
            "token glpat-***\ndemo\nis used",
            "demo",
        ),
        (f"glpat-{_BODY}\tMIT", "glpat-***\tMIT", "MIT"),
        (f"glpat-{_BODY}\n{_S}", "glpat-***", "other"),
        (f"glpat-{_BODY[:18]}\n{_BODY[18:]}", "glpat-***", _BODY[18:]),
        (f"glpat-{_BODY[:15]}\n{_BODY[15:]}", "glpat-***", _BODY[15:]),
        (f"gh\np_{_BODY}{_BODY[:16]}", "ghp_***", "gh"),
    ],
    ids="line word-between tab random-rest short-rest five-characters start".split(),
)
def test_a_plain_line_after_a_token_stays(value: str, written: str, name: str) -> None:
    graph = [_conflict(value, "x"), {"type": "software_Package", "name": name}]
    mask_graph_values(graph)
    assert graph[1]["name"] == name
    assert masked_record_value(value, "description") == written


def test_a_rest_of_six_characters_has_a_mask() -> None:
    graph = [
        _conflict(f"glpat-{_BODY[:14]}\n{_BODY[14:]}", "x"),
        {"type": "P", "comment": _BODY[14:]},
    ]
    mask_graph_values(graph)
    assert graph[1]["comment"] == "***"


@pytest.mark.parametrize(
    ("line", "written"),
    [
        (f"a glpat-{_BODY}", "a glpat-***"),
        (f"b npm_{_BODY}{_BODY[:16]}", "b npm_***"),
    ],
    ids=["first", "second"],
)
def test_each_of_two_masked_lines_has_its_own_mask(line: str, written: str) -> None:
    record = f"a glpat-{_BODY}\nplain\nb npm_{_BODY}{_BODY[:16]}"
    graph = [_conflict(record, "x"), {"type": "P", "comment": line}]
    mask_graph_values(graph)
    assert graph[1]["comment"] == written
