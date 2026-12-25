# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One licence statement as claim-model records: the claim of a declared
licence, its change steps, the outcome of a statement that declares none,
and the tables from typed values to the vocabularies.

See also: test_license_claims_conflict.py (the statements of one element,
their conclusion and the conflict record), license_statement_rows.py.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, get_args

import pytest

from pitloom.core.claim import (
    CHANGE_EXPANDED,
    CHANGE_FORM,
    CHANGE_RESPELLED,
    CONCLUSION_RULES,
    DECLARED,
    KIND_MANIFEST,
    KIND_PACKAGE_FILE,
    LICENSE_FIELD,
    MATCHED,
    NAMING_NO_CLAIM_REASONS,
    NO_CLAIM_NAMES_NO_LICENSE,
    NO_CLAIM_NEAR_MISS,
    NO_CLAIM_NO_MATCH,
    NO_CLAIM_PARTIAL_NOTICE,
    NO_CLAIM_SEVERAL_TEXTS,
    NO_CLAIM_TIE_UNBROKEN,
    NO_CONCLUSION_DIFFERS,
    NO_CONCLUSION_NO_STATEMENT,
    NO_CONCLUSION_NOT_COMBINED,
    NO_CONCLUSION_NOTICE_NOT_AGREED,
    NO_CONCLUSION_RELATION_UNKNOWN,
    NO_CONCLUSION_STATEMENT_BLOCKS,
    ORIGINATOR,
    OUTCOME_INCONCLUSIVE,
    TECHNIQUE_LICENSE_TEXT,
    ChangeSteps,
    SourceOutcome,
    SourceRef,
)
from pitloom.extract import _license_conclude as conclude_module
from pitloom.extract import _license_statement as typed
from pitloom.extract._license_claims import (
    UNMAPPED,
    Unmapped,
    licenseid_tool,
    statement_claims,
    statement_source,
)
from pitloom.extract._license_claims_conflict import conclusion_claims
from pitloom.extract._license_statement import LicenseStatement, StatementSource
from tests.extract.license_statement_rows import (
    APACHE_WHOLE,
    BSD3_TEXT,
    read_rows,
    stated,
)

TOOL = "licenseid test"
MANIFEST_SOURCE = SourceRef(
    label="pyproject.toml", kind=KIND_MANIFEST, location="project.license"
)


def made(outcome: typed.Outcome, **fields: Any) -> LicenseStatement:
    """A matched statement of a file ``LICENSE`` with *outcome*, made up."""
    found = LicenseStatement("LICENSE", typed.MATCHED, outcome, path="LICENSE")
    return replace(found, **fields)


def test_a_matched_file_is_the_originators_declared_text_match(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = StatementSource("LICENSE.txt", "LICENSE.txt")
    statement = read_rows(monkeypatch, BSD3_TEXT, source=source)
    found = statement_claims(statement, tool=TOOL, element="SPDXRef-flask")
    (claim,) = found.claims
    assert (claim.field, claim.element, claim.value) == (
        LICENSE_FIELD,
        "SPDXRef-flask",
        "BSD-3-Clause",
    )
    assert (claim.asserter, claim.basis, claim.method) == (
        ORIGINATOR,
        DECLARED,
        MATCHED,
    )
    assert (claim.technique, claim.tool) == (TECHNIQUE_LICENSE_TEXT, TOOL)
    assert claim.source == SourceRef(label="LICENSE.txt", kind=KIND_PACKAGE_FILE)
    assert (claim.change, claim.rule, claim.reason) == (None, None, None)
    assert (found.outcomes, found.conflict, found.unmapped) == ((), None, ())


def test_a_whole_notice_that_declares_is_a_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    statement = read_rows(monkeypatch, APACHE_WHOLE)
    assert statement.outcome == typed.NOTICE
    (claim,) = statement_claims(statement, tool=TOOL).claims
    assert (claim.value, claim.method) == ("Apache-2.0", MATCHED)


def test_the_tool_defaults_to_the_installed_licenseid() -> None:
    found = statement_claims(made(typed.ID, expression="MIT"))
    assert licenseid_tool().startswith("licenseid ")
    assert found.claims[0].tool == licenseid_tool()


def test_a_read_value_carries_no_technique_and_no_tool() -> None:
    found = statement_claims(stated("MIT"), source=MANIFEST_SOURCE, tool=TOOL)
    (claim,) = found.claims
    # `read` is the default and never written (method.md).
    assert (claim.method, claim.technique, claim.tool) == (None, None, None)
    assert (claim.asserter, claim.basis) == (ORIGINATOR, DECLARED)
    assert claim.source == MANIFEST_SOURCE
    assert found.unmapped == ()


def test_a_value_with_no_source_given_reports_its_kind_missing() -> None:
    found = statement_claims(stated("MIT"))
    assert found.claims[0].source == SourceRef(label="project.license")
    assert found.unmapped == (
        Unmapped("source-kind", "project.license", "project.license"),
    )


def test_statement_source_of_a_file_and_of_a_value() -> None:
    assert statement_source(made(typed.ID, label="x", path="a/LICENSE")) == SourceRef(
        label="a/LICENSE", kind=KIND_PACKAGE_FILE
    )
    assert statement_source(stated("MIT")) == SourceRef(label="project.license")


@pytest.mark.parametrize(
    ("value", "change", "superseded", "resolutions", "expansions"),
    [
        (
            "GPLv2",
            ChangeSteps(written="GPLv2", kinds=(CHANGE_RESPELLED,), tool=TOOL),
            "GPL-2.0 (GPL-2.0-only or GPL-2.0-or-later)",
            ("GPLv2 -> GPL-2.0 (separator, version_spelling)",),
            (),
        ),
        (
            "Apache License 2.0",
            ChangeSteps(
                written="Apache License 2.0", kinds=(CHANGE_RESPELLED,), tool=TOOL
            ),
            None,
            ("Apache License 2.0 -> Apache-2.0 (listed_name)",),
            (),
        ),
        (
            "GPL-2.0+",
            ChangeSteps(written="GPL-2.0+", kinds=(CHANGE_EXPANDED,), tool=TOOL),
            None,
            (),
            ("GPL-2.0+ -> GPL-2.0-or-later (plus_to_or_later)",),
        ),
        ("mit", ChangeSteps(kinds=(CHANGE_FORM,)), None, (), ()),
        ("GPL-2.0", None, "GPL-2.0 (GPL-2.0-only or GPL-2.0-or-later)", (), ()),
        ("MIT", None, None, (), ()),
        ("NONE", None, None, (), ()),
    ],
    ids=["respelled", "name", "expanded", "form", "deprecated", "same", "none"],
)
def test_a_read_value_records_the_steps_from_what_was_written(
    value: str,
    change: ChangeSteps | None,
    superseded: str | None,
    resolutions: tuple[str, ...],
    expansions: tuple[str, ...],
) -> None:
    found = statement_claims(stated(value), source=MANIFEST_SOURCE, tool=TOOL)
    (claim,) = found.claims
    assert claim.change == change
    assert claim.superseded == superseded
    assert (claim.resolutions, claim.expansions) == (resolutions, expansions)
    assert found.unmapped == ()


def test_respelled_and_expanded_in_one_value_keep_their_order() -> None:
    """With no tool given, the change carries the resolver's own."""
    (claim,) = statement_claims(stated("GPLv2+"), source=MANIFEST_SOURCE).claims
    assert claim.change is not None
    assert claim.change.kinds == (CHANGE_RESPELLED, CHANGE_EXPANDED)
    assert claim.value == "GPL-2.0-or-later"
    assert str(claim.change.tool).startswith("licenseid ")
    assert claim.change.tool != TOOL


def test_a_change_with_no_reading_is_reported() -> None:
    """A written value that differs from the value recorded, on a statement
    that carries no reading of it (built by hand): reported, never looked
    up again."""
    statement = replace(stated("GPLv2"), resolution=None)
    found = statement_claims(statement, source=MANIFEST_SOURCE)
    assert found.claims[0].change is None
    assert found.unmapped == (Unmapped("change", "GPLv2", "project.license"),)


def test_a_read_id_with_nothing_written_has_no_change() -> None:
    statement = made(typed.ID, method=typed.READ, expression="GPL-2.0")
    (claim,) = statement_claims(statement).claims
    assert (claim.method, claim.change, claim.superseded) == (None, None, None)


@pytest.mark.parametrize(
    ("statement", "reason"),
    [
        (made(typed.NOTICE, candidates=("MIT",)), NO_CLAIM_PARTIAL_NOTICE),
        (made(typed.TIE, candidates=("JSON", "MIT")), NO_CLAIM_TIE_UNBROKEN),
        (made(typed.NEAR_MISS, candidates=("MIT",)), NO_CLAIM_NEAR_MISS),
        (made(typed.SEVERAL_TEXTS, candidates=("A", "B")), NO_CLAIM_SEVERAL_TEXTS),
        (made(typed.NO_MATCH, path="README.md"), NO_CLAIM_NO_MATCH),
        (made(typed.NO_MATCH, path=None), NO_CLAIM_NAMES_NO_LICENSE),
    ],
    ids=["notice", "tie", "near-miss", "several", "no-match", "names-none"],
)
def test_a_statement_read_that_declares_none_is_inconclusive(
    statement: LicenseStatement, reason: str
) -> None:
    source = SourceRef(label="here", kind=KIND_PACKAGE_FILE)
    found = statement_claims(statement, source=source, element="e")
    assert found.claims == ()
    assert found.outcomes == (
        SourceOutcome(
            source=source, outcome=OUTCOME_INCONCLUSIVE, reason=reason, element="e"
        ),
    )
    assert found.unmapped == ()


def test_the_value_of_a_real_short_name_names_no_licence() -> None:
    statement = typed.read_statement("Public Domain", StatementSource("License"))
    assert statement is not None
    found = statement_claims(statement, source=MANIFEST_SOURCE)
    assert found.outcomes[0].reason == NO_CLAIM_NAMES_NO_LICENSE


def test_a_name_of_a_family_is_declared_as_stated() -> None:
    statement = typed.read_statement("BSD License", StatementSource("License"))
    assert statement is not None and statement.expression is None
    found = statement_claims(statement, source=MANIFEST_SOURCE)
    assert (found.outcomes, found.unmapped) == ((), ())
    (claim,) = found.claims
    assert (claim.value, claim.basis, claim.change) == ("BSD License", DECLARED, None)


@pytest.mark.parametrize(
    ("statement", "unmapped"),
    [
        (made(typed.NOT_READ), Unmapped("outcome", typed.NOT_READ, "LICENSE")),
        (
            made(typed.NO_MATCH, path="COPYING.txt"),
            Unmapped("licence-file-outcome", typed.NO_MATCH, "LICENSE"),
        ),
        (made(typed.ID), Unmapped("outcome", typed.ID, "LICENSE")),
    ],
    ids=["not-read", "licence-file", "id-without-expression"],
)
def test_an_outcome_with_no_constant_is_reported_not_recorded(
    statement: LicenseStatement, unmapped: Unmapped
) -> None:
    found = statement_claims(statement)
    assert (found.claims, found.outcomes) == ((), ())
    assert found.unmapped == (unmapped,)


def test_every_typed_outcome_has_a_record_or_is_listed_unmapped() -> None:
    mapped = {
        typed.ID,
        typed.NOTICE,
        typed.TIE,
        typed.NEAR_MISS,
        typed.SEVERAL_TEXTS,
        typed.NO_MATCH,
    }
    listed = {u.value for u in UNMAPPED if u.what == "outcome"}
    assert set(get_args(typed.Outcome)) == mapped | listed
    assert not mapped & listed


def test_every_conclusion_rule_maps_to_its_constant_in_order() -> None:
    written = [
        conclusion_claims([stated("MIT")], conclude_module.Conclusion("MIT", rule))
        .claims[-1]
        .rule
        for rule in conclude_module.CONCLUSION_RULES
    ]
    assert tuple(written) == CONCLUSION_RULES


#: Each typed reason of no conclusion and the constant it is written as: a
#: source's no-claim reason carried up keeps its constant.
NO_CONCLUSION_ROWS = (
    (conclude_module.NO_STATEMENT, NO_CONCLUSION_NO_STATEMENT),
    (conclude_module.SEVERAL, NO_CLAIM_SEVERAL_TEXTS),
    (conclude_module.STATEMENTS_DIFFER, NO_CONCLUSION_DIFFERS),
    (conclude_module.RELATION_UNKNOWN, NO_CONCLUSION_RELATION_UNKNOWN),
    (conclude_module.NOTICE_NOT_AGREED, NO_CONCLUSION_NOTICE_NOT_AGREED),
    (conclude_module.TIE_UNBROKEN, NO_CLAIM_TIE_UNBROKEN),
    (conclude_module.NOT_COMBINED, NO_CONCLUSION_NOT_COMBINED),
    (conclude_module.STATEMENT_BLOCKS, NO_CONCLUSION_STATEMENT_BLOCKS),
)


def _no_conclusion(reason: str) -> tuple[str | None, tuple[Unmapped, ...]]:
    statements = [stated("MIT"), stated("BSD-3-Clause")]
    sources = (MANIFEST_SOURCE, MANIFEST_SOURCE)
    conclusion = conclude_module.Conclusion(None, reason=reason)
    found = conclusion_claims(statements, conclusion, sources=sources, tool=TOOL)
    assert found.conflict is not None
    return found.conflict.no_conclusion, found.unmapped


@pytest.mark.parametrize(
    ("reason", "constant"), NO_CONCLUSION_ROWS, ids=[r for r, _ in NO_CONCLUSION_ROWS]
)
def test_every_reason_of_no_conclusion_is_written_as_its_constant(
    reason: str, constant: str
) -> None:
    assert _no_conclusion(reason) == (constant, ())


def test_the_rows_cover_every_typed_reason_of_no_conclusion() -> None:
    typed_reasons = {
        getattr(conclude_module, name)
        for name in ("NO_STATEMENT", "SEVERAL", "STATEMENTS_DIFFER")
        + ("RELATION_UNKNOWN", "NOTICE_NOT_AGREED", "TIE_UNBROKEN")
        + ("NOT_COMBINED", "STATEMENT_BLOCKS")
    }
    assert {r for r, _ in NO_CONCLUSION_ROWS} == typed_reasons
    assert not {u.what for u in UNMAPPED} & {"no-conclusion"}


def test_a_reason_of_no_conclusion_with_no_constant_is_reported_not_written() -> None:
    assert _no_conclusion("made-up") == (None, (Unmapped("no-conclusion", "made-up"),))


@pytest.mark.parametrize(
    "statement",
    [
        made(typed.ID, expression="MIT", written="mit"),
        LicenseStatement(
            "License", typed.READ, typed.ID, expression="GPL-2.0-or-later"
        ),
    ],
    ids=["written-matched", "read-not-written"],
)
def test_a_change_step_needs_a_read_value_and_its_written_form(
    statement: LicenseStatement,
) -> None:
    """Each side of the condition alone gives no change step."""
    found = statement_claims(statement, source=MANIFEST_SOURCE, tool=TOOL)
    assert found.claims[0].change is None
    assert found.unmapped == ()


def test_a_value_of_unknown_source_kind_is_reported_when_no_sources() -> None:
    """With no *sources* a value's kind is unknown: reported, not guessed."""
    statements = [stated("MIT"), stated("BSD-3-Clause")]
    found = conclusion_claims(statements, conclude_module.conclude(statements))
    assert [u.what for u in found.unmapped] == ["source-kind", "source-kind"]


def test_the_naming_reasons_are_the_shared_constant() -> None:
    """The adapter's reasons for a statement that names licences are the
    reasons a candidate may carry, each once."""
    reasons = [
        outcome.reason
        for name in get_args(typed.Outcome)
        for outcome in statement_claims(made(name), source=MANIFEST_SOURCE).outcomes
        if outcome.reason in NAMING_NO_CLAIM_REASONS
    ]
    assert sorted(map(str, reasons)) == sorted(NAMING_NO_CLAIM_REASONS)
