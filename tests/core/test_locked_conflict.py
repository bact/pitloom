# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.locked_conflict: the held record of a package a
lock pins at several versions, on the main package's ``locked_dependency``
(``no-rule``), and :func:`pitloom.core.lock_origin.lock_conflicts`.

See also: tests/extract/lock/test_several_versions.py (the readers that
note such a package), tests/core/test_lock_origin.py.
"""

from __future__ import annotations

import itertools
import logging

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim._conflict_json import ordered_conflict
from pitloom.core.internal_error import InternalError
from pitloom.core.lock_origin import LockOrigin, lock_claim, lock_conflicts
from pitloom.core.locked_conflict import (
    LOCKED_DEPENDENCY_FIELD,
    SeveralVersions,
    several_versions_conflicts,
)

_ORIGIN = LockOrigin("pylock.toml", "resolved_lockfile")
_CLAIM = lock_claim(_ORIGIN)


def test_every_version_is_passed_over_by_no_rule() -> None:
    records = several_versions_conflicts(
        _CLAIM, [SeveralVersions("cfgv", ("cfgv==3.5.0", "cfgv==3.4.0"))]
    )
    assert len(records) == 1
    record = records[0]
    assert record.field == LOCKED_DEPENDENCY_FIELD == "locked_dependency"
    assert record.rules == (("locked_dependency", cm.RULE_NO_RULE),)
    assert [(c.value, c.status, c.slot) for c in record.candidates] == [
        ("cfgv==3.4.0", cm.PASSED_OVER, None),
        ("cfgv==3.5.0", cm.PASSED_OVER, None),
    ]
    for candidate in record.candidates:
        assert candidate.source == _CLAIM.source
        assert (candidate.asserter, candidate.basis) == (cm.ORIGINATOR, cm.DECLARED)
    assert not cm.conflict_problems(record)


def test_one_order_whatever_order_the_pins_were_met_in() -> None:
    pins = ("cfgv==3.5.0", "cfgv==3.4.0", "cfgv==10.0")
    records = {
        several_versions_conflicts(_CLAIM, [SeveralVersions("cfgv", order)])[0]
        for order in itertools.permutations(pins)
    }
    (record,) = records
    assert ordered_conflict(record) == record


def test_two_pins_a_bar_apart_are_two_candidates() -> None:
    """A ``|`` is kept in the record: ``1|2`` and ``1/2`` are two pins."""
    records = several_versions_conflicts(
        _CLAIM, [SeveralVersions("cfgv", ("cfgv==1|2", "cfgv==1/2"))]
    )
    assert [[c.value for c in r.candidates] for r in records] == [
        ["cfgv==1/2", "cfgv==1|2"]
    ]


def test_three_packages_three_records_in_the_order_given() -> None:
    several = [
        SeveralVersions("b", ("b==1", "b==2")),
        SeveralVersions("a", ("a==1", "a==2", "a==3")),
    ]
    records = several_versions_conflicts(_CLAIM, several)
    assert [len(r.candidates) for r in records] == [2, 3]


@pytest.mark.parametrize(
    "pins",
    [("cfgv==3.4.0",), ("cfgv==1" + chr(0x202E), "cfgv==1" + chr(92) + "u202e")],
    ids=["one-pin", "alike-once-escaped"],
)
def test_a_record_that_breaks_a_rule_is_not_held(
    pins: tuple[str, ...], caplog: pytest.LogCaptureFixture
) -> None:
    """One pin is no conflict; two that print alike are one to a reader.
    A ``DEBUG`` line names the package and the problem codes."""
    with caplog.at_level(logging.DEBUG, logger="pitloom.core.locked_conflict"):
        assert not several_versions_conflicts(_CLAIM, [SeveralVersions("cf\ngv", pins)])
    (record,) = caplog.records
    assert record.levelno == logging.DEBUG
    code = "candidates-too-few" if len(pins) == 1 else "candidate-repeated"
    # The package's line feed is escaped: one line.
    assert record.getMessage() == (
        f"locked_dependency record of 'cf\\ngv' not held: it breaks {code}"
    )


def test_the_note_of_a_superseding_lock_is_on_each_candidate() -> None:
    origin = LockOrigin(
        "uv.lock",
        "resolved_lockfile",
        "poetry.lock",
        several_versions=(SeveralVersions("x", ("x==1", "x==2")),),
    )
    (record,) = lock_conflicts(origin)
    assert {c.note for c in record.candidates} == {"supersedes poetry.lock"}


def test_lock_conflicts_of_an_origin_with_none_is_empty() -> None:
    assert not lock_conflicts(_ORIGIN)
    # No claim is made for none: an origin of an unknown method gives ().
    assert not lock_conflicts(_ORIGIN._replace(method="unknown"))


def test_lock_conflicts_raises_for_an_unknown_method() -> None:
    origin = LockOrigin(
        "x.lock", "unknown", several_versions=(SeveralVersions("x", ("x==1", "x==2")),)
    )
    with pytest.raises(InternalError):
        lock_conflicts(origin)
