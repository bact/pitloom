# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for a declared licence that a rule chose over another (step 8
Q14, ruled 2026-12-21, B): ``selected`` in ``declared_license`` when the
record names the rule of that slot. The check
(:mod:`pitloom.core.claim._check_conflict`) and the generated schema
(:mod:`scripts.claim_schemas.records`) are held to one answer.

See also: test_check_conflict.py (every other rule of a record),
tests/extract/project/test_conflict_records_license.py (the records made).
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.conflict import conflict_statement, parse_conflict_statement
from tests._candidates import candidate, changed
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it loads a script by its path

_DECL, _CONC = cm.DECLARED_LICENSE_SLOT, cm.CONCLUDED_LICENSE_SLOT
_BY_ORDER = (_DECL, cm.RULE_SOURCE_ORDER)

_KEPT = candidate(
    cm.LICENSE_FIELD,
    cm.SELECTED,
    value="MIT",
    slot=_DECL,
    asserter=cm.ORIGINATOR,
    basis=cm.DECLARED,
    source=cm.SourceRef(label="setup.py", kind=cm.KIND_MANIFEST),
)
_PASSED = changed(
    _KEPT,
    value="Apache-2.0",
    status=cm.PASSED_OVER,
    slot=None,
    source=cm.SourceRef(label="setup.cfg", kind=cm.KIND_MANIFEST),
)
_BESIDE = changed(_PASSED, status=cm.COEXISTING, slot=_DECL)
_CONCLUDED = changed(
    _KEPT,
    slot=_CONC,
    asserter=cm.SBOM_AUTHOR,
    source=cm.SourceRef(label="pyproject.toml", kind=cm.KIND_CONFIG),
)
_RECORD = cm.ConflictRecord(
    field=cm.LICENSE_FIELD, candidates=(_KEPT, _PASSED), rules=(_BY_ORDER,)
)
_NOT_RULED = (("selected-in-declared-slot", "candidate[0].slot"),)
_BOTH_ENDS = (("no-conclusion-with-selected", "no_conclusion"),)


@pytest.mark.parametrize(
    ("record", "expected"),
    [
        (_RECORD, ()),
        (replace(_RECORD, rules=()), _NOT_RULED),
        # no-rule says that no rule chose.
        (replace(_RECORD, rules=((_DECL, cm.RULE_NO_RULE),)), _NOT_RULED),
        # The rule of the other slot chose nothing here.
        (replace(_RECORD, rules=((_CONC, cm.RULE_SOURCE_ORDER),)), _NOT_RULED),
        # A licence kept as the declared one is no conclusion ...
        (replace(_RECORD, no_conclusion=cm.NO_CONCLUSION_DIFFERS), ()),
        # ... one selected in the concluded slot is, also beside it.
        (replace(_RECORD, candidates=(_KEPT, _PASSED, _CONCLUDED)), ()),
        (
            replace(
                _RECORD,
                candidates=(_KEPT, _PASSED, _CONCLUDED),
                no_conclusion=cm.NO_CONCLUSION_DIFFERS,
            ),
            _BOTH_ENDS,
        ),
        (
            replace(_RECORD, candidates=(_KEPT, changed(_KEPT, value="0BSD"))),
            (("selected-repeated", "candidate[1].slot"),),
        ),
        # No rule chose: the licences stand side by side, as before.
        (
            replace(
                _RECORD,
                candidates=(changed(_KEPT, status=cm.COEXISTING), _BESIDE),
                rules=(),
            ),
            (),
        ),
        # Not checked: the mirror of the rule, and the two side by side.
        (
            replace(
                _RECORD, candidates=(changed(_KEPT, status=cm.COEXISTING), _BESIDE)
            ),
            (),
        ),
        (
            replace(
                _RECORD, candidates=(_KEPT, _PASSED, changed(_BESIDE, value="ISC"))
            ),
            (),
        ),
        (
            replace(
                _RECORD,
                candidates=(_KEPT, _PASSED, _CONCLUDED),
                rules=(_BY_ORDER, (_CONC, cm.RULE_SOURCE_ORDER)),
            ),
            (),
        ),
        (
            cm.ConflictRecord(
                field="version",
                candidates=(
                    changed(_KEPT, field="version", slot="version"),
                    changed(_PASSED, field="version"),
                ),
                rules=(("version", cm.RULE_SOURCE_ORDER),),
                no_conclusion=cm.NO_CONCLUSION_DIFFERS,
            ),
            _BOTH_ENDS,
        ),
    ],
    ids=[
        "ruled",
        "no-rule-named",
        "rule-is-no-rule",
        "rule-of-other-slot",
        "nothing-concluded",
        "one-in-each-slot",
        "concluded-and-not",
        "two-in-the-slot",
        "coexisting",
        "coexisting-with-a-rule",
        "coexisting-beside-selected",
        "a-rule-for-each-slot",
        "version-and-not-concluded",
    ],
)
def test_a_declared_licence_is_selected_only_by_a_rule(
    record: cm.ConflictRecord, expected: tuple[tuple[str, str], ...]
) -> None:
    found = tuple((p.code, p.place) for p in cm.conflict_problems(record))
    assert found == expected
    statement = conflict_statement(record)
    assert cs.meets(cs.CONFLICT, statement) is not bool(expected)
    parsed = parse_conflict_statement(statement)
    assert (parsed.usable_record is None) is bool(expected)


def test_the_ruled_record_as_written() -> None:
    """The example of the ruling, as ``conflict/2`` will hold it."""
    statement = conflict_statement(_RECORD)
    assert statement["rule"] == {"declared_license": "source-order"}
    candidates = statement["candidate"]
    assert isinstance(candidates, list)
    assert [(c["value"], c["status"], c.get("slot")) for c in candidates] == [
        ("MIT", "selected", "declared_license"),
        ("Apache-2.0", "passed-over", None),
    ]
