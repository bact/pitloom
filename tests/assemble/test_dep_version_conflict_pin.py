# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the version record of a package whose strings are an exact pin
the lock agrees with and a range it does not meet (step 8 Q18, ruled
2026-12-21, B): the pin's claim, the one the element's ``version`` entry
is of, is ``selected``. ``conflict/1`` and the entry are written as before.

See also: test_dep_version_conflict.py (one string against the lock),
test_dep_claims.py (the element's entry).
"""

from __future__ import annotations

import dataclasses
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.assemble.spdx3 import deps
from pitloom.assemble.spdx3._dep_claims import dependency_entries
from pitloom.assemble.spdx3._dep_groups import DependencyGroup, group_dependencies
from pitloom.assemble.spdx3._dep_version_conflict import group_version_conflicts
from pitloom.core import claim as cm
from pitloom.core.claim.conflict import conflict_statement, parse_conflict_statement
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.field_conflict import (
    FieldConflict,
    TypedConflict,
    UntypedConflict,
    conflict_candidates,
)
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.lock_origin import LockOrigin, lock_provenance
from tests._license_graph import _new_document


def _list(label: str) -> cm.Claim:
    return cm.Claim(
        field="dependencies",
        source=cm.SourceRef(label=label, kind=cm.KIND_MANIFEST),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )


_DECLARED = claims_entry(_list("pyproject.toml"))
_TWO_FILES = claims_entry(_list("pyproject.toml"), _list("requirements.txt"))
_LOCK = lock_provenance(LockOrigin("pylock.toml", "resolved_lockfile"))
_PIN, _LOCKED = ("pyproject.toml", "selected"), ("pylock.toml", "selected")
_PASSED = ("pyproject.toml", "passed-over")
#: The lock as a source that agrees: every facet its claim has a place for.
_LOCK_AGREES = cm.Agreeing(
    source="pylock.toml",
    kind=cm.KIND_LOCK_FILE,
    asserter=cm.ORIGINATOR,
    basis=cm.DECLARED,
)


def _group(
    declared: list[str], locked: str = "3.6", listing: str = _DECLARED
) -> DependencyGroup:
    (group,) = group_dependencies(
        declared,
        "main",
        locked_versions={"idna": locked},
        dep_provenance=listing,
        locked_provenance=_LOCK,
    ).groups
    return group


def _held(
    group: DependencyGroup, listing: str = _DECLARED
) -> tuple[FieldConflict, ...]:
    return group_version_conflicts(
        (d.conflict for d in group.declared), group.pin_side(listing)
    )


def _record(conflict: FieldConflict) -> cm.ConflictRecord:
    record = conflict.record if isinstance(conflict, TypedConflict) else conflict
    assert isinstance(record, cm.ConflictRecord)
    assert not cm.conflict_problems(record)
    assert record.rules == (("version", cm.RULE_EXPLICIT_PIN),)
    return record


@pytest.mark.parametrize(
    ("declared", "expected"),
    [
        (["idna==3.6", "idna[x]>=4"], [(">=4", *_PASSED), ("3.6", *_PIN)]),
        (["idna[x]>=4", "idna==3.6"], [(">=4", *_PASSED), ("3.6", *_PIN)]),
        (
            ["idna==3.6", "idna[x]>=4", "idna[y]>=5"],
            [(">=4", *_PASSED), ("3.6", *_PIN), (">=5", *_PASSED)],
        ),
        # The version the element writes, however the pin spells it.
        (["idna==3.6.0", "idna[x]>=4"], [(">=4", *_PASSED), ("3.6.0", *_PIN)]),
        (["idna[x]>=4", "idna==3.6.0"], [(">=4", *_PASSED), ("3.6", *_PIN)]),
        (
            ["idna==3.6", "idna[y]==3.6.0", "idna[x]>=4"],
            [(">=4", *_PASSED), ("3.6", *_PIN)],
        ),
        # The pin's own clause is broken by the lock's spelling: one winner,
        # one record.
        (
            ["idna===3.6.0", "idna[x]>=4"],
            [
                ("3.6.0", *_PIN),
                ("3.6", "pylock.toml", "passed-over"),
                (">=4", *_PASSED),
            ],
        ),
        (
            ["idna[x]>=5", "idna==3.6,>=4"],
            [(">=5", *_PASSED), ("3.6", *_PIN), ("3.6", "pylock.toml", "passed-over")],
        ),
        # No pin stands: the lock's claim is the element's.
        (["idna", "idna[x]>=4"], [(">=4", *_PASSED), ("3.6", *_LOCKED)]),
        (["idna===UNKNOWN", "idna[x]>=4"], [(">=4", *_PASSED), ("3.6", *_LOCKED)]),
    ],
    ids=[
        "pin-first",
        "range-first",
        "two-ranges",
        "pin-respelt",
        "pin-respelt-second",
        "two-pins",
        "broken-pin-first",
        "broken-pin-second",
        "no-pin",
        "placeholder-pin",
    ],
)
def test_the_selected_candidate_is_the_elements_claim(
    declared: list[str], expected: list[tuple[str, str, str]]
) -> None:
    group = _group(declared)
    (held,) = _held(group)
    record = _record(held)
    found = [
        (c.claim.value, c.claim.source.label if c.claim.source else "", c.status)
        for c in record.candidates
    ]
    assert found == expected
    selected = next(c for c in record.candidates if c.status == cm.SELECTED)
    entry = dependency_entries(group, _DECLARED, _LOCK)["version"]
    assert isinstance(entry, ClaimEntry)
    (claim,) = entry.claims
    assert claim.source is not None and selected.claim.source is not None
    assert (claim.source.label, claim.asserter, claim.basis) == (
        selected.claim.source.label,
        selected.claim.asserter,
        selected.claim.basis,
    )
    assert selected.claim.value == group.version
    # Step 8 Q18: the lock gave that version too, once however many ranges,
    # unless its own spelling was passed over (or it is the one selected).
    of_lock = [label for _, label, _ in expected if label == "pylock.toml"]
    assert selected.claim.agrees == (() if of_lock else (_LOCK_AGREES,))
    assert not any(c.claim.agrees for c in record.candidates if c is not selected)


def test_the_lock_agrees_in_each_record_the_pin_wins() -> None:
    """``===3.6.0`` splits the ranges into several records (open: "the
    spelling of a version"): the lock is named in each but the one its own
    spelling was passed over in."""
    declared = ["idna==3.6", "idna[x]>=4", "idna[z]===3.6.0", "idna[y]<3"]
    found = [
        (c.claim.value, c.claim.agrees)
        for conflict in _held(_group(declared))
        for c in _record(conflict).candidates
        if c.status == cm.SELECTED
    ]
    agreed = ("3.6", (_LOCK_AGREES,))
    assert found == [agreed, ("3.6.0", ()), agreed]


def test_the_agreeing_lock_is_written_and_read_back() -> None:
    """In the ``conflict/2`` statement, and in no ``conflict/1`` one."""
    held = _held(_group(["idna==3.6", "idna[x]>=4", "idna[y]>=5"]))
    statement: Any = conflict_statement(_record(held[0]))
    (pin,) = [c for c in statement["candidate"] if c["status"] == "selected"]
    assert pin["source"] == "pyproject.toml"
    assert [entry["source"] for entry in pin["agrees"]] == ["pylock.toml"]
    back = parse_conflict_statement(statement).usable_record
    assert back is not None
    assert conflict_statement(back) == statement
    assert "agrees" not in str(conflict_candidates(held)).lower()


def test_conflict_1_and_the_entry_are_written_as_before() -> None:
    group = _group(["idna==3.6", "idna[x]>=4"])
    held = _held(group)
    assert isinstance(held[0], TypedConflict)
    assert conflict_candidates(held) == [
        {"value": ">=4", "role": "declared", "source": _DECLARED},
        {"value": "3.6", "role": "declared", "source": _LOCK},
    ]
    entry = dependency_entries(group, _DECLARED, _LOCK)["version"]
    assert "Method: parsed" in entry
    assert "Rule" not in entry


def test_a_pin_the_lock_breaks_is_its_record_already() -> None:
    """Two spellings of one pin are held apart, as before: no record is
    given another's spelling."""
    group = _group(["idna==3.5.0", "idna[x]==3.5"])
    held = _held(group)
    assert held == group_version_conflicts(d.conflict for d in group.declared)
    assert [_record(c).candidates[0].claim.value for c in held] == ["3.5.0", "3.5"]


def test_the_build_holds_the_pins_claim() -> None:
    """``add_dependencies`` passes the pin on: the record is held only, so
    no SBOM shows it."""
    held: list[tuple[FieldConflict, ...]] = []

    def spy(*args: Any) -> tuple[FieldConflict, ...]:
        held.append(group_version_conflicts(*args))
        return held[-1]

    exporter, creation_info, doc_uuid = _new_document("main")
    with patch.object(deps, "group_version_conflicts", spy):
        deps.add_dependencies(
            ["idna==3.6", "idna[x]>=4"],
            _DECLARED,
            "https://x/1#Package-1",
            creation_info,
            "main",
            doc_uuid,
            exporter,
            offline=True,
            locked_versions={"idna": "3.6"},
            locked_provenance=_LOCK,
        )
    assert [len(found) for found in held] == [1]
    selected = [c for c in _record(held[0][0]).candidates if c.status == cm.SELECTED]
    assert [c.claim.source.label for c in selected if c.claim.source] == [
        "pyproject.toml"
    ]


def test_two_spellings_of_the_version_are_two_records() -> None:
    """The element takes its first string's spelling, the pin has its own."""
    held = _held(_group(["idna[x]>=4", "idna===3.6.0"]))
    chosen = [
        (c.claim.value, c.claim.source.label)
        for one in held
        for c in _record(one).candidates
        if c.status == cm.SELECTED and c.claim.source
    ]
    assert chosen == [("3.6", "pyproject.toml"), ("3.6.0", "pyproject.toml")]


@pytest.mark.parametrize(
    "listing", [_TWO_FILES, "Source: pyproject.toml"], ids=["two-files", "old-form"]
)
def test_a_list_that_keeps_no_one_claim_stays_untyped(listing: str) -> None:
    group = _group(["idna==3.6", "idna[x]>=4"], listing=listing)
    (held,) = _held(group, listing)
    assert isinstance(held, UntypedConflict)
    # Nor does such a pin take the place of a typed record's lock.
    typed = _group(["idna==3.6", "idna[x]>=4"])
    (kept,) = _held(typed, listing)
    selected = [c for c in _record(kept).candidates if c.status == cm.SELECTED]
    assert [c.claim.source.label for c in selected if c.claim.source] == ["pylock.toml"]


@pytest.mark.parametrize(
    "facet", [{"value": "3.7"}, {"basis": cm.MEASURED}], ids=["other-value", "refused"]
)
def test_a_claim_no_record_can_hold_is_not_put_in(facet: dict[str, Any]) -> None:
    """A claim of another value, or with a facet the checks refuse of the
    originator (R4): the lock's candidate stays."""
    listing = ClaimEntry.of((dataclasses.replace(_list("pyproject.toml"), **facet),))
    group = _group(["idna==3.6", "idna[x]>=4"])
    (held,) = _held(group, listing)
    assert held == group.declared[1].conflict
