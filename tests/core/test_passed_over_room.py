# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The room for the values passed over that conflict records list."""

from __future__ import annotations

from dataclasses import replace

import pytest

from pitloom.core import passed_over_room as rooms


@pytest.mark.parametrize(
    ("lengths", "taken", "reached"),
    [
        ([1, 1, 1], 3, None),
        ([1, 1, 1, 0], 3, "entry"),
        ([4, 6], 2, None),
        ([4, 7, 1], 1, "character"),  # none after one refused, though it fits
        ([11], 0, "character"),
        ([], 0, None),
    ],
    ids=["entries", "over-entries", "chars", "over-chars", "first", "none"],
)
def test_the_first_values_have_room(
    monkeypatch: pytest.MonkeyPatch,
    lengths: list[int],
    taken: int,
    reached: str | None,
) -> None:
    entries, chars = rooms.PASSED_OVER_CAP, rooms.PASSED_OVER_CHARS_CAP
    monkeypatch.setattr(rooms, "PASSED_OVER_CAP", replace(entries, limit=3))
    monkeypatch.setattr(rooms, "PASSED_OVER_CHARS_CAP", replace(chars, limit=10))
    room = rooms.PassedOverRoom()
    found = [room.take(length) for length in lengths]
    assert found == [True] * taken + [False] * (len(lengths) - taken)
    assert (room.reached.unit if room.reached else None) == reached
    assert room.outcome == f"the first {taken} other values kept in conflict records"
