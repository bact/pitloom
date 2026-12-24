# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.assemble.spdx3._dep_version_record`: the
``version`` entry of a dependency and the one conflict record of its version,
whose ``selected`` candidate is that entry's claim.

See also: test_dep_version_conflict.py (what disagrees),
test_dep_version_conflict_written.py (the statements in an SBOM),
test_dep_claims.py (the package's entries).
"""

from __future__ import annotations

import dataclasses
import itertools

import pytest

from pitloom.assemble.spdx3._conflict_written import written_record
from pitloom.assemble.spdx3._dep_groups import DependencyGroup, group_dependencies
from pitloom.assemble.spdx3._dep_version_record import version_conflict, version_entry
from pitloom.core import claim as cm
from pitloom.core.claim.conflict import conflict_statement, parse_conflict_statement
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.field_conflict import UntypedConflict
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.lock_origin import LockOrigin, lock_provenance


def _list(label: str) -> cm.Claim:
    return cm.Claim(
        field="dependencies",
        source=cm.SourceRef(label=label, kind=cm.KIND_MANIFEST),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )


_DECLARED = claims_entry(_list("pyproject.toml"))
_LOCK = lock_provenance(LockOrigin("pylock.toml", "resolved_lockfile"))
_PIN_FILE = lock_provenance(LockOrigin("requirements.txt", "pinned_requirements"))
_BOTH = claims_entry(_list("pyproject.toml"), _list("requirements.txt"))
_OLD_DECLARED = "Source: pyproject.toml | Field: dependencies"
_OLD_LOCK = "Source: poetry.lock | Method: resolved_lockfile"
#: The lock as a source that agrees: every facet its claim has a place for.
_LOCK_AGREES = cm.Agreeing(
    source="pylock.toml",
    kind=cm.KIND_LOCK_FILE,
    asserter=cm.ORIGINATOR,
    basis=cm.DECLARED,
)
_PIN, _LOCKED = ("pyproject.toml", "selected"), ("pylock.toml", "selected")
_OVER, _LOCK_OVER = ("pyproject.toml", "passed-over"), ("pylock.toml", "passed-over")


def _group(declared: list[str], locked: str = "3.6") -> DependencyGroup:
    (group,) = group_dependencies(
        declared, "main", locked_versions={"idna": locked}
    ).groups
    return group


def _record(declared: list[str], locked: str = "3.6") -> cm.ConflictRecord:
    held = version_conflict(_group(declared, locked), _DECLARED, _LOCK)
    assert isinstance(held, cm.ConflictRecord)
    record = written_record(held, "version")
    assert record is not None
    return record


def _summary(record: cm.ConflictRecord) -> list[tuple[str | None, str, str]]:
    return [
        (c.claim.value, c.claim.source.label if c.claim.source else "", c.status)
        for c in record.candidates
    ]


@pytest.mark.parametrize(
    ("declared", "expected"),
    [
        (["idna==3.5"], [("3.5", *_PIN), ("3.6", *_LOCK_OVER)]),
        (["idna>=4"], [("3.6", *_LOCKED), (">=4", *_OVER)]),
        (
            ["idna>=4", "idna", "idna[x]>=5", "idna[y]>=4"],
            [("3.6", *_LOCKED), (">=4", *_OVER), (">=5", *_OVER)],
        ),
        (["idna===UNKNOWN", "idna[x]>=4"], [("3.6", *_LOCKED), (">=4", *_OVER)]),
        # The lock agrees with a pin, and a range does not.
        (["idna==3.6", "idna[x]>=4"], [("3.6", *_PIN), (">=4", *_OVER)]),
        (["idna[x]>=4", "idna==3.6"], [("3.6", *_PIN), (">=4", *_OVER)]),
        # The pin's own spelling, though the package shows 3.6 in the second.
        (["idna==3.6.0", "idna[x]>=4"], [("3.6.0", *_PIN), (">=4", *_OVER)]),
        (["idna[x]>=4", "idna==3.6.0"], [("3.6.0", *_PIN), (">=4", *_OVER)]),
        # Two spellings of one pin are one candidate: the first stands.
        (["idna==3.5.0", "idna[x]==3.5"], [("3.5.0", *_PIN), ("3.6", *_LOCK_OVER)]),
        (
            ["idna==3.6", "idna[y]==3.6.0", "idna[x]>=4"],
            [("3.6", *_PIN), (">=4", *_OVER)],
        ),
        # ``===`` compares the text, so the lock's spelling gave way.
        (
            ["idna==3.6", "idna[x]>=4", "idna[z]===3.6.0", "idna[y]<3"],
            [("3.6.0", *_PIN), ("3.6", *_LOCK_OVER), ("<3", *_OVER), (">=4", *_OVER)],
        ),
        (
            ["idna[x]>=5", "idna==3.6,>=4"],
            [("3.6", *_PIN), ("3.6", *_LOCK_OVER), (">=5", *_OVER)],
        ),
    ],
    ids=[
        "pin",
        "range",
        "two-ranges",
        "placeholder-pin",
        "pin-first",
        "range-first",
        "pin-respelt",
        "pin-respelt-second",
        "two-spellings",
        "two-spellings-and-range",
        "arbitrary-equality",
        "self-contradicting",
    ],
)
def test_the_selected_candidate_is_the_elements_claim(
    declared: list[str], expected: list[tuple[str, str, str]]
) -> None:
    record = _record(declared)
    assert _summary(record) == expected
    assert record.rules == (("version", cm.RULE_EXPLICIT_PIN),)
    stands, *passed = record.candidates
    entry = version_entry(_group(declared), _DECLARED, _LOCK)
    assert isinstance(entry, ClaimEntry)
    assert [dataclasses.replace(stands.claim, value=None)] == list(entry.claims)
    assert stands.claim.rule == cm.RULE_EXPLICIT_PIN
    assert (stands.slot, stands.value_type) == ("version", None)
    # The lock is one source that agrees, or a candidate, never both.
    of_lock = "pylock.toml" in [label for _, label, _ in expected]
    assert stands.claim.agrees == (() if of_lock else (_LOCK_AGREES,))
    for found in passed:
        value = found.claim.value or ""
        assert (found.slot, found.claim.rule, found.claim.agrees) == (None, None, ())
        assert found.value_type == (None if value[0].isdigit() else "specifier")


def test_each_candidate_says_where_its_version_is() -> None:
    """As the entries do: a string's is parsed out of the declared list, a
    lock's is the key of the package's own record."""
    (declared, locked) = _record(["idna==3.5"]).candidates
    assert (declared.claim.method, declared.claim.package) == (cm.PARSED, None)
    assert locked.claim.source == cm.SourceRef(
        label="pylock.toml", kind=cm.KIND_LOCK_FILE, location="version"
    )
    assert (locked.claim.method, locked.claim.package) == (None, "idna")


def test_a_pin_file_names_no_key() -> None:
    held = version_conflict(_group(["idna>=4"]), _DECLARED, _PIN_FILE)
    assert isinstance(held, cm.ConflictRecord)
    source = held.candidates[0].claim.source
    assert source == cm.SourceRef(label="requirements.txt", kind=cm.KIND_PIN_FILE)


@pytest.mark.parametrize(
    "deps",
    [
        ["idna==3.6", "idna[x]>=4", "idna[y]>=5"],
        # The pin that disagrees with the lock is the one that stands.
        ["idna==3.6", "idna[z]===3.6.0", "idna[y]>=5"],
        ["idna==3.6", "idna[z]==3.6.0,>=4", "idna[y]>=5"],
    ],
    ids=["agreeing-pin", "other-text", "self-contradicting"],
)
def test_one_record_whatever_order_the_strings_were_met_in(deps: list[str]) -> None:
    records = [_record(list(order)) for order in itertools.permutations(deps)]
    assert len(records) == 6 and all(found == records[0] for found in records)


@pytest.mark.parametrize(
    "declared", [["idna==3.6.0"], ["idna"], ["idna>=3"]], ids=["pin", "bare", "range"]
)
def test_no_disagreement_is_no_record_and_no_rule(declared: list[str]) -> None:
    group = _group(declared)
    assert version_conflict(group, _DECLARED, _LOCK) is None
    entry = version_entry(group, _DECLARED, _LOCK)
    assert isinstance(entry, ClaimEntry)
    assert (entry.claims[0].rule, entry.claims[0].agrees) == (None, ())


def test_the_statement_is_read_back() -> None:
    statement = conflict_statement(_record(["idna==3.6", "idna[x]>=4"]))
    back = parse_conflict_statement(statement).usable_record
    assert back is not None
    assert conflict_statement(back) == statement


@pytest.mark.parametrize(
    ("listing", "lock_entry"),
    [
        (_OLD_DECLARED, _LOCK),
        (_DECLARED, _OLD_LOCK),
        (_BOTH, _LOCK),
        (_DECLARED, _BOTH),
    ],
    ids=["declared-old-form", "lock-old-form", "two-files", "two-locks"],
)
@pytest.mark.parametrize("version", ["==3.5", ">=4"], ids=["pin", "range"])
def test_an_entry_that_keeps_no_one_claim_is_held_as_conflict_1(
    listing: str, lock_entry: str, version: str
) -> None:
    """Which file holds the string is not known, so no candidate is made up:
    the declared side, then the lock's, each once."""
    group = _group([f"idna{version}", f"idna[x]{version}"])
    assert version_conflict(group, listing, lock_entry) == UntypedConflict(
        (
            {"value": version.lstrip("="), "role": "declared", "source": listing},
            {"value": "3.6", "role": "declared", "source": lock_entry},
        )
    )


def test_only_a_string_that_disagrees_is_a_side_of_conflict_1() -> None:
    held = version_conflict(_group(["idna", "idna[x]>=4"]), _DECLARED, _OLD_LOCK)
    assert isinstance(held, UntypedConflict)
    assert [side["value"] for side in held.candidates] == [">=4", "3.6"]


def test_a_lock_with_no_claim_that_agrees_with_a_pin_is_a_side() -> None:
    """No claim, so the pin's cannot name it in ``agrees``."""
    held = version_conflict(_group(["idna==3.6", "idna[x]>=4"]), _DECLARED, _OLD_LOCK)
    assert isinstance(held, UntypedConflict)
    assert [(side["value"], side.get("source")) for side in held.candidates] == [
        (">=4", _DECLARED),
        ("3.6", _OLD_LOCK),
    ]


@pytest.mark.parametrize(
    ("dep", "place"), [("idna>=4", 0), ("idna==3.5", 1)], ids=["kept", "passed-over"]
)
def test_a_locks_candidate_says_which_lock_it_supersedes(dep: str, place: int) -> None:
    origin = LockOrigin("pylock.toml", "resolved_lockfile", "poetry.lock")
    group, lock = _group([dep]), lock_provenance(origin)
    held = version_conflict(group, _DECLARED, lock)
    assert isinstance(held, cm.ConflictRecord)
    notes = [found.claim.note for found in held.candidates]
    assert notes[place] == "supersedes poetry.lock" and notes[1 - place] is None
    entry = version_entry(group, _DECLARED, lock)
    assert isinstance(entry, ClaimEntry) and entry.claims[0].note is None


def test_a_record_that_would_lose_one_side_is_held_as_conflict_1() -> None:
    """The lock's entry keeps no claim; the pin's and the range's do."""
    group = _group(["idna===3.6.0", "idna[x]>=4"])
    held = version_conflict(group, _DECLARED, _OLD_LOCK)
    assert isinstance(held, UntypedConflict)
    assert [side["value"] for side in held.candidates] == ["3.6.0", "3.6", ">=4"]


def test_a_source_the_list_agrees_with_stays_named_before_the_lock() -> None:
    before = cm.Agreeing(source="setup.cfg", kind=cm.KIND_MANIFEST)
    listing = claims_entry(
        dataclasses.replace(_list("pyproject.toml"), agrees=(before,))
    )
    entry = version_entry(_group(["idna==3.6", "idna[x]>=4"]), listing, _LOCK)
    assert isinstance(entry, ClaimEntry)
    assert entry.claims[0].agrees == (before, _LOCK_AGREES)


def test_a_lock_of_todays_form_is_not_named_as_agreeing() -> None:
    entry = version_entry(_group(["idna==3.6", "idna[x]>=4"]), _DECLARED, _OLD_LOCK)
    assert isinstance(entry, ClaimEntry)
    assert entry.claims[0].agrees == ()


def test_a_record_that_breaks_a_rule_is_held_as_conflict_1() -> None:
    """A lock claim with a facet the checks refuse of the originator."""
    lock = ClaimEntry.of((dataclasses.replace(_list("a.lock"), basis=cm.MEASURED),))
    held = version_conflict(_group(["idna==3.5"]), _DECLARED, lock)
    assert isinstance(held, UntypedConflict)
    assert [side["value"] for side in held.candidates] == ["3.5", "3.6"]
