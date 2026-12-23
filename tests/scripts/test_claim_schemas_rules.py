# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of the generated schemas agree with the checks of the claim
model: over grids of claims, candidates and source outcomes built as the
code builds them, a record meets its schema exactly when the check finds
no problem (for a conflict record: no problem a schema says).

See also: ``scripts/claim_schemas/claim.py`` (the rules, written by hand)
and ``tests/scripts/test_claim_schemas_records.py`` (whole statements).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import itertools
from typing import Any, cast

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.conflict import conflict_statement
from tests._candidates import candidate
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it loads a script by its path

_CHECKS = cs.part("checks")
_SOURCES: tuple[cm.SourceRef | None, ...] = (
    None,
    cm.SourceRef(label="a"),
    cm.SourceRef(label="a", kind=cm.KIND_MANIFEST),
    cm.SourceRef(label="a", kind=cm.KIND_FRAGMENT),
    cm.SourceRef(label="a", kind=cm.KIND_LINKED_DOCUMENT),
)
_NO_ASSERTER: tuple[cm.Asserter | None, ...] = (None, *cm.ASSERTERS)
_NO_BASIS: tuple[cm.Basis | None, ...] = (None, *cm.BASES)
_NO_METHOD: tuple[cm.MethodClass | None, ...] = (None, *cm.METHOD_CLASSES)
_TECHNIQUES = (
    None,
    cm.TECHNIQUE_POINTER_OID,
    cm.TECHNIQUE_LICENSE_NAME,
    cm.TECHNIQUE_LICENSE_TEXT,
    cm.TECHNIQUE_CONTENT_HASH,
    cm.TECHNIQUE_VCS_TAG,
    cm.STAND_IN_NAME,
    "not-registered",
)


def _agrees(claim: cm.Claim) -> bool:
    """Whether the schema and the check say the same of *claim*."""
    record = cm.claim_record(claim)
    return cs.meets(cs.FIELDS, record, "claim") == (not cm.claim_problems(claim))


def _disagreements(claims: list[cm.Claim]) -> list[cm.Claim]:
    """The claims of *claims* the schema and the check differ on; the grid
    holds claims with a problem and claims with none."""
    verdicts = {not cm.claim_problems(claim) for claim in claims}
    assert verdicts == {True, False} and len(claims) > 30
    return [claim for claim in claims if not _agrees(claim)]


def test_a_claim_meets_the_schema_when_the_facet_rules_find_no_problem() -> None:
    claims = [
        cm.Claim(
            field="f",
            source=source,
            asserter=asserter,
            method=method,
            technique=technique,
            tool=tool,
            basis=basis,
            reason=cm.REASON_LFS_POINTER if basis == cm.NOT_MEASURED else None,
            budget="1 B" if basis == cm.LOWER_BOUND else None,
        )
        for source, asserter, method, basis in itertools.product(
            _SOURCES, _NO_ASSERTER, _NO_METHOD, _NO_BASIS
        )
        for technique, tool in ((None, None), (cm.TECHNIQUE_LICENSE_TEXT, "t 1"))
    ]
    assert _disagreements(claims) == []


def test_a_claim_meets_the_schema_when_its_technique_and_tool_are_right() -> None:
    claims = [
        cm.Claim(
            field="f",
            source=cm.SourceRef(label="a", kind=cm.KIND_PACKAGE_FILE),
            asserter=asserter,
            method=method,
            technique=technique,
            tool=tool,
            basis=cm.DECLARED if asserter != cm.AI_AGENT else cm.INFERRED,
        )
        for asserter, method, technique, tool in itertools.product(
            cm.ASSERTERS, _NO_METHOD, _TECHNIQUES, (None, "t 1")
        )
    ]
    assert _disagreements(claims) == []


def test_a_claim_meets_the_schema_when_its_bounds_and_reason_are_right() -> None:
    reasons = (None, cm.REASON_FILE_UNREADABLE, cm.NO_CLAIM_NEAR_MISS, "no-reason")
    claims = [
        cm.Claim(
            field="f",
            source=cm.SourceRef(label="a", kind=cm.KIND_ARTIFACT_CONTENT),
            asserter=cm.SBOM_TOOL,
            method=cm.DERIVED,
            technique=cm.TECHNIQUE_CONTENT_HASH,
            basis=basis,
            reason=reason,
            budget=budget,
            value=value,
            rule=rule,
        )
        for basis, reason, budget, value, rule in itertools.product(
            cm.BASES,
            reasons,
            (None, "1 B"),
            (None, "v"),
            (None, cm.RULE_LATEST, cm.CONCLUSION_NARROWED, "no-rule-of-ours"),
        )
    ]
    assert _disagreements(claims) == []


def test_a_claim_meets_the_schema_when_its_change_is_right() -> None:
    kinds: tuple[tuple[cm.ChangeKind, ...], ...] = (
        (),
        (cm.CHANGE_FORM, cm.CHANGE_CUT),
        (cm.CHANGE_EXPANDED, cm.CHANGE_FORM),
        (cm.CHANGE_CUT, cm.CHANGE_CUT),
    )
    ways: tuple[tuple[cm.MethodClass | None, str | None], ...] = (
        (None, None),
        (cm.MATCHED, cm.TECHNIQUE_LICENSE_TEXT),
    )
    claims = [
        cm.Claim(
            field="f",
            source=cm.SourceRef(label="a", kind=cm.KIND_MANIFEST, location=location),
            asserter=cm.ORIGINATOR,
            method=method,
            technique=technique,
            tool=tool,
            basis=cm.DECLARED,
            change=cm.ChangeSteps(written=written, kinds=steps),
        )
        for written, steps in itertools.product((None, "w"), kinds)
        if written is not None or steps
        for tool in (None, "t 1")
        for method, technique in ways
        for location in (None, "a", ("a",), ("a", "b"))
    ]
    assert _disagreements(claims) == []


@pytest.mark.parametrize("tool", [None, "t 1"], ids=["no-tool", "tool"])
@pytest.mark.parametrize("kind", cm.CHANGE_KINDS)
def test_each_change_kind_meets_the_schema_as_the_check_says(
    kind: cm.ChangeKind, tool: str | None
) -> None:
    """One case per kind of the registry: the kinds that need a ``tool``
    are the check's own, not a copy that can fall behind it."""
    for written in (None, "w"):
        claim = cm.Claim(
            field="f",
            source=cm.SourceRef(label="a", kind=cm.KIND_MANIFEST),
            asserter=cm.ORIGINATOR,
            tool=tool,
            basis=cm.DECLARED,
            change=cm.ChangeSteps(written=written, kinds=(kind,)),
        )
        assert _agrees(claim), claim


_AGREEING: tuple[cm.Agreeing, ...] = (
    cm.Agreeing(source="b"),
    cm.Agreeing(
        source="b",
        kind=cm.KIND_REGISTRY,
        asserter=cm.OTHER_PARTY,
        basis=cm.DECLARED,
        method=cm.READ,
        technique=cm.TECHNIQUE_VCS_TAG,
        tool="t 1",
    ),
    cm.Agreeing(source=""),
    cm.Agreeing(source="b", kind=cast("cm.SourceKind", "shelf")),
    cm.Agreeing(source="b", asserter=cast("cm.Asserter", "nobody")),
    cm.Agreeing(source="b", basis=cast("cm.Basis", "felt")),
    cm.Agreeing(source="b", method=cast("cm.MethodClass", "guessed")),
)


@pytest.mark.parametrize("entry", _AGREEING, ids=range(len(_AGREEING)))
def test_an_agrees_entry_meets_the_schema_as_the_check_says(
    entry: cm.Agreeing,
) -> None:
    claim = cm.Claim(
        field="f",
        source=cm.SourceRef(label="a", kind=cm.KIND_MANIFEST),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        agrees=(entry,),
    )
    assert _agrees(claim), entry


def test_an_agrees_entry_technique_is_any_string_to_the_schema() -> None:
    """In part (checks.md): the check asks kebab-case, the schema does
    not."""
    claim = cm.Claim(
        field="f",
        source=cm.SourceRef(label="a", kind=cm.KIND_MANIFEST),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        agrees=(cm.Agreeing(source="b", technique="Not Kebab"),),
    )
    codes = {found.code for found in cm.claim_problems(claim)}
    assert codes == {"technique-not-kebab"}
    assert cs.meets(cs.FIELDS, cm.claim_record(claim), "claim")


def _record(field: str, one: cm.Candidate) -> cm.ConflictRecord:
    other = candidate(
        field,
        cm.PASSED_OVER,
        value="other",
        asserter=cm.OTHER_PARTY,
        basis=cm.DECLARED,
        source=cm.SourceRef(label="b", kind=cm.KIND_REGISTRY),
    )
    return cm.ConflictRecord(field=field, candidates=(one, other))


(_SHUT_OUT,) = cm.ELIGIBILITY_RULES


def _candidates(field: str) -> list[cm.ConflictRecord]:
    slots = (None, cm.DECLARED_LICENSE_SLOT, cm.CONCLUDED_LICENSE_SLOT, "name")
    kinds: tuple[cm.SourceKind, ...] = (cm.KIND_MANIFEST, cm.KIND_LINKED_DOCUMENT)
    return [
        _record(
            field,
            candidate(
                field,
                status,
                value="v",
                slot=slot,
                asserter=asserter,
                basis=cm.INFERRED if asserter == cm.AI_AGENT else basis,
                source=cm.SourceRef(label="a", kind=kind),
                rule=rule,
                reason=reason,
                eligibility_rule=shut_out,
            ),
        )
        for asserter, status, slot, kind in itertools.product(
            cm.ASSERTERS, cm.CANDIDATE_STATUSES, slots, kinds
        )
        for basis in ((cm.MEASURED if asserter == cm.SBOM_TOOL else cm.DECLARED),)
        for rule, shut_out in (
            (None, None),
            (None, _SHUT_OUT),
            (cm.CONCLUSION_NARROWED, _SHUT_OUT),
            (cm.CONCLUSION_NARROWED, None),
            (_SHUT_OUT, None),
            (None, cm.RULE_LATEST),
        )
        for reason in (None, cm.NO_CLAIM_NEAR_MISS, cm.NO_CLAIM_NO_MATCH)
    ]


@pytest.mark.parametrize("field", [cm.LICENSE_FIELD, "name"])
def test_a_candidate_meets_the_schema_as_the_conflict_check_says(field: str) -> None:
    said = {code for code, _, word, _ in _CHECKS.code_rows() if word == "yes"}
    records = _candidates(field)
    assert len(records) > 1000
    unsound: list[Any] = []
    missed: list[Any] = []
    accepted = 0
    for record in records:
        codes = {found.code for found in cm.conflict_problems(record)}
        meets = cs.meets(cs.CONFLICT, conflict_statement(record))
        accepted += meets
        if not meets and not codes:
            unsound.append(record.candidates[0])
        if meets and codes & said:
            missed.append((record.candidates[0], sorted(codes & said)))
        if field == cm.LICENSE_FIELD and meets != (not codes):
            missed.append((record.candidates[0], sorted(codes)))
    assert (unsound, missed) == ([], [])
    assert 0 < accepted < len(records)


def test_an_outcome_string_meets_the_pattern_when_the_check_finds_no_problem() -> None:
    reasons = (None, *cm.REASONS[:2], *cm.NO_CLAIM_REASONS[:2], "no-reason")
    kinds: tuple[cm.SourceKind | None, ...] = (None, cm.KIND_CARD)
    locations: tuple[str | tuple[str, ...] | None, ...] = (None, "a", ("a", "b"))
    seen = set()
    for outcome, reason, kind, location, note in itertools.product(
        cm.OUTCOMES, reasons, kinds, locations, (None, "a note")
    ):
        record = cm.SourceOutcome(
            source=cm.SourceRef(label="m.bin", kind=kind, location=location),
            outcome=outcome,
            reason=reason,
            note=note,
        )
        expected = not cm.outcome_problems(record)
        assert cs.meets(cs.OUTCOME, cm.outcome_string(record)) == expected, record
        seen.add(expected)
    assert seen == {True, False}


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Source: a | Kind: card | Outcome: used ",
        "Source: a| Kind: card | Outcome: used",
        "Kind: card | Source: a | Outcome: used",
        "Source: a | Kind: card | Outcome: used | Outcome: used",
        "Source: a | Kind: card | Outcome: used | Basis: declared",
        "Source: a | Kind: card | Outcome: used\n",
        "Source: a | Kind: card",
        "Source: a | Kind: cards | Outcome: used",
    ],
    ids=["empty", "tail", "join", "order", "twice", "key", "lf", "none", "kind"],
)
def test_the_pattern_refuses_what_the_parser_of_an_outcome_refuses(text: str) -> None:
    refused = bool(cm.outcome_text_problems(text))
    # The parser reads the keys in any order; the writer has one order.
    assert refused or text.startswith("Kind")
    assert not cs.meets(cs.OUTCOME, text)


def test_the_tables_the_rules_are_read_from_are_the_checks_own() -> None:
    """The generator reads two tables through the public functions that
    stand for them; a claim on each side of each shows they are the
    checks' own."""
    claim = cs.part("claim")
    own = cast("list[str]", claim.own_methods())
    assert own == [cm.MATCHED, cm.DERIVED, cm.SYNTHESIZED]
    for method in cm.METHOD_CLASSES:
        found = cm.claim_problems(
            cm.Claim(
                field="f",
                source=cm.SourceRef(label="a", kind=cm.KIND_CARD),
                asserter=cm.OTHER_PARTY,
                method=method,
                tool="t 1",
                basis=cm.DECLARED,
            )
        )
        assert ("asserter-not-tool" in {p.code for p in found}) == (method in own)
