# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the one order of a conflict record's candidates and grades.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._conflict_json`,
``test_conflict_json.py`` (the printer and the round trip).
"""

from __future__ import annotations

import dataclasses
import itertools
from typing import Any

import pytest

from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import _vocab as v
from pitloom.core.claim._check_conflict import conflict_problems
from pitloom.core.claim._conflict_json import (
    conflict_statement,
    ordered_conflict,
    parse_conflict_statement,
)
from pitloom.core.claim._records import Agreeing, ConflictRecord, Grade, SourceRef
from pitloom.core.claim._vocab import ConflictGrade
from tests._candidates import changed
from tests.core.claim.test_conflict_json import PAGE, VERSION

_CONC = v.CONCLUDED_LICENSE_SLOT
_MIT, _APACHE = PAGE.candidates
_PIN, _LOCK = VERSION.candidates


def test_the_candidates_are_sorted_and_the_grades_follow_them() -> None:
    """Status first (``selected``, ``coexisting``, ``passed-over``, an
    unknown word last), then slot, value and source label; equal ones in
    the order given."""
    bad: Any = "won"
    passed = changed(_LOCK, value="b")
    no_source = changed(passed, source=None)
    other_label = changed(passed, source=SourceRef(label="a.lock"))
    given = (
        changed(_MIT, status=bad),  # 0 -> 8
        passed,  # 1 -> 7
        changed(passed, value="a"),  # 2 -> 4
        other_label,  # 3 -> 6
        no_source,  # 4 -> 5
        _MIT,  # 5 -> 3
        _APACHE,  # 6 -> 2
        changed(_MIT, status="selected", slot=_CONC),  # 7 -> 0
        changed(_MIT, slot=_CONC),  # 8 -> 1
    )
    record = ConflictRecord(
        field="license",
        candidates=given,
        grades=(Grade((5, 6), "compatible"), Grade((6, 9), "compatible")),
    )
    found = ordered_conflict(record)
    assert [given.index(one) for one in found.candidates] == [7, 8, 6, 5, 2, 4, 3, 1, 0]
    # A place outside the list stays as given; the checks report it.
    assert found.grades == (Grade((2, 3), "compatible"), Grade((2, 9), "compatible"))
    assert ordered_conflict(found) == found


def test_the_order_is_one_whatever_order_the_builder_met_them_in() -> None:
    """Four candidates and three graded pairs in each of the 24 orders,
    each pair turned in half of them: one statement."""
    base = (_MIT, _APACHE, changed(_MIT, value="ISC"), _LOCK)
    graded: list[tuple[int, int, ConflictGrade]] = [
        (0, 1, "incompatible"),
        (0, 2, "compatible"),
        (1, 2, "compatible"),
    ]
    statements = set()
    for number, order in enumerate(itertools.permutations(range(4))):
        place = {old: new for new, old in enumerate(order)}
        grades = [Grade((place[a], place[b]), word) for a, b, word in graded]
        if number % 2:
            grades = [Grade((g.pair[1], g.pair[0]), g.grade) for g in grades]
        record = ConflictRecord(
            field="license",
            candidates=tuple(base[index] for index in order),
            grades=tuple(grades[number % 3 :] + grades[: number % 3]),
        )
        found = ordered_conflict(record)
        assert [grade.pair for grade in found.grades] == [(0, 1), (0, 2), (1, 2)]
        statements.add(canonical_json(conflict_statement(found)))
    assert len(statements) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"source": SourceRef(label="pylock.toml", kind="registry")},
        {"source": SourceRef(label="pylock.toml", kind="lock-file", location="a")},
        {"source": SourceRef(label="pylock.toml", kind="lock-file", container="c")},
        {"asserter": "other-party"},
        {"basis": "detected"},
        {"method": "parsed"},
        {"technique": "license-name"},
        {"tool": "t==1"},
        {"ref": "urn:x"},
        {"value_type": "specifier"},
        {"note": "n"},
        {"rule": "variant-default"},
        {"eligibility_rule": "not-comparable"},
        {"package": "p"},
        {"agrees": (Agreeing(source="s"),)},
        {"reason": "near-miss"},
        {"fragment": "b.json"},
    ],
    ids="-".join,
)
def test_a_tie_of_status_slot_value_and_label_is_broken_by_any_other_key(
    change: dict[str, Any],
) -> None:
    """Project rule: a pick from an unordered collection has a stable
    tie-break. Two candidates that differ in one key only have one order."""
    other = changed(_LOCK, **change)
    assert other != _LOCK
    one = dataclasses.replace(VERSION, candidates=(_PIN, _LOCK, other))
    turned = dataclasses.replace(VERSION, candidates=(other, _PIN, _LOCK))
    assert ordered_conflict(one) == ordered_conflict(turned)


@pytest.mark.parametrize("record", [PAGE, VERSION], ids=["licence", "version"])
def test_an_ordered_record_breaks_no_rule_and_comes_back(
    record: ConflictRecord,
) -> None:
    turned = dataclasses.replace(
        record,
        candidates=record.candidates[::-1],
        grades=tuple(
            Grade((1 - g.pair[0], 1 - g.pair[1]), g.grade) for g in record.grades
        ),
    )
    found = ordered_conflict(turned)
    assert not conflict_problems(found)
    parsed = parse_conflict_statement(conflict_statement(found))
    assert parsed.usable_record == dataclasses.replace(
        found, schema=v.CONFLICT_SCHEMA, kind=v.CONFLICT_KIND
    )
    assert found.candidates[0].status != "passed-over"


def test_candidates_written_alike_are_reported_in_either_order() -> None:
    """A display control is written as its escape: two candidates that
    differ only in it and its own six characters of escape are one to a
    reader. No order is promised for them; the checks report the record,
    whichever comes first."""
    piped = changed(_LOCK, note=chr(0x202E))
    slashed = changed(_LOCK, note=chr(92) + "u202e")
    assert piped != slashed
    for pair in ((piped, slashed), (slashed, piped)):
        record = dataclasses.replace(VERSION, candidates=(_PIN, *pair))
        found = ordered_conflict(record)
        assert found.candidates == record.candidates  # the order given
        codes = [(item.code, item.place) for item in conflict_problems(found)]
        assert codes == [("candidate-repeated", "candidate[2]")]
        parsed = parse_conflict_statement(conflict_statement(found))
        assert parsed.usable_record is None


def test_a_location_of_one_key_as_a_tuple_is_written_apart_from_a_string() -> None:
    """``("k",)`` is written as a list, ``"k"`` as a string: two written
    forms, so the tie is broken and nothing repeats (the tuple of one key
    is a problem of its own)."""
    text = SourceRef(label="pylock.toml", kind="lock-file", location="k")
    listed = dataclasses.replace(text, location=("k",))
    one = changed(_LOCK, source=text)
    other = changed(_LOCK, source=listed)
    record = dataclasses.replace(VERSION, candidates=(_PIN, one, other))
    turned = dataclasses.replace(VERSION, candidates=(_PIN, other, one))
    assert ordered_conflict(record) == ordered_conflict(turned)
    codes = [item.code for item in conflict_problems(record)]
    assert codes == ["location-not-several"]
