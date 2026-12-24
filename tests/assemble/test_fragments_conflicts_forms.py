# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One value in several forms, and records of other tools, as the conflict
records of a merge are joined.

See also: ``test_fragments_conflicts_reread.py`` (a merged SBOM read back).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.assemble.spdx3._fragments_candidates import Candidates
from pitloom.core import claim as cm
from tests._candidates import candidate
from tests._merge_conflicts import (
    ELEMENT,
    Merged,
    annotation,
    document,
    element,
    merge,
)

pytestmark = pytest.mark.platform  # paths and files

_RAW = "https://u:secretpw1@h.example/a"
_MASKED = "https://***:***@h.example/a"
_LIKENESSES = "pitloom.assemble.spdx3._fragments_candidates.Candidates._likenesses"


def _file(version: str, **fields: Any) -> list[dict[str, Any]]:
    return [element(software_packageVersion=version, **fields)]


def _values(merged: Merged, field: str) -> list[tuple[Any, ...]]:
    found = merged.records[ELEMENT, field].candidates
    return [(one.claim.value, one.status, one.fragment) for one in found]


def _statement(field: str, *values: tuple[str, str], **of_first: str) -> str:
    """A record of *field* of ``(value, fragment)`` pairs, the first one
    ``selected``."""
    candidates = [
        {"fragment": file, "kind": "fragment", "source": file, "value": value}
        for value, file in values
    ]
    first = {"slot": field, "status": "selected", **of_first}
    rest = [{**one, "status": "passed-over"} for one in candidates[1:]]
    return json.dumps(
        {
            "candidate": [{**candidates[0], **first}, *rest],
            "field": field,
            "kind": "conflict",
            "rule": {first["slot"]: "tie-break"},
            "schema": cm.CONFLICT_SCHEMA,
        }
    )


@pytest.mark.parametrize("again", [False, True], ids=["mask first", "merged again"])
def test_a_credential_whose_mask_stands_is_masked_everywhere(
    tmp_path: Path, again: bool
) -> None:
    raw = _file(_RAW, comment=f"from {_RAW}")
    files: list[tuple[str, Any]] = [
        ("a.json", _file(_MASKED)),
        ("b.json", raw),
        ("c.json", _file("3")),
    ]
    if again:
        first = merge(tmp_path / "1", document("f"), files[1:], directory=True)
        files = [("a.json", first), ("b.json", raw)]
    merged = merge(tmp_path / "2", document("s"), files, directory=True)
    assert "secretpw1" not in merged.text
    assert _values(merged, "version")[0][:2] == (_MASKED, cm.SELECTED)


@pytest.mark.parametrize(
    ("field", "slot"),
    [
        ("license", "license_declared"),
        ("license", "declared_license"),  # the word of an earlier version
        ("base_model", None),
    ],
)
def test_a_record_of_a_field_with_other_slots_stays(
    tmp_path: Path, field: str, slot: str | None
) -> None:
    """No merge writes one: both are left as they are."""
    first = {"slot": slot} if slot else {}
    if first:
        first |= {"asserter": "originator", "basis": "declared"}
    files = []
    held = _statement(field, ("MIT", "a.json"), ("0BSD", "b.json"), **first)
    for name in ("m", "n"):
        files.append((f"{name}.json", [*_file("1"), annotation(held, name)]))
    merged = merge(tmp_path, document("s"), files, directory=True)
    assert merged.statements == [held, held]


def test_a_value_is_compared_as_it_is_written(tmp_path: Path) -> None:
    """A record of another tool may hold a control character as it is."""
    raw = "a\u202eb"
    held = _statement("version", ("1", "b.json"), (raw, "a.json"))
    files = [
        ("m.json", [*_file("1"), annotation(held)]),
        ("n.json", _file(raw)),
        ("z.json", _file("3")),
    ]
    merged = merge(tmp_path, document("s"), files, directory=True)
    assert _values(merged, "version") == [
        ("1", cm.SELECTED, "b.json"),
        ("3", cm.PASSED_OVER, "z.json"),
        ("a\\u202eb", cm.PASSED_OVER, "a.json"),
    ]


def test_a_placeholder_at_another_depth_is_no_candidate(tmp_path: Path) -> None:
    held = _statement("name", ("x/UNKNOWN", "a.json"), ("q", "b.json"))
    base = document("s", [element(name="UNKNOWN"), annotation(held)])
    files = [("c.json", [element(name="r")])]
    merged = merge(tmp_path, base, files)
    assert {one[:2] for one in _values(merged, "name")} == {
        (value, cm.PASSED_OVER) for value in ("x/UNKNOWN", "q", "r")
    }


def test_a_long_path_is_gone_through_once() -> None:
    """However many shorter names match it, alone or in a record."""
    long, count = "a/" * 50 + "p", 20
    candidates = Candidates("name", {})
    candidates.add(candidate("name", cm.PASSED_OVER, value=long))
    with patch(_LIKENESSES, autospec=True, return_value=[]) as read:
        for n in range(count):
            short = candidate("name", cm.PASSED_OVER, value="p", fragment=f"{n}.json")
            assert candidates.add(short) == 0
            assert candidates.add_record([short]) is None
    assert not read.called and len(candidates.found) == 1


def test_a_record_that_lacks_a_value_is_not_compared() -> None:
    candidates = Candidates("version", {})
    held = [candidate("version", cm.PASSED_OVER, value=str(n)) for n in range(3)]
    for one in held:
        candidates.add(one)
    with patch("pitloom.assemble.spdx3._fragments_candidates.Counter") as counted:
        assert not candidates.are(held[:2])
    assert not counted.called
    assert candidates.are(held[::-1]) and not candidates.are([*held[:2], held[0]])
