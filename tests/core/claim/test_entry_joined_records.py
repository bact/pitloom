# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Records held under one key are a list in the order of their locations.

See also: tests/export/test_spdx3_credentials_mask_metadata.py (names that
differ in a masked value) and tests/assemble/test_annotation_statement_display.py
(names shown alike).
"""

from __future__ import annotations

import itertools
import json
from typing import Any
from unittest import mock

from pitloom.core.claim import entry
from pitloom.core.claim.entry import joined_records

_LONG = "9" * 5_000  # more digits than ``int`` reads
_SORTED: list[Any] = [
    {"location": "#/datasets/2", "value": "a"},
    {"location": "#/datasets/2", "value": "b"},
    {"location": "#/datasets/10", "value": "a"},
    {"location": f"#/datasets/{_LONG}", "value": "a"},
    {"location": ["#/x/1", "#/x/2"], "value": "a"},
    {"value": "a"},
]


def test_records_of_one_key_are_in_the_order_of_their_locations() -> None:
    """Whatever the order they come in, one with no location last."""
    for given in itertools.permutations(_SORTED):
        assert joined_records(("k", one) for one in given) == {"k": _SORTED}


def test_a_key_held_once_holds_its_record() -> None:
    items: list[tuple[str, Any]] = [("b", _SORTED[0]), ("a", [_SORTED[2], "text"])]
    records = joined_records(items)
    assert records == dict(items) and list(records) == ["b", "a"]


def test_a_list_is_joined_and_no_record_is_dropped() -> None:
    items = [("k", [_SORTED[2], "text"]), ("k", [_SORTED[0], _SORTED[0]])]
    held = joined_records(items)["k"]
    assert len(held) == 4 and held[:3] == [_SORTED[0], _SORTED[0], _SORTED[2]]


def test_the_records_of_one_key_are_sorted_once() -> None:
    """A model card can list any number of names written alike: each record is
    serialised a fixed number of times, whatever their number."""
    items = [("k", {"value": str(at)}) for at in range(40)]
    with mock.patch.object(
        entry, "json", mock.Mock(spec=json, dumps=mock.Mock(side_effect=json.dumps))
    ) as spy:
        assert len(joined_records(items)["k"]) == 40
    assert 40 <= spy.dumps.call_count <= 2 * 40
