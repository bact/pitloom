# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The room for the values passed over that conflict records list."""

from __future__ import annotations

from dataclasses import replace

import pytest

from pitloom.core import claim as cm
from pitloom.core import passed_over_room as rooms


@pytest.mark.parametrize(
    ("lengths", "taken", "reached"),
    [
        ([1, 1, 1], [1, 1, 1], None),
        ([1, 1, 1, 0], [1, 1, 1], "entry"),
        ([4, 6], [4, 6], None),
        ([4, 7, 1], [4, 1], "character"),  # one refused takes no room
        ([11, 1, 1, 1, 1], [1, 1, 1], "character"),  # the first cap met
        ([], [], None),
    ],
    ids=["entries", "over-entries", "chars", "over-chars", "both", "none"],
)
def test_the_values_that_have_room(
    monkeypatch: pytest.MonkeyPatch,
    lengths: list[int],
    taken: list[int],
    reached: str | None,
) -> None:
    entries, chars = rooms.PASSED_OVER_CAP, rooms.PASSED_OVER_CHARS_CAP
    monkeypatch.setattr(rooms, "PASSED_OVER_CAP", replace(entries, limit=3))
    monkeypatch.setattr(rooms, "PASSED_OVER_CHARS_CAP", replace(chars, limit=10))
    room = rooms.PassedOverRoom()
    assert [length for length in lengths if room.take(length)] == taken
    assert (room.reached.unit if room.reached else None) == reached
    assert room.outcome == f"{len(taken)} other values kept in conflict records"


@pytest.mark.parametrize(
    ("note", "over", "found"),
    [
        (None, 0, None),
        ("own", 0, "own"),
        (None, 2, "2 more value(s) of it not listed"),
        ("own", 2, "own; 2 more value(s) of it not listed"),
    ],
    ids=["none", "own", "count", "both"],
)
def test_the_count_is_after_the_note(
    note: str | None, over: int, found: str | None
) -> None:
    source = cm.SourceRef(label="a")
    claim = cm.Claim(field="f", source=source, basis=cm.DECLARED, note=note)
    assert rooms.with_count(claim, over, "it").note == found


@pytest.mark.parametrize(
    ("text", "chars"),
    [
        ("", 0),
        ("word", 4),
        ("\u00e9", 1),
        ('"', 4),
        ("\\", 4),
        ("\n", 3),
        ("\x01", 9),
        ("\udcff", 9),
    ],
    ids=[
        "empty",
        "word",
        "accent",
        "quote",
        "backslash",
        "line-break",
        "control",
        "surrogate",
    ],
)
def test_the_length_of_a_value_is_that_written(text: str, chars: int) -> None:
    assert rooms.written_chars(text) == chars
