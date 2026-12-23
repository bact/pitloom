# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two ``fields/2`` statements about one element as one
(:mod:`pitloom.assemble.spdx3._fragments_fields`).

See also: tests/assemble/test_fragments_annotations.py (whole merges).
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from pitloom.assemble.spdx3._fragments_fields import united_fields
from pitloom.core.claim import FIELDS_SCHEMA_V1, FIELDS_SCHEMA_V2
from pitloom.core.internal_error import InternalError

_A = {"asserter": "sbom-tool"}
_B = {"asserter": "originator"}


def _v2(**maps: Any) -> str:
    return json.dumps({"schema": FIELDS_SCHEMA_V2, "kind": "fields", **maps})


@pytest.mark.parametrize(
    ("first", "second", "united", "conflicts"),
    [
        ({"field": {"a": _A}}, {"field": {"b": _B}}, {"field": {"a": _A, "b": _B}}, []),
        ({"field": {"a": _A}}, {"field": {"a": _A}}, {"field": {"a": _A}}, []),
        (
            {"field": {"a": _A, "c": _A}},
            {"field": {"c": _B, "a": _B}},
            {"field": {"a": _A, "c": _A}},
            ["a", "c"],
        ),
        (
            {"field": {"a": _A}},
            {"legacy": {"a": _A, "b": _B}},
            {"field": {"a": _A}, "legacy": {"b": _B}},
            ["a"],
        ),
        (
            {"field": {"a": _A}},
            {"stand_in": {"b": "name-default"}},
            {"field": {"a": _A}, "stand_in": {"b": "name-default"}},
            [],
        ),
        (
            {"source_outcome": ["x", "y"]},
            {"source_outcome": ["y", "z"]},
            {"source_outcome": ["x", "y", "z"]},
            [],
        ),
        (
            {"field": {"a": _A}},
            {"source_outcome": ["x"]},
            {"field": {"a": _A}, "source_outcome": ["x"]},
            [],
        ),
    ],
    ids=["each-own", "equal", "differ", "maps", "mark", "outcomes", "outcome-new"],
)
def test_each_lacking_entry_is_taken_and_a_differing_one_named(
    first: dict[str, Any],
    second: dict[str, Any],
    united: dict[str, Any],
    conflicts: list[str],
) -> None:
    found = united_fields(_v2(**first), _v2(**second))
    assert found is not None
    assert json.loads(found.statement) == json.loads(_v2(**united))
    assert [name for name, _, _ in found.conflicts] == conflicts


def test_a_conflict_holds_both_entries_as_json() -> None:
    found = united_fields(_v2(field={"a": _A}), _v2(field={"a": _B}))
    assert found is not None
    ((_, kept, dropped),) = found.conflicts
    assert (json.loads(kept), json.loads(dropped)) == (_A, _B)


@pytest.mark.parametrize(
    "other",
    [
        None,
        "not JSON",
        "[]",
        json.dumps({"schema": FIELDS_SCHEMA_V1, "kind": "fields", "fields": {}}),
        _v2(field=[]),
        _v2(source_outcome="x"),
        _v2(field={"a": {"source": "\ud800"}}),
    ],
    ids=["none", "text", "list", "v1", "map-type", "outcome-type", "surrogate"],
)
def test_any_other_pair_is_not_united(other: str | None) -> None:
    good = _v2(field={"b": _B})
    assert united_fields(good, good) is not None
    assert united_fields(good, other) is None
    assert united_fields(other, good) is None


def test_a_programming_error_is_not_swallowed(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(_value: object) -> str:
        raise InternalError("bug")

    monkeypatch.setattr(
        "pitloom.assemble.spdx3._fragments_fields.canonical_json", broken
    )
    with pytest.raises(InternalError):
        united_fields(_v2(field={"a": _A}), _v2(field={"b": _B}))
