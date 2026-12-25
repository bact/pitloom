# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for a field that holds a list (steps 8 and 9, question 11, ruled
2026-12-24, A), or the two relations of one base model: its candidates may
be ``coexisting``, with ``no-rule`` where each stands, and a rule that chose
where one was passed over. The check
(:mod:`pitloom.core.claim._check_conflict`) and the generated schema
(:mod:`scripts.claim_schemas.list_field`) are held to one answer.

See also: test_check_conflict.py (every other rule of a record),
tests/core/test_base_model_conflict.py (the records made).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import itertools
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.base_models import BASE_MODEL_FIELD, BASE_MODEL_RELATION_FIELD
from pitloom.core.claim.conflict import (
    LIST_FIELDS,
    conflict_statement,
    parse_conflict_statement,
)
from tests._candidates import candidate, changed
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it loads a script by its path

_FIELD = BASE_MODEL_FIELD


def _record(*statuses: Any, rule: str | None, field: str = _FIELD) -> cm.ConflictRecord:
    """A record of *field* with one candidate of each of *statuses*."""
    return cm.ConflictRecord(
        field=field,
        candidates=tuple(
            candidate(
                field,
                status,
                value=f"org/{index}",
                slot=None if status == cm.PASSED_OVER else field,
                asserter=cm.ORIGINATOR,
                basis=cm.DECLARED,
                source=cm.SourceRef(label="README.md", kind=cm.KIND_CARD),
            )
            for index, status in enumerate(statuses)
        ),
        rules=() if rule is None else ((field, rule),),
    )


_BOTH = (cm.COEXISTING, cm.COEXISTING)
_ONE_PASSED = (*_BOTH, cm.PASSED_OVER)
_WRONG_RULE = ("coexisting-rule-wrong", "rule")
#: Each record breaks one rule; the good twin is in the grid below.
BAD_LIST_RECORDS: dict[str, tuple[cm.ConflictRecord, tuple[tuple[str, str], ...]]] = {
    "all-stand-by-a-rule": (_record(*_BOTH, rule="source-order"), (_WRONG_RULE,)),
    "all-stand-unsaid": (_record(*_BOTH, rule=None), (_WRONG_RULE,)),
    "passed-by-no-rule": (_record(*_ONE_PASSED, rule="no-rule"), (_WRONG_RULE,)),
    "passed-unsaid": (_record(*_ONE_PASSED, rule=None), (_WRONG_RULE,)),
    "beside-selected": (
        _record(cm.COEXISTING, cm.SELECTED, cm.PASSED_OVER, rule="source-order"),
        (("coexisting-with-selected", "candidate"),),
    ),
    "another-field": (
        _record(*_BOTH, rule="no-rule", field="version"),
        (
            ("coexisting-wrong-slot", "candidate[0].slot"),
            ("coexisting-wrong-slot", "candidate[1].slot"),
        ),
    ),
}


def _found(record: cm.ConflictRecord) -> tuple[tuple[str, str], ...]:
    return tuple((one.code, one.place) for one in cm.conflict_problems(record))


@pytest.mark.parametrize(
    ("record", "expected"), BAD_LIST_RECORDS.values(), ids=BAD_LIST_RECORDS
)
def test_a_bad_record_of_a_list_breaks_its_one_rule(
    record: cm.ConflictRecord, expected: tuple[tuple[str, str], ...]
) -> None:
    assert _found(record) == expected
    assert not cs.meets(cs.CONFLICT, conflict_statement(record))


def test_a_rule_of_another_slot_is_not_the_list_s() -> None:
    record = replace(
        _record(*_ONE_PASSED, rule=None),
        rules=(("version", cm.RULE_SOURCE_ORDER),),
    )
    assert _WRONG_RULE in _found(record)
    assert not cs.meets(cs.CONFLICT, conflict_statement(record))


def test_the_fields_that_hold_a_list() -> None:
    assert LIST_FIELDS == (BASE_MODEL_FIELD, BASE_MODEL_RELATION_FIELD)


def test_the_slot_of_a_list_is_its_own_field_only() -> None:
    """``coexisting`` in the licence's slot of a base model, and in a base
    model's slot of a licence, are both refused."""
    good = _record(*_BOTH, rule="no-rule")
    assert not _found(good)
    for slot, codes in (
        (cm.LICENSE_DECLARED_SLOT, {"slot-not-of-field"}),
        ("version", {"slot-not-of-field", "coexisting-wrong-slot"}),
        (None, {"slot-missing", "coexisting-wrong-slot"}),
    ):
        first = changed(good.candidates[0], slot=slot)
        moved = replace(good, candidates=(first, good.candidates[1]))
        assert set(_found(moved)) == {(code, "candidate[0].slot") for code in codes}
    licence = _record(*_BOTH, rule=None, field=cm.LICENSE_FIELD)
    licence = replace(
        licence, candidates=tuple(changed(c, slot=_FIELD) for c in licence.candidates)
    )
    assert ("coexisting-wrong-slot", "candidate[0].slot") in _found(licence)


_RULES = (None, cm.RULE_NO_RULE, cm.RULE_SOURCE_ORDER, cm.RULE_BASIS_ORDER)


@pytest.mark.parametrize("field", [*LIST_FIELDS, "version"])
def test_the_schema_says_what_the_check_says(field: str) -> None:
    """Every two and three statuses with each rule: one answer, and which
    are good is what is ruled."""
    good: set[tuple[tuple[str, ...], str | None]] = set()
    for size in (2, 3):
        for statuses in itertools.product(cm.CANDIDATE_STATUSES, repeat=size):
            for rule in _RULES:
                record = _record(*statuses, rule=rule, field=field)
                statement = conflict_statement(record)
                fine = not cm.conflict_problems(record)
                assert cs.meets(cs.CONFLICT, statement) == fine, (statuses, rule)
                usable = parse_conflict_statement(statement).usable_record
                assert (usable is not None) == fine
                if fine and cm.COEXISTING in statuses:
                    good.add((tuple(sorted(statuses)), rule))
    all_stand = {((cm.COEXISTING,) * size, cm.RULE_NO_RULE) for size in (2, 3)}
    chosen = {
        (tuple(sorted(statuses)), rule)
        for statuses in (
            (cm.COEXISTING, cm.PASSED_OVER),
            (cm.COEXISTING, cm.PASSED_OVER, cm.PASSED_OVER),
            _ONE_PASSED,
        )
        for rule in (cm.RULE_SOURCE_ORDER, cm.RULE_BASIS_ORDER)
    }
    assert good == (all_stand | chosen if field in LIST_FIELDS else set())


def test_a_later_word_is_no_fault_of_the_schema() -> None:
    """A rule registered later may choose, or say that none did; a status
    registered later may be why a rule is named."""
    for statuses in (_BOTH, _ONE_PASSED):
        assert cs.meets(
            cs.CONFLICT, conflict_statement(_record(*statuses, rule=cs.LATER))
        )
    for rule in (cm.RULE_NO_RULE, cm.RULE_SOURCE_ORDER):
        later = _record(*_BOTH, cs.LATER, rule=rule)
        assert cs.meets(cs.CONFLICT, conflict_statement(later))


class _Counted(tuple[Any, ...]):
    """A tuple that counts how often it is read from its start."""

    reads = 0

    def __iter__(self) -> Iterator[Any]:
        type(self).reads += 1
        return super().__iter__()


@pytest.mark.parametrize("fragment", [None, "f.json"])
def test_the_candidates_are_read_as_often_however_many(fragment: str | None) -> None:
    """Not once for each: a merge of many took a time that grew with the
    square of their number."""
    reads = []
    for size in (2, 40):
        record = _record(*[cm.COEXISTING] * size, rule="no-rule")
        last = replace(record.candidates[-1], fragment=fragment)
        held = _Counted((*record.candidates[:-1], last))
        _Counted.reads = 0
        assert not cm.conflict_problems(replace(record, candidates=held))
        reads.append(_Counted.reads)
    assert reads[0] == reads[1] > 0
