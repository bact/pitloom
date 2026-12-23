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
from typing import Any

from pitloom.core.claim.entry import add_record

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
        records: dict[str, Any] = {}
        add_record(records, "k", given[0])
        assert records == {"k": given[0]}  # one alone is no list
        for record in given[1:]:
            add_record(records, "k", record)
        assert records == {"k": _SORTED}


def test_a_list_is_joined_and_no_record_is_dropped() -> None:
    records: dict[str, Any] = {"k": [_SORTED[2], "text"]}
    add_record(records, "k", [_SORTED[0], _SORTED[0]])
    assert len(records["k"]) == 4 and records["k"][:3] == [
        _SORTED[0],
        _SORTED[0],
        _SORTED[2],
    ]
