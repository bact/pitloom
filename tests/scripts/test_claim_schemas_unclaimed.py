# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for a candidate of a conflict record that nobody is known to state
(a value alone, or one with its fragment as the source): the check
(:func:`pitloom.core.claim.conflict_problems`) and the generated schema say
the same of it, in a record a merge makes and in any other.

See also: ``test_claim_schemas_records.py`` and
``tests/core/claim/test_check_conflict.py``.
"""

from __future__ import annotations

from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.conflict import conflict_statement, parse_conflict_statement
from tests._candidates import candidate, changed
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it loads a script by its path

_FROM_B = cm.SourceRef(label="b.json", kind=cm.KIND_FRAGMENT)
_CLAIMED: dict[str, Any] = {
    "asserter": cm.ORIGINATOR,
    "basis": cm.DECLARED,
    "source": cm.SourceRef(label="a.toml", kind=cm.KIND_MANIFEST),
}
#: A value alone, as the document merged into states it.
_ALONE = candidate("version", cm.SELECTED, value="1", slot="version")
#: A value of a fragment, which is its source.
_OF_FRAGMENT = candidate(
    "version", cm.PASSED_OVER, value="2", source=_FROM_B, fragment="d/b.json"
)


def _record(*candidates: cm.Candidate) -> cm.ConflictRecord:
    return cm.ConflictRecord(
        field="version",
        candidates=candidates,
        rules=(("version", cm.RULE_SOURCE_ORDER),),
    )


@pytest.mark.parametrize(
    ("record", "codes"),
    [
        (_record(_ALONE, _OF_FRAGMENT), set()),
        (_record(_ALONE, changed(_OF_FRAGMENT, **_CLAIMED)), set()),
        (_record(changed(_ALONE, **_CLAIMED), _OF_FRAGMENT), set()),
        # No candidate names its fragment: no merge made the record.
        (
            _record(_ALONE, changed(_OF_FRAGMENT, fragment=None, **_CLAIMED)),
            {"facet-missing", "source-missing"},
        ),
        # Half a claim is one with a key missing.
        (
            _record(changed(_ALONE, basis=cm.DECLARED), _OF_FRAGMENT),
            {"facet-missing", "source-missing"},
        ),
        (
            _record(changed(_ALONE, asserter=cm.ORIGINATOR), _OF_FRAGMENT),
            {"facet-missing", "source-missing"},
        ),
        (_record(changed(_ALONE, note="n"), _OF_FRAGMENT), {"facet-missing"}),
        # A fragment's value names the fragment as its source, and only it.
        (
            _record(_ALONE, changed(_OF_FRAGMENT, source=None)),
            {"facet-missing", "source-missing"},
        ),
        (
            _record(
                _ALONE,
                changed(
                    _OF_FRAGMENT, source=cm.SourceRef(label="b", kind=cm.KIND_CONFIG)
                ),
            ),
            {"facet-missing"},
        ),
        # The other document's value names no source.
        (_record(changed(_ALONE, source=_FROM_B), _OF_FRAGMENT), {"facet-missing"}),
        (_record(changed(_ALONE, value=None), _OF_FRAGMENT), {"facet-missing"}),
    ],
    ids=[
        "both-unclaimed",
        "own-unclaimed",
        "fragment-unclaimed",
        "no-merge",
        "basis-alone",
        "asserter-alone",
        "note",
        "fragment-no-source",
        "fragment-other-source",
        "own-with-source",
        "no-value",
    ],
)
def test_the_check_and_the_schema_agree_on_a_value_nobody_states(
    record: cm.ConflictRecord, codes: set[str]
) -> None:
    found = {problem.code for problem in cm.conflict_problems(record)}
    assert codes <= found and bool(codes) == bool(found)
    statement = conflict_statement(record)
    assert cs.meets(cs.CONFLICT, statement) == (not codes)
    assert (parse_conflict_statement(statement).usable_record is None) == bool(codes)
