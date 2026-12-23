# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The seam between the licence adapter and the claim model's checks:
every record the adapter makes, for each typed outcome, each conclusion
rule, each reason nothing is concluded, and the blocked and left-out
cases, breaks no rule of :func:`~pitloom.core.claim.claim_problems`,
:func:`~pitloom.core.claim.outcome_problems` or
:func:`~pitloom.core.claim.conflict_problems`, and survives
:func:`~pitloom.core.claim.claim_string` ->
:func:`~pitloom.core.claim.parse_claim_string` -> the checks again.

See also: test_license_claims.py, test_license_claims_conflict.py (what
the adapter makes), tests/core/claim/test_check.py (the rules).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import Any

import pytest

from pitloom.core.claim import (
    CONCLUSION_RULES,
    KIND_MANIFEST,
    ClaimProblem,
    claim_problems,
    claim_string,
    conflict_problems,
    outcome_problems,
    parse_claim_string,
)
from pitloom.extract import _license_conclude as conclude_module
from pitloom.extract import _license_statement as typed
from pitloom.extract._license_claims import (
    ClaimRecords,
    statement_claims,
    statement_source,
)
from pitloom.extract._license_claims_conflict import conclusion_claims
from pitloom.extract._license_conclude import Conclusion, conclude
from pitloom.extract._license_statement import LicenseStatement, StatementSource
from tests.extract.license_statement_rows import stated

TOOL = "licenseid==test"
MANIFEST = replace(statement_source(stated("MIT")), kind=KIND_MANIFEST)


def made(
    outcome: typed.Outcome, path: str = "LICENSE", **fields: Any
) -> LicenseStatement:
    """A matched statement of the file *path* with *outcome*, made up."""
    return replace(LicenseStatement(path, typed.MATCHED, outcome, path=path), **fields)


def _value(text: str, label: str) -> LicenseStatement:
    found = typed.read_statement(text, StatementSource(label))
    if found is None:
        raise AssertionError("no statement")
    return found


UNREAD_NAME = _value("Public Domain", "License")
BSD_FAMILY = _value("BSD License", "License")
NEAR = made(typed.NEAR_MISS, candidates=("Apache-2.0",))
TIE = made(typed.TIE, "COPYING", candidates=("JSON", "MIT"))
SEVERAL = made(typed.SEVERAL_TEXTS, "NOTICE", candidates=("Apache-2.0", "MIT"))

#: One statement per typed outcome the adapter records, and a read value
#: per kind of change step.
STATEMENTS: dict[str, LicenseStatement] = {
    "read-id": stated("MIT"),
    "read-respelled": stated("GPLv2"),
    "read-name": stated("Apache License 2.0"),
    "read-expanded": stated("GPL-2.0+"),
    "read-respelled-expanded": stated("GPLv2+"),
    "read-form": stated("mit"),
    "read-deprecated": stated("GPL-2.0"),
    "read-none": stated("NONE"),
    "matched-id": made(typed.ID, expression="BSD-3-Clause"),
    "notice": made(typed.NOTICE, candidates=("MIT",)),
    "tie": TIE,
    "near-miss": NEAR,
    "several-texts": SEVERAL,
    "no-match": made(typed.NO_MATCH, "README.md"),
    "names-no-licence": UNREAD_NAME,
    "names-a-family": BSD_FAMILY,
}


def _source(statement: LicenseStatement) -> Any:
    """Where *statement* was read: a file by its path, a value from the
    manifest (a value's source kind is the caller's to give)."""
    return MANIFEST if statement.path is None else statement_source(statement)


def _records(
    statements: Sequence[LicenseStatement], conclusion: Conclusion | None = None
) -> ClaimRecords:
    found = conclusion_claims(
        statements,
        conclude(statements) if conclusion is None else conclusion,
        sources=[_source(s) for s in statements],
        tool=TOOL,
    )
    assert found.unmapped == ()
    assert found.claims or found.outcomes
    return found


def _codes(found: tuple[ClaimProblem, ...], prefix: str = "") -> list[str]:
    return [f"{prefix}{problem.code}" for problem in found]


def problems(found: ClaimRecords) -> list[str]:
    """The code of every problem of *found*'s records, and of each claim
    read back from its string."""
    seen: list[str] = []
    for claim in found.claims:
        seen += _codes(claim_problems(claim))
        text = claim_string(claim)
        parsed = parse_claim_string(text, field=claim.field, element=claim.element)
        seen += _codes(parsed.problems, "parse: ")
        seen += _codes(claim_problems(parsed.claim), "read back: ")
        if claim_string(parsed.claim) != text:
            seen.append("read back: the string differs")
    for outcome in found.outcomes:
        seen += _codes(outcome_problems(outcome))
    if found.conflict is not None:
        seen += _codes(conflict_problems(found.conflict))
    return seen


@pytest.mark.parametrize("name", list(STATEMENTS), ids=str)
def test_each_statement_alone_breaks_no_rule(name: str) -> None:
    statement = STATEMENTS[name]
    found = statement_claims(statement, source=_source(statement), tool=TOOL)
    assert found.unmapped == ()
    assert found.claims or found.outcomes
    assert problems(found) == []


@pytest.mark.parametrize("name", list(STATEMENTS), ids=str)
def test_each_statement_concluded_alone_breaks_no_rule(name: str) -> None:
    assert problems(_records([STATEMENTS[name]])) == []


@pytest.mark.parametrize("rule", conclude_module.CONCLUSION_RULES, ids=str)
def test_each_conclusion_rule_on_a_record_breaks_no_rule(rule: str) -> None:
    """A conclusion beside a value left out: the record holds the selected
    candidate with its rule."""
    statements = [UNREAD_NAME, stated("MIT")]
    found = _records(statements, Conclusion("MIT", rule, left_out=("License",)))
    assert found.conflict is not None
    assert found.conflict.rules[-1][1] in CONCLUSION_RULES
    assert problems(found) == []


@pytest.mark.parametrize(
    "reason",
    [
        conclude_module.NO_STATEMENT,
        conclude_module.SEVERAL,
        conclude_module.STATEMENTS_DIFFER,
        conclude_module.RELATION_UNKNOWN,
        conclude_module.NOTICE_NOT_AGREED,
        conclude_module.TIE_UNBROKEN,
        conclude_module.NOT_COMBINED,
        conclude_module.STATEMENT_BLOCKS,
    ],
    ids=str,
)
def test_each_reason_nothing_is_concluded_breaks_no_rule(reason: str) -> None:
    statements = [stated("MIT"), stated("BSD-3-Clause")]
    found = _records(statements, Conclusion(None, reason=reason))
    assert found.conflict is not None
    assert found.conflict.no_conclusion is not None
    assert problems(found) == []


CONCLUDED: dict[str, list[LicenseStatement]] = {
    "differ": [stated("MIT"), stated("BSD-3-Clause")],
    "variants": [stated("GPL-2.0-only"), stated("GPL-2.0-or-later")],
    "none-and-licence": [stated("NONE"), stated("MIT")],
    "relation-unknown": [stated("LicenseRef-a"), stated("MIT")],
    "blocked": [stated("MIT"), NEAR, TIE],
    "tie-alone": [TIE],
    "several-beside-value": [stated("MIT"), SEVERAL],
    "left-out": [UNREAD_NAME, stated("BSD-3-Clause")],
    "narrowed": [BSD_FAMILY, stated("BSD-3-Clause")],
    "outside-the-family": [BSD_FAMILY, stated("MIT")],
    "tie-settled": [stated("MIT"), TIE, UNREAD_NAME],
    "near-miss-concluded": [
        stated("GPL-2.0"),
        made(typed.NEAR_MISS, candidates=("GPL-2.0-or-later",)),
    ],
    "agree": [stated("BSD-3-Clause"), made(typed.ID, expression="BSD-3-Clause")],
}


@pytest.mark.parametrize("name", list(CONCLUDED), ids=str)
def test_each_real_conclusion_breaks_no_rule(name: str) -> None:
    """The cases :func:`~pitloom.extract._license_conclude.conclude` reaches
    itself, the blocked and the left-out ones among them."""
    found = _records(CONCLUDED[name])
    assert problems(found) == []


def test_the_harness_sees_a_broken_claim_and_record() -> None:
    """Guard against a vacuous pass: ``Method: read`` written (R16) and an
    unknown no-conclusion value (R15) are seen."""
    found = statement_claims(stated("MIT"), source=MANIFEST, tool=TOOL)
    broken = found._replace(claims=(replace(found.claims[0], method="read"),))
    assert problems(broken) == [
        "method-read-written",
        "read back: method-read-written",
    ]
    record = _records(CONCLUDED["differ"]).conflict
    assert record is not None
    unknown = ClaimRecords(conflict=replace(record, no_conclusion="made-up"))
    assert problems(unknown) == ["no-conclusion-unknown"]
