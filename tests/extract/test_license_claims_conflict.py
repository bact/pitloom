# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The statements of one element and their conclusion as claim-model
records: the concluded claim, the conflict record (candidates, statuses,
grades, the rule of each slot, why nothing is concluded) and the blocked
case.

See also: test_license_claims.py (one statement), test_license_conclude.py.
"""

from __future__ import annotations

from dataclasses import replace
from itertools import permutations
from typing import Any

import pytest

from pitloom.core.claim import (
    COEXISTING,
    COMPATIBLE,
    CONCLUDED_LICENSE_SLOT,
    CONCLUSION_NARROWED,
    CONCLUSION_SOLE_STATEMENT,
    CONCLUSION_STATED_TIE,
    CONCLUSION_STATEMENTS_AGREE,
    CONCLUSION_VARIANT_DEFAULT,
    DECLARED,
    DECLARED_LICENSE_SLOT,
    DETECTED,
    ELIGIBILITY_NOT_COMPARABLE,
    INCOMPATIBLE,
    INFERRED,
    KIND_MANIFEST,
    KIND_PACKAGE_FILE,
    MATCHED,
    NO_CLAIM_NAMES_NO_LICENSE,
    NO_CLAIM_NEAR_MISS,
    NO_CLAIM_SEVERAL_TEXTS,
    NO_CLAIM_TIE_UNBROKEN,
    NO_CONCLUSION_DIFFERS,
    NO_CONCLUSION_RELATION_UNKNOWN,
    NO_CONCLUSION_STATEMENT_BLOCKS,
    ORIGINATOR,
    OUTCOME_INCONCLUSIVE,
    PASSED_OVER,
    SBOM_TOOL,
    SELECTED,
    SYNTHESIZED,
    TECHNIQUE_LICENSE_TEXT,
    ConflictGrade,
    ConflictRecord,
    Grade,
    SourceRef,
    conflict_problems,
)
from pitloom.core.internal_error import InternalError
from pitloom.extract import _license_statement as typed
from pitloom.extract._license_claims import (
    ClaimRecords,
    Unmapped,
)
from pitloom.extract._license_claims_conflict import conclusion_claims
from pitloom.extract._license_conclude import Conclusion, conclude
from pitloom.extract._license_statement import LicenseStatement, StatementSource
from tests.extract.license_statement_rows import BSD3_TEXT, read_rows, stated

TOOL = "licenseid==test"
PYPROJECT = SourceRef(
    label="pyproject.toml", kind=KIND_MANIFEST, location="project.license"
)


def made(
    outcome: typed.Outcome, path: str = "LICENSE", **fields: Any
) -> LicenseStatement:
    """A matched statement of the file *path* with *outcome*, made up."""
    found = LicenseStatement(path, typed.MATCHED, outcome, path=path)
    return replace(found, **fields)


NEAR = made(typed.NEAR_MISS, candidates=("Apache-2.0",))
TIE = made(typed.TIE, "COPYING", candidates=("JSON", "MIT"))


def _value(text: str, label: str) -> LicenseStatement:
    """The statement of the value *text* of the field *label*."""
    found = typed.read_statement(text, StatementSource(label))
    if found is None:
        raise AssertionError("no statement")
    return found


UNREAD_NAME = _value("Public Domain", "License")
BSD_FAMILY = _value("BSD License", "License")


def records(*statements: LicenseStatement, **kwargs: Any) -> ClaimRecords:
    """The records of *statements* and of their conclusion, *kwargs* passed
    on, the tool fixed."""
    return conclusion_claims(statements, conclude(statements), tool=TOOL, **kwargs)


def facets(record: ConflictRecord, names: str) -> list[tuple[Any, ...]]:
    """The facets *names* of each candidate: its own, else its claim's."""
    return [
        tuple(getattr(c if hasattr(c, n) else c.claim, n) for n in names.split())
        for c in record.candidates
    ]


def test_a_flask_like_licence_file_and_its_manifest_conclude_with_no_record(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = StatementSource("LICENSE.txt", "LICENSE.txt")
    text = read_rows(monkeypatch, BSD3_TEXT, source=source)
    file_source = SourceRef(label="LICENSE.txt", kind=KIND_PACKAGE_FILE)
    found = records(
        stated("BSD-3-Clause"),
        text,
        sources=(PYPROJECT, file_source),
        element="SPDXRef-flask",
    )
    manifest, matched, concluded = found.claims
    assert (manifest.source, manifest.method) == (PYPROJECT, None)
    assert (matched.source, matched.method) == (file_source, MATCHED)
    assert (matched.technique, matched.tool) == (TECHNIQUE_LICENSE_TEXT, TOOL)
    assert (concluded.value, concluded.rule) == (
        "BSD-3-Clause",
        CONCLUSION_STATEMENTS_AGREE,
    )
    assert (concluded.asserter, concluded.method, concluded.basis) == (
        SBOM_TOOL,
        SYNTHESIZED,
        INFERRED,
    )
    assert (concluded.source, concluded.element) == (None, "SPDXRef-flask")
    assert (found.outcomes, found.conflict, found.unmapped) == ((), None, ())


def test_one_statement_concludes_by_sole_statement() -> None:
    found = records(stated("MIT"))
    assert found.claims[-1].rule == CONCLUSION_SOLE_STATEMENT
    assert found.conflict is None


def test_sources_must_be_one_per_statement() -> None:
    with pytest.raises(InternalError, match="one source per statement"):
        conclusion_claims([stated("MIT")], conclude([stated("MIT")]), sources=())


def test_statements_that_differ_are_coexisting_and_graded() -> None:
    found = records(stated("MIT"), stated("BSD-3-Clause"), element="e")
    record = found.conflict
    assert record is not None
    assert facets(record, "value status slot") == [
        ("BSD-3-Clause", COEXISTING, DECLARED_LICENSE_SLOT),
        ("MIT", COEXISTING, DECLARED_LICENSE_SLOT),
    ]
    assert record.grades == (Grade((0, 1), COMPATIBLE),)
    assert (record.rules, record.element) == ((), "e")
    assert record.no_conclusion == NO_CONCLUSION_DIFFERS
    assert all(u.what == "source-kind" for u in found.unmapped)
    assert len(found.claims) == 2


def test_a_candidate_is_its_claim_whole() -> None:
    """The claim the statement makes, with the form written, what changed it
    and what the change resolved."""
    found = records(
        stated("GPLv2"), stated("MIT"), sources=(PYPROJECT, PYPROJECT), element="e"
    )
    assert found.conflict is not None
    assert found.conflict.element == "e"
    first = found.conflict.candidates[0].claim
    assert (first.asserter, first.basis, first.method) == (ORIGINATOR, DECLARED, None)
    assert (first.source, first.technique) == (PYPROJECT, None)
    assert first.change is not None
    assert (first.change.written, first.change.tool) == ("GPLv2", TOOL)
    assert first.resolutions
    assert first == replace(found.claims[0], element=None)
    assert found.unmapped == ()


@pytest.mark.parametrize(
    ("left", "right", "grade"),
    [
        ("GPL-2.0-only", "GPL-2.0-or-later", INCOMPATIBLE),
        ("GPL-2.0-only", "LGPL-3.0-only", COMPATIBLE),
        ("NONE", "MIT", INCOMPATIBLE),
        ("MIT", "NONE", INCOMPATIBLE),
    ],
    ids=["variants-spelt", "family", "none-left", "none-right"],
)
def test_the_grade_of_two_declared_licences(
    left: str, right: str, grade: ConflictGrade
) -> None:
    record = records(stated(left), stated(right)).conflict
    assert record is not None
    assert record.grades == (Grade((0, 1), grade),)


@pytest.mark.parametrize("side", [0, 1], ids=["left", "right"])
def test_a_variant_one_side_does_not_spell_out_is_compatible(side: int) -> None:
    pair = [stated("GPL-2.0-only"), stated("GPL-2.0-or-later")]
    pair[side] = replace(pair[side], variant_stated=None)
    found = conclusion_claims(pair, conclude(pair), tool=TOOL)
    assert found.conflict is not None
    assert found.conflict.grades == (Grade((0, 1), COMPATIBLE),)


def test_an_unknown_relation_is_not_graded() -> None:
    record = records(stated("LicenseRef-a"), stated("MIT")).conflict
    assert record is not None
    assert record.grades == ()
    assert record.no_conclusion == NO_CONCLUSION_RELATION_UNKNOWN


def test_a_value_that_names_no_licence_is_passed_over_as_not_comparable() -> None:
    found = records(UNREAD_NAME, stated("BSD-3-Clause"), element="e")
    record = found.conflict
    assert record is not None
    assert facets(record, "value status slot eligibility_rule reason note") == [
        ("BSD-3-Clause", SELECTED, CONCLUDED_LICENSE_SLOT, None, None, None),
        ("BSD-3-Clause", COEXISTING, DECLARED_LICENSE_SLOT, None, None, None),
        ("Public Domain", PASSED_OVER, None, ELIGIBILITY_NOT_COMPARABLE, None, None),
    ]
    # The rule is the candidate's, not a slot's.
    assert record.rules == ((CONCLUDED_LICENSE_SLOT, CONCLUSION_SOLE_STATEMENT),)
    assert (record.grades, record.no_conclusion) == ((), None)
    assert [(o.outcome, o.reason) for o in found.outcomes] == [
        (OUTCOME_INCONCLUSIVE, NO_CLAIM_NAMES_NO_LICENSE)
    ]


def test_a_family_beside_its_member_is_a_claim_and_no_conflict() -> None:
    """The family is declared as stated, the member concluded as
    ``narrowed``: nothing is passed over, so there is no record."""
    found = records(BSD_FAMILY, stated("BSD-3-Clause"))
    assert found.conflict is None
    assert found.outcomes == ()
    assert [(c.value, c.asserter, c.rule) for c in found.claims] == [
        ("BSD License", ORIGINATOR, None),
        ("BSD-3-Clause", ORIGINATOR, None),
        ("BSD-3-Clause", SBOM_TOOL, CONCLUSION_NARROWED),
    ]


def test_a_licence_outside_the_family_is_a_conflict() -> None:
    record = records(BSD_FAMILY, stated("MIT")).conflict
    assert record is not None
    assert facets(record, "value status eligibility_rule") == [
        ("BSD License", COEXISTING, None),
        ("MIT", COEXISTING, None),
    ]
    assert record.grades == (Grade((0, 1), COMPATIBLE),)
    assert record.no_conclusion == NO_CONCLUSION_DIFFERS


def test_a_value_left_out_alone_makes_no_record() -> None:
    found = records(UNREAD_NAME)
    assert (found.claims, found.conflict) == ((), None)
    assert found.outcomes[0].reason == NO_CLAIM_NAMES_NO_LICENSE


def test_a_value_left_out_with_no_text_kept_is_reported() -> None:
    long_value = LicenseStatement("project.license.text", typed.MATCHED, typed.NO_MATCH)
    statements = [long_value, stated("MIT")]
    found = conclusion_claims(statements, conclude(statements), tool=TOOL)
    assert found.conflict is None
    assert (
        Unmapped("left-out-text", typed.NO_MATCH, "project.license.text")
        in found.unmapped
    )


@pytest.mark.parametrize(
    ("statement", "left_out"),
    [
        (made(typed.NO_MATCH, "README", label="License"), ("License",)),
        (_value("Public Domain", "Other"), ("License",)),
    ],
    ids=["a-file-of-the-label", "label-not-left-out"],
)
def test_only_a_value_named_left_out_is_passed_over(
    statement: LicenseStatement, left_out: tuple[str, ...]
) -> None:
    statements = [statement, stated("MIT")]
    conclusion = replace(conclude(statements), left_out=left_out)
    found = conclusion_claims(statements, conclusion, tool=TOOL)
    assert found.conflict is None


def test_a_statement_that_blocks_is_its_named_licences_passed_over() -> None:
    found = records(stated("MIT"), NEAR, TIE)
    record = found.conflict
    assert record is not None
    assert facets(record, "value status slot eligibility_rule reason note") == [
        ("MIT", COEXISTING, DECLARED_LICENSE_SLOT, None, None, None),
        ("Apache-2.0", PASSED_OVER, None, None, NO_CLAIM_NEAR_MISS, None),
    ]
    passed = record.candidates[1]
    # The file declared nothing: the licence it is near is Pitloom's reading.
    assert (passed.claim.asserter, passed.claim.basis) == (SBOM_TOOL, DETECTED)
    assert (passed.claim.method, passed.claim.technique, passed.claim.tool) == (
        MATCHED,
        TECHNIQUE_LICENSE_TEXT,
        TOOL,
    )
    assert passed.claim.source == SourceRef(label="LICENSE", kind=KIND_PACKAGE_FILE)
    assert (record.no_conclusion, record.grades, record.rules) == (
        NO_CONCLUSION_STATEMENT_BLOCKS,
        (),
        (),
    )
    assert [o.reason for o in found.outcomes] == [
        NO_CLAIM_NEAR_MISS,
        NO_CLAIM_TIE_UNBROKEN,
    ]
    assert len(found.claims) == 1


def test_a_tie_nothing_breaks_lists_every_licence_it_names() -> None:
    record = records(TIE).conflict
    assert record is not None
    assert facets(record, "value status reason note") == [
        ("JSON", PASSED_OVER, NO_CLAIM_TIE_UNBROKEN, None),
        ("MIT", PASSED_OVER, NO_CLAIM_TIE_UNBROKEN, None),
    ]
    assert record.no_conclusion == NO_CLAIM_TIE_UNBROKEN


def test_several_texts_beside_a_value_list_both() -> None:
    several = made(typed.SEVERAL_TEXTS, candidates=("Apache-2.0", "MIT"))
    record = records(stated("MIT"), several).conflict
    assert record is not None
    assert facets(record, "status reason note") == [
        (COEXISTING, None, None),
        (PASSED_OVER, NO_CLAIM_SEVERAL_TEXTS, None),
        (PASSED_OVER, NO_CLAIM_SEVERAL_TEXTS, None),
    ]


@pytest.mark.parametrize(
    "statements",
    [[NEAR], [stated("MIT"), made(typed.ID, expression="MIT")]],
    ids=["one-candidate", "concluded-nothing-passed"],
)
def test_no_record_for_one_candidate_or_a_plain_conclusion(
    statements: list[LicenseStatement],
) -> None:
    assert records(*statements).conflict is None


def test_a_tie_a_stated_id_settles_lists_the_tied_licence_that_lost() -> None:
    """The file's own reading names both and declares neither; the one the
    stated id settles on is concluded, so only the other is passed over
    (ruled 2026-12-08)."""
    found = records(stated("MIT"), TIE, UNREAD_NAME)
    record = found.conflict
    assert record is not None
    assert facets(record, "value status eligibility_rule reason") == [
        ("MIT", SELECTED, None, None),
        ("MIT", COEXISTING, None, None),
        ("JSON", PASSED_OVER, None, NO_CLAIM_TIE_UNBROKEN),
        ("Public Domain", PASSED_OVER, ELIGIBILITY_NOT_COMPARABLE, None),
    ]
    assert record.rules == ((CONCLUDED_LICENSE_SLOT, CONCLUSION_STATED_TIE),)
    assert record.no_conclusion is None


def test_a_near_miss_beside_a_concluded_licence_is_passed_over() -> None:
    """A bare ``GPL-2.0`` concludes ``GPL-2.0-only`` by ``variant-default``;
    the licence file's near miss of ``GPL-2.0-or-later`` is still listed,
    passed over with its reason (ruled 2026-12-08)."""
    near = made(typed.NEAR_MISS, candidates=("GPL-2.0-or-later",))
    file_source = SourceRef(label="LICENSE", kind=KIND_PACKAGE_FILE)
    found = records(stated("GPL-2.0"), near, sources=(PYPROJECT, file_source))
    record = found.conflict
    assert record is not None
    assert facets(record, "value status slot asserter basis method reason") == [
        ("GPL-2.0-only", SELECTED, CONCLUDED_LICENSE_SLOT, SBOM_TOOL, INFERRED)
        + (SYNTHESIZED, None),
        ("GPL-2.0", COEXISTING, DECLARED_LICENSE_SLOT, ORIGINATOR, DECLARED)
        + (None, None),
        ("GPL-2.0-or-later", PASSED_OVER, None, SBOM_TOOL, DETECTED)
        + (MATCHED, NO_CLAIM_NEAR_MISS),
    ]
    assert record.rules == ((CONCLUDED_LICENSE_SLOT, CONCLUSION_VARIANT_DEFAULT),)
    assert (record.grades, record.no_conclusion) == ((), None)
    assert found.claims[-1].value == "GPL-2.0-only"
    # The concluded candidate is the concluded claim, its rule with it.
    assert found.claims[-1].rule == CONCLUSION_VARIANT_DEFAULT
    assert record.candidates[0].claim == found.claims[-1]
    assert not conflict_problems(record)
    assert [o.reason for o in found.outcomes] == [NO_CLAIM_NEAR_MISS]
    assert found.unmapped == ()


def test_a_rule_with_no_constant_is_reported_and_not_written() -> None:
    statements = [UNREAD_NAME, stated("MIT")]
    conclusion = Conclusion("MIT", "made-up", left_out=("License",))
    found = conclusion_claims(statements, conclusion, tool=TOOL)
    assert found.claims[-1].rule is None
    assert Unmapped("rule", "made-up") in found.unmapped
    assert found.conflict is not None
    # Made for the candidate passed over, with no rule of a slot.
    assert found.conflict.rules == ()
    assert found.conflict.candidates[-1].eligibility_rule == ELIGIBILITY_NOT_COMPARABLE


def test_nothing_concluded_with_no_reason_writes_none() -> None:
    statements = [stated("MIT"), stated("BSD-3-Clause")]
    found = conclusion_claims(
        statements, Conclusion(None), sources=(PYPROJECT, PYPROJECT), tool=TOOL
    )
    assert found.conflict is not None
    assert found.conflict.no_conclusion is None
    assert found.unmapped == ()


def test_the_conflict_record_has_one_order_and_the_claims_the_statements() -> None:
    """The grades name the places of the ordered candidates."""
    given = [stated("MIT"), stated("GPL-2.0-only"), stated("GPL-2.0-or-later"), TIE]
    found = [records(*order) for order in permutations(given)]
    assert all(f.conflict == found[0].conflict for f in found)
    record = found[0].conflict
    assert record is not None
    assert [c.claim.value for c in record.candidates] == [
        *("GPL-2.0-only", "GPL-2.0-or-later", "MIT", "JSON", "MIT")
    ]
    assert Grade((0, 1), INCOMPATIBLE) in record.grades
    assert [c.value for c in found[0].claims] == [s.expression for s in given[:3]]
    assert [c.value for c in found[-1].claims] == [
        "GPL-2.0-or-later",
        "GPL-2.0-only",
        "MIT",
    ]


@pytest.mark.parametrize(
    ("expression", "named", "passed"),
    [
        ("MIT OR Apache-2.0", ("JSON", "MIT"), ["JSON"]),
        ("GPL-2.0", ("GPL-2.0", "MIT"), ["MIT"]),
        ("GPL-2.0-only", ("GPL-2.0-only", "GPL-2.0-or-later"), ["GPL-2.0-or-later"]),
    ],
    ids=["term", "bare-id", "other-variant"],
)
def test_a_licence_the_concluded_one_holds_is_not_passed_over(
    expression: str, named: tuple[str, ...], passed: list[str]
) -> None:
    tie = made(typed.TIE, "COPYING", candidates=named)
    record = records(stated(expression), tie).conflict
    assert record is not None
    assert [
        c.claim.value for c in record.candidates if c.status == PASSED_OVER
    ] == passed


def test_each_statement_that_blocks_has_its_licences_passed_over() -> None:
    """Two block: neither's licences are lost, whichever is read first."""
    near = made(typed.NEAR_MISS, "NOTICE", candidates=("Apache-2.0",))
    tie = made(typed.TIE, "COPYING", candidates=("ISC", "JSON"))
    found = [records(*o).conflict for o in permutations([stated("MIT"), near, tie])]
    assert all(record == found[0] for record in found)
    assert found[0] is not None
    assert {c.claim.value for c in found[0].candidates if c.status == PASSED_OVER} == {
        *("Apache-2.0", "ISC", "JSON")
    }


def test_a_family_left_out_is_declared_and_not_passed_over() -> None:
    found = records(BSD_FAMILY, stated("BSD-3-Clause OR MIT"))
    assert found.conflict is None
    assert [c.value for c in found.claims] == [
        *("BSD License", "BSD-3-Clause OR MIT", "BSD-3-Clause OR MIT")
    ]


def test_a_statement_that_names_nothing_is_no_candidate_when_none_concluded() -> None:
    not_read = made(typed.NOT_READ)
    found = records(stated("MIT"), stated("BSD-3-Clause"), not_read)
    assert found.conflict is not None
    assert [c.claim.value for c in found.conflict.candidates] == ["BSD-3-Clause", "MIT"]
    assert Unmapped("outcome", typed.NOT_READ, "LICENSE") in found.unmapped
