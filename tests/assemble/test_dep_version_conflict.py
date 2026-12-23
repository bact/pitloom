# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.assemble.spdx3._dep_version_conflict: a dependency's
version that its declared string and the lock state differently, held as
a typed record (``explicit-pin``) or as today's candidates, and printed as
today's ``conflict/1``.

See also: test_deps_resolution_pins.py (the ``WARNING:`` lines of the same
choice), tests/core/test_field_conflict.py (the holder and printer),
test_dep_version_conflict_written.py (the statements written),
test_dep_version_conflict_pin.py (a pin that agrees with the lock).
"""

from __future__ import annotations

import itertools

import pytest

from pitloom.assemble.spdx3._dep_version_conflict import (
    VERSION_FIELD,
    build_dependency_version_conflict,
    group_version_conflicts,
)
from pitloom.core import claim as cm
from pitloom.core.claim._conflict_json import ordered_conflict
from pitloom.core.field_conflict import (
    ConflictCandidate,
    FieldConflict,
    UntypedConflict,
    conflict_candidates,
)
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.lock_origin import LockOrigin, lock_provenance

_DECLARED = claims_entry(
    cm.Claim(
        field="dependencies",
        source=cm.SourceRef(
            label="pyproject.toml",
            kind=cm.KIND_MANIFEST,
            location="project.dependencies",
        ),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )
)
_LOCK = lock_provenance(LockOrigin("pylock.toml", "resolved_lockfile"))
#: A declared list read from two files: which holds a string is not known.
_TWO_FILES = claims_entry(
    *_DECLARED.claims,
    cm.Claim(
        field="dependencies",
        source=cm.SourceRef(label="requirements.txt", kind=cm.KIND_MANIFEST),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    ),
)
#: Today's form of the two entries: no claims kept.
_OLD_DECLARED = "Source: pyproject.toml | Field: dependencies"
_OLD_LOCK = "Source: requirements.txt | Method: resolved_lockfile"


def _conflict(
    dep: str, locked: str, dep_source: str = _DECLARED, locked_source: str = _LOCK
) -> FieldConflict | None:
    return build_dependency_version_conflict(
        dep, locked, dep_source=dep_source, locked_source=locked_source
    )


def _record(dep: str, locked: str) -> cm.ConflictRecord:
    found = _conflict(dep, locked)
    assert isinstance(found, cm.ConflictRecord)
    return found


def _written(value: str, source: str) -> ConflictCandidate:
    return {"value": value, "role": "declared", "source": source}


def _summary(record: cm.ConflictRecord) -> list[tuple[str | None, str, str | None]]:
    return [(c.claim.value, c.status, c.slot) for c in record.candidates]


def test_a_pin_stands_over_the_lock() -> None:
    record = _record("six==1.15.0", "1.16.0")
    assert record.field == VERSION_FIELD == "version"
    assert record.rules == (("version", cm.RULE_EXPLICIT_PIN),)
    assert _summary(record) == [
        ("1.15.0", cm.SELECTED, "version"),
        ("1.16.0", cm.PASSED_OVER, None),
    ]
    assert [c.value_type for c in record.candidates] == [None, None]
    assert record.candidates[0].claim.source == _DECLARED.claims[0].source
    assert record.candidates[1].claim.source == _LOCK.claims[0].source
    assert not cm.conflict_problems(record)
    assert conflict_candidates([record]) == [
        _written("1.15.0", _DECLARED),
        _written("1.16.0", _LOCK),
    ]


def test_the_lock_stands_over_a_range_it_does_not_meet() -> None:
    record = _record("idna>=4", "3.6")
    assert record.rules == (("version", cm.RULE_EXPLICIT_PIN),)
    assert _summary(record) == [
        (">=4", cm.PASSED_OVER, None),
        ("3.6", cm.SELECTED, "version"),
    ]
    assert [c.value_type for c in record.candidates] == ["specifier", None]
    assert not cm.conflict_problems(record)
    # Written as today: the declared side first.
    assert conflict_candidates([record]) == [
        _written(">=4", _DECLARED),
        _written("3.6", _LOCK),
    ]


@pytest.mark.parametrize(
    ("dep", "locked"),
    [
        ("requests==1.0", "1.0.0"),
        ("requests>=2.0", "2.31.0"),
        ("requests", "2.31.0"),
        ("not a valid == requirement >= string", "2.31.0"),
    ],
    ids=["pep440-equal", "range-met", "unpinned", "unparseable"],
)
def test_no_conflict(dep: str, locked: str) -> None:
    """``==1.0`` against ``1.0.0`` agrees (PEP 440); a constraint that
    cannot be read is no confirmed conflict."""
    assert _conflict(dep, locked) is None


@pytest.mark.parametrize(
    ("dep_source", "locked_source"),
    [
        (_OLD_DECLARED, _LOCK),
        (_DECLARED, _OLD_LOCK),
        (_TWO_FILES, _LOCK),
    ],
    ids=["declared-old-form", "lock-old-form", "several-claims"],
)
def test_an_entry_that_keeps_no_one_claim_is_held_untyped(
    dep_source: str, locked_source: str
) -> None:
    found = _conflict("six==1.15.0", "1.16.0", dep_source, locked_source)
    assert found == UntypedConflict(
        (_written("1.15.0", dep_source), _written("1.16.0", locked_source))
    )


def test_the_package_of_a_lock_claim_is_held() -> None:
    """Its candidate holds the claim whole (step 8 Q13 b)."""
    claim = cm.Claim(
        field="locked_dependencies",
        source=cm.SourceRef(label="pylock.toml", kind=cm.KIND_LOCK_FILE),
        package="six",
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )
    found = _conflict("six==1.15.0", "1.16.0", locked_source=claims_entry(claim))
    assert isinstance(found, cm.ConflictRecord)
    assert [c.claim.package for c in found.candidates] == [None, "six"]


def test_only_a_lock_that_gave_way_to_the_pin_is_named_as_agreeing() -> None:
    """Without a pin's side no winner changes: a pin of another file beside
    a range the lock broke is a record apart, and neither names the other."""
    other = cm.Claim(
        field="dependencies",
        source=cm.SourceRef(label="requirements.txt", kind=cm.KIND_MANIFEST),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )
    ranged = _conflict("idna>=4", "3.6")
    pinned = _conflict("idna===3.6.0", "3.6", claims_entry(other))
    assert group_version_conflicts([ranged, pinned]) == (ranged, pinned)


def test_two_ranges_against_one_lock_are_one_record_of_three() -> None:
    held = group_version_conflicts(
        [_conflict("idna>=4", "3.6"), None, _conflict("idna[x]>=5", "3.6")]
    )
    (record,) = held
    assert isinstance(record, cm.ConflictRecord)
    assert _summary(record) == [
        (">=4", cm.PASSED_OVER, None),
        ("3.6", cm.SELECTED, "version"),
        (">=5", cm.PASSED_OVER, None),
    ]
    assert not cm.conflict_problems(record)
    assert conflict_candidates(held) == [
        _written(">=4", _DECLARED),
        _written("3.6", _LOCK),
        _written(">=5", _DECLARED),
    ]


def test_one_order_whatever_order_the_strings_were_met_in() -> None:
    """The record keeps the order met, as ``conflict/1`` writes it; its
    one order (:func:`ordered_conflict`) is the same for every order."""
    deps = ["idna>=4", "idna[x]>=5", "idna[y]>=6"]
    orders = set()
    for permutation in itertools.permutations(deps):
        held = group_version_conflicts(_conflict(d, "3.6") for d in permutation)
        assert len(held) == 1 and isinstance(held[0], cm.ConflictRecord)
        orders.add(ordered_conflict(held[0]))
    assert len(orders) == 1
    only = orders.pop()
    assert [c.claim.value for c in only.candidates] == ["3.6", ">=4", ">=5", ">=6"]


def test_the_same_conflict_twice_is_held_once() -> None:
    first = _conflict("six==1.15.0", "1.16.0")
    assert group_version_conflicts([first, _conflict("six[x]==1.15.0", "1.16.0")]) == (
        first,
    )
    assert group_version_conflicts([None, None]) == ()


def test_two_spellings_of_one_pin_are_held_apart_and_written_as_today() -> None:
    """``==1.15`` and ``==1.15.0`` name one release, so one package; each
    would be ``selected``, so the two records are not joined (no record
    gets a second winner) and ``conflict/1`` lists the lock's value once."""
    first = _conflict("six==1.15.0", "1.16.0")
    second = _conflict("six[x]==1.15", "1.16.0")
    held = group_version_conflicts([first, second])
    assert held == (first, second)
    assert conflict_candidates(held) == [
        _written("1.15.0", _DECLARED),
        _written("1.16.0", _LOCK),
        _written("1.15", _DECLARED),
    ]


def test_old_form_entries_are_written_as_today() -> None:
    held = group_version_conflicts(
        [
            _conflict("requests>=2.0", "1.5.0", _OLD_DECLARED, _OLD_LOCK),
            _conflict("requests[b]>=3.0", "1.5.0", _OLD_DECLARED, _OLD_LOCK),
        ]
    )
    assert all(isinstance(found, UntypedConflict) for found in held)
    assert conflict_candidates(held) == [
        _written(">=2.0", _OLD_DECLARED),
        _written("1.5.0", _OLD_LOCK),
        _written(">=3.0", _OLD_DECLARED),
    ]


@pytest.mark.parametrize("dep", ["six===UNKNOWN", "six===unknown", "six===UNKNOWN,>=1"])
def test_a_placeholder_pin_is_no_candidate(dep: str) -> None:
    """``===UNKNOWN`` is no claim: it gives way to the lock's real
    ``1.16.0`` with no conflict (value-strength.md, rule 2; ruled
    2026-12-22). ``===unknown`` is the same pin (``===`` ignores letter
    case; Hatchling's normalisation spells it so)."""
    assert _conflict(dep, "1.16.0") is None


def test_a_placeholder_pin_leaves_the_rest_of_the_string() -> None:
    """The clause dropped, a range the lock does not meet still
    conflicts, the lock's version kept (held in the order written)."""
    record = _record("six===UNKNOWN,>=2", "1.16.0")
    assert _summary(record) == [
        (">=2", cm.PASSED_OVER, None),
        ("1.16.0", cm.SELECTED, "version"),
    ]
