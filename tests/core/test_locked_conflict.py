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
        _CLAIM, [SeveralVersions("cfgv", ("3.5.0", "3.4.0"))]
    )
    assert len(records) == 1
    record = records[0]
    assert record.field == LOCKED_DEPENDENCY_FIELD == "locked_dependency"
    assert record.rules == (("locked_dependency", cm.RULE_NO_RULE),)
    # The value is the version alone, the package its claim's (step 8 Q17 B).
    assert [
        (c.claim.value, c.value_type, c.claim.package, c.status, c.slot)
        for c in record.candidates
    ] == [
        ("3.4.0", "version", "cfgv", cm.PASSED_OVER, None),
        ("3.5.0", "version", "cfgv", cm.PASSED_OVER, None),
    ]
    for candidate in record.candidates:
        assert candidate.claim.source == _CLAIM.source
        assert (candidate.claim.asserter, candidate.claim.basis) == (
            cm.ORIGINATOR,
            cm.DECLARED,
        )
    assert not cm.conflict_problems(record)


def test_a_package_has_the_name_of_its_other_claims() -> None:
    records = several_versions_conflicts(
        _CLAIM, [SeveralVersions("Foo_Bar", ("1", "2"))]
    )
    assert {c.claim.package for r in records for c in r.candidates} == {"foo-bar"}


def test_versions_a_masked_credential_apart_are_one() -> None:
    urls = ("===https://b:pw2@h/x", "===https://a:pw1@h/x")
    records = several_versions_conflicts(
        _CLAIM, [SeveralVersions("x", ("===1.0", *urls))]
    )
    assert [[c.claim.value for c in r.candidates] for r in records] == [
        ["===1.0", urls[1]]
    ]


def test_one_order_whatever_order_the_versions_were_met_in() -> None:
    versions = ("3.5.0", "3.4.0", "10.0")
    records = {
        several_versions_conflicts(_CLAIM, [SeveralVersions("cfgv", order)])[0]
        for order in itertools.permutations(versions)
    }
    (record,) = records
    assert ordered_conflict(record) == record


def test_two_versions_a_bar_apart_are_two_candidates() -> None:
    """A ``|`` is kept in the record: ``1|2`` and ``1/2`` are two versions."""
    records = several_versions_conflicts(
        _CLAIM, [SeveralVersions("cfgv", ("1|2", "1/2"))]
    )
    assert [[c.claim.value for c in r.candidates] for r in records] == [["1/2", "1|2"]]


def test_three_packages_three_records_in_the_order_given() -> None:
    several = [
        SeveralVersions("b", ("1", "2")),
        SeveralVersions("a", ("1", "2", "3")),
    ]
    records = several_versions_conflicts(_CLAIM, several)
    assert [len(r.candidates) for r in records] == [2, 3]


@pytest.mark.parametrize(
    "versions",
    [
        ("3.4.0",),
        ("1" + chr(0x202E), "1" + chr(92) + "u202e"),
        ("===https://a:pw1@h/x", "===https://b:pw2@h/x"),
    ],
    ids=["one-version", "alike-once-escaped", "alike-once-masked"],
)
def test_a_record_that_breaks_a_rule_is_not_held(
    versions: tuple[str, ...], caplog: pytest.LogCaptureFixture
) -> None:
    """One version is no conflict; two that print alike are one to a reader.
    A ``DEBUG`` line names the package and the problem codes."""
    with caplog.at_level(logging.DEBUG, logger="pitloom.core.locked_conflict"):
        assert not several_versions_conflicts(
            _CLAIM, [SeveralVersions("cf\ngv", versions)]
        )
    (record,) = caplog.records
    assert record.levelno == logging.DEBUG
    alike = chr(0x202E) in "".join(versions)
    code = "candidate-repeated" if alike else "candidates-too-few"
    # The package's line feed is escaped: one line.
    assert record.getMessage() == (
        f"locked_dependency record of 'cf\\ngv' not held: it breaks {code}"
    )


def test_the_note_of_a_superseding_lock_is_on_each_candidate() -> None:
    origin = LockOrigin(
        "uv.lock",
        "resolved_lockfile",
        "poetry.lock",
        several_versions=(SeveralVersions("x", ("1", "2")),),
    )
    (record,) = lock_conflicts(origin)
    assert {c.claim.note for c in record.candidates} == {"supersedes poetry.lock"}


def test_lock_conflicts_of_an_origin_with_none_is_empty() -> None:
    assert not lock_conflicts(_ORIGIN)
    # No claim is made for none: an origin of an unknown method gives ().
    assert not lock_conflicts(_ORIGIN._replace(method="unknown"))


def test_lock_conflicts_raises_for_an_unknown_method() -> None:
    origin = LockOrigin(
        "x.lock", "unknown", several_versions=(SeveralVersions("x", ("1", "2")),)
    )
    with pytest.raises(InternalError):
        lock_conflicts(origin)
