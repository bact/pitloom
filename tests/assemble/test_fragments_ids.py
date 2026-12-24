# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fresh ids a fragment merge mints
(:mod:`pitloom.assemble.spdx3._fragments_ids`)."""

from __future__ import annotations

from itertools import islice

from pitloom.assemble.spdx3._fragments_ids import extra_ids, mint_extra_id


# pylint: disable-next=too-few-public-methods
class _Asked:
    """A container that counts what it is asked."""

    def __init__(self, *held: str) -> None:
        self.held = held
        self.count = 0

    def __contains__(self, key: object) -> bool:
        self.count += 1
        return key in self.held


def test_extra_ids_skip_every_taken_id_and_count_once() -> None:
    """Many ids ask about each number once: a merge of two fragments that
    share thousands of files mints one id for each."""
    taken = _Asked("d#A-1", "d#A-3")
    assert list(islice(extra_ids("d", "A", taken, {"d#A-4"}), 3)) == [
        "d#A-2",
        "d#A-5",
        "d#A-6",
    ]
    assert taken.count == 6


def test_an_id_taken_after_an_earlier_one_was_given_is_skipped() -> None:
    taken: set[str] = set()
    ids = extra_ids("d", "A", taken)
    assert next(ids) == "d#A-1"
    taken.add("d#A-2")
    assert next(ids) == "d#A-3"


def test_mint_extra_id_gives_the_first_free_one() -> None:
    assert mint_extra_id("d", "A", {"d#A-1"}, {"d#A-2"}) == "d#A-3"
