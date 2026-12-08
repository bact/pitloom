# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the rules of the claim model that code can check: one claim
(R1, R3, R4, R6 to R13, R16 and the one-``Tool`` rule), a source's outcome
(R10, R12), a conflict record (R14, R15) and the vocabularies (R1, R2).

Each case asserts the exact rules broken, so a case breaks the one rule it
names and no other.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._check`, ``test_defaults.py``.
"""

from __future__ import annotations

import dataclasses
import re
from typing import Any

import pytest

from pitloom.core.claim import _check
from pitloom.core.claim import _vocab as v
from pitloom.core.claim._check import (
    SHARED_WORDS,
    claim_problems,
    conflict_problems,
    is_kebab_case,
    outcome_problems,
    vocabulary_problems,
)
from pitloom.core.claim._defaults import FIELD_DEFAULTS
from pitloom.core.claim._records import (
    Candidate,
    ChangeSteps,
    Claim,
    ConflictRecord,
    Grade,
    SourceOutcome,
    SourceRef,
)

_RULE = re.compile(r"^((?:candidate \d+: )?(?:R\d+|Tool)):")
_TOOL = "licenseid==0.10.1"
_MANIFEST = SourceRef(label="pyproject.toml", kind="manifest", location="license")
_LICENSE = SourceRef(label="LICENSE", kind="package-file")
_LINKED = SourceRef(label="https://example.org/l", kind="linked-document")
_MODEL = SourceRef(label="model.gguf", kind="artifact-content")
# Values outside a closed list, as a parsed fragment can hold them.
_BAD: dict[str, Any] = {"kind": "website", "change": "renamed", "grade": "maybe"}

ORIG = Claim(field="license", source=_MANIFEST, asserter="originator", basis="declared")
MATCH = dataclasses.replace(
    ORIG,
    source=_LICENSE,
    method="matched",
    technique="license-text",
    tool=_TOOL,
)
HASH = Claim(
    field="hash",
    source=_MODEL,
    asserter="sbom-tool",
    method="derived",
    technique="content-hash",
    basis="measured",
)
AGENT = Claim(
    field="dataset",
    source=SourceRef(label="README.md", kind="card"),
    asserter="ai-agent",
    basis="inferred",
    tool="agent==1",
)
NOT_MEASURED = dataclasses.replace(HASH, basis="not-measured", reason="over-cap")


def rules_of(problems: tuple[str, ...]) -> tuple[str, ...]:
    """The rule ids at the head of *problems*, in order."""
    found = [_RULE.match(problem) for problem in problems]
    return tuple(
        m.group(1) if m else problem for m, problem in zip(found, problems, strict=True)
    )


GOOD_CLAIMS = {
    "orig": ORIG,
    "match": MATCH,
    "hash": HASH,
    "agent": AGENT,
    "not-measured": NOT_MEASURED,
    "lower-bound": dataclasses.replace(
        HASH, technique="element-count", basis="lower-bound", budget="1000"
    ),
    "no-source": Claim(
        field="name", asserter="sbom-tool", method="synthesized", basis="inferred"
    ),
    "respelled": dataclasses.replace(
        ORIG,
        value="Apache-2.0",
        change=ChangeSteps(written="apache 2", kinds=("form", "respelled"), tool=_TOOL),
    ),
    "same-tool": dataclasses.replace(
        MATCH, change=ChangeSteps(kinds=("expanded",), tool=_TOOL)
    ),
    "change-tool": dataclasses.replace(
        MATCH, tool=None, change=ChangeSteps(kinds=("expanded",), tool=_TOOL)
    ),
    "installed": Claim(
        field="version",
        source=SourceRef(label="pipdeptree", kind="environment"),
        asserter="sbom-tool",
        basis="measured",
    ),
    "fragment-other": Claim(
        field="size",
        source=SourceRef(label="f.json", kind="fragment"),
        asserter="other-party",
        method="derived",
        basis="detected",
    ),
    "read-technique": dataclasses.replace(ORIG, technique="file-directive"),
    "author-tool": dataclasses.replace(AGENT, asserter="sbom-author"),
    "rules": dataclasses.replace(ORIG, rule="latest"),
    "conclusion": dataclasses.replace(
        MATCH, asserter="sbom-tool", basis="detected", rule="sole-statement"
    ),
}


@pytest.mark.parametrize("claim", GOOD_CLAIMS.values(), ids=GOOD_CLAIMS.keys())
def test_good_claims_break_no_rule(claim: Claim) -> None:
    """Every legitimate shape passes."""
    assert not claim_problems(claim)


def test_field_table_rows_are_valid_claims() -> None:
    """Every row of the field table, read as a claim, breaks no rule."""
    for row in FIELD_DEFAULTS:
        claim = Claim(
            field=row.fields,
            source=SourceRef(label=row.source, kind=row.kind),
            asserter=row.asserter,
            basis=row.basis,
        )
        assert not claim_problems(claim), row.key


BAD_CLAIMS: dict[str, tuple[Claim, dict[str, Any], tuple[str, ...]]] = {
    "asserter-list": (ORIG, {"asserter": "Originator"}, ("R1",)),
    "basis-reserved": (ORIG, {"basis": "withheld"}, ("R1",)),
    "method-list": (ORIG, {"method": "guessed"}, ("R1",)),
    "kind-list": (ORIG, {"source": SourceRef(label="x", kind=_BAD["kind"])}, ("R1",)),
    "technique-case": (ORIG, {"technique": "File_Directive"}, ("R1", "R8")),
    "rule-list": (ORIG, {"rule": "newest"}, ("R1",)),
    "change-list": (ORIG, {"change": ChangeSteps(kinds=(_BAD["change"],))}, ("R1",)),
    "no-asserter": (ORIG, {"asserter": None}, ("R16",)),
    "no-basis": (ORIG, {"basis": None}, ("R16",)),
    "read-written": (ORIG, {"method": "read"}, ("R16",)),
    "orig-measured": (ORIG, {"basis": "measured"}, ("R4",)),
    "other-lower": (
        ORIG,
        {"asserter": "other-party", "basis": "lower-bound", "budget": "9"},
        ("R4",),
    ),
    "tool-declared": (HASH, {"basis": "declared"}, ("R4",)),
    "agent-declared": (AGENT, {"basis": "declared"}, ("R3",)),
    "author-detected": (
        AGENT,
        {"asserter": "sbom-author", "basis": "detected"},
        ("R3",),
    ),
    "orig-inferred": (ORIG, {"basis": "inferred"}, ("R3",)),
    "tool-by-method": (HASH, {"basis": "inferred"}, ("R3",)),
    "agent-method": (AGENT, {"method": "parsed"}, ("R7",)),
    "author-method": (AGENT, {"asserter": "sbom-author", "method": "derived"}, ("R7",)),
    "orig-derived": (ORIG, {"method": "derived"}, ("R6",)),
    "orig-match-type": (MATCH, {"technique": "content-type"}, ("R6",)),
    "orig-match-linked": (MATCH, {"source": _LINKED}, ("R6",)),
    "other-match": (MATCH, {"asserter": "other-party"}, ("R6",)),
    "stand-in": (
        HASH,
        {"method": "synthesized", "basis": "inferred", "technique": "stand-in-root"},
        ("R8",),
    ),
    "agent-technique": (AGENT, {"technique": "list-split"}, ("R8",)),
    "unregistered": (HASH, {"technique": "magic-guess"}, ("R8",)),
    "wrong-class": (HASH, {"technique": "license-text"}, ("R8",)),
    "read-class": (ORIG, {"technique": "list-split"}, ("R8",)),
    "matched-no-tool": (MATCH, {"tool": None}, ("R9",)),
    "tool-differs": (
        MATCH,
        {"change": ChangeSteps(kinds=("expanded",), tool="x==1")},
        ("Tool",),
    ),
    "no-kind": (ORIG, {"source": SourceRef(label="pyproject.toml")}, ("R10",)),
    "no-source-orig": (ORIG, {"source": None}, ("R10",)),
    "no-source-derived": (HASH, {"source": None}, ("R10",)),
    "no-source-other": (
        ORIG,
        {
            "source": None,
            "asserter": "other-party",
            "method": "synthesized",
            "basis": "inferred",
        },
        ("R6", "R10"),
    ),
    "lower-no-budget": (HASH, {"basis": "lower-bound"}, ("R11",)),
    "lower-value": (
        HASH,
        {"basis": "lower-bound", "budget": "9", "value": "3"},
        ("R11",),
    ),
    "not-measured-value": (NOT_MEASURED, {"value": "3"}, ("R11",)),
    "reason-declared": (ORIG, {"reason": "over-cap"}, ("R12",)),
    "not-measured-no-reason": (NOT_MEASURED, {"reason": None}, ("R12",)),
    "not-measured-no-claim-reason": (
        NOT_MEASURED,
        {"reason": "several-texts"},
        ("R12",),
    ),
    "written-form": (
        ORIG,
        {"change": ChangeSteps(written="mit", kinds=("form",))},
        ("R13",),
    ),
    "written-no-kind": (ORIG, {"change": ChangeSteps(written="mit")}, ("R13",)),
    "change-repeated": (
        ORIG,
        {"change": ChangeSteps(written="x", kinds=("respelled", "respelled"))},
        ("R1",),
    ),
    "written-matched": (
        MATCH,
        {"change": ChangeSteps(written="x", kinds=("expanded",))},
        ("R13",),
    ),
}


@pytest.mark.parametrize(
    ("base", "changes", "expected"), BAD_CLAIMS.values(), ids=BAD_CLAIMS.keys()
)
def test_bad_claims_break_their_rule(
    base: Claim, changes: dict[str, Any], expected: tuple[str, ...]
) -> None:
    """Each case breaks exactly the rules it names; the base passes."""
    assert not claim_problems(base)
    assert rules_of(claim_problems(dataclasses.replace(base, **changes))) == expected


@pytest.mark.parametrize(
    ("outcome", "reason", "kind", "expected"),
    [
        ("used", None, "registry", ()),
        ("refused", "over-cap", "registry", ()),
        ("failed", "download-timeout", "repository", ()),
        ("inconclusive", "several-texts", "package-file", ()),
        ("used", "over-cap", "registry", ("R12",)),
        ("unavailable", None, "registry", ("R12",)),
        ("failed", None, "registry", ("R12",)),
        ("inconclusive", "over-cap", "registry", ("R12",)),
        ("refused", "several-texts", "registry", ("R12",)),
        ("used", None, None, ("R10",)),
    ],
    ids=["used", "refused", "failed", "inconclusive", "used-reason", "unavailable"]
    + ["no-reason", "wrong-list", "wrong-list-2", "no-kind"],
)
def test_outcome_problems(
    outcome: v.Outcome,
    reason: str | None,
    kind: v.SourceKind | None,
    expected: tuple[str, ...],
) -> None:
    """R12: an outcome's reason by outcome; R10: its source's kind."""
    record = SourceOutcome(
        source=SourceRef(label="s", kind=kind), outcome=outcome, reason=reason
    )
    assert rules_of(outcome_problems(record)) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [("ai-agent", True), ("a1-b2", True), ("Ai", False), ("a--b", False)]
    + [("-a", False), ("a-", False), ("a_b", False), ("", False)],
    ids=["ok", "digits", "upper", "double", "lead", "trail", "underscore", "empty"],
)
def test_is_kebab_case(value: str, expected: bool) -> None:
    """R1: lower-case words joined by one hyphen."""
    assert is_kebab_case(value) is expected


def test_the_vocabularies_break_no_rule() -> None:
    """R1, R2 on every closed vocabulary and the technique registry."""
    assert not vocabulary_problems()


@pytest.mark.parametrize(
    ("vocabularies", "expected"),
    [
        ({"a": ("Foo",)}, ("R1",)),
        ({"a": ("x",), "b": ("x",)}, ("R2",)),
        ({"a": ("tie",), "b": ("tie-break",)}, ("R2",)),
        ({"a": ("tie", "tie-break")}, ()),
        ({"a": ("caller",), "b": ("caller-frame",)}, ()),
    ],
    ids=["case", "value", "word", "same-vocabulary", "shared"],
)
def test_vocabulary_problems(
    vocabularies: dict[str, tuple[str, ...]], expected: tuple[str, ...]
) -> None:
    """R1 per value; R2 across vocabularies only, with the allow-list."""
    assert rules_of(vocabulary_problems(vocabularies)) == expected


@pytest.mark.parametrize("word", sorted(SHARED_WORDS))
def test_every_shared_word_is_needed(
    word: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R2: the allow-list holds no word the vocabularies do not share."""
    rest = {key: note for key, note in SHARED_WORDS.items() if key != word}
    monkeypatch.setattr(_check, "SHARED_WORDS", rest)
    problems = vocabulary_problems()
    assert len(problems) == 1
    assert problems[0].startswith(f"R2: {word} is a word of ")


_DECL = v.DECLARED_LICENSE_SLOT
_CONC = v.CONCLUDED_LICENSE_SLOT
_MIT = Candidate(
    value="MIT",
    status="coexisting",
    slot=_DECL,
    asserter="originator",
    basis="declared",
    source=_MANIFEST,
)
_APACHE = dataclasses.replace(
    _MIT,
    value="Apache-2.0",
    method="matched",
    technique="license-text",
    tool=_TOOL,
    source=_LICENSE,
)
_PAGE = ConflictRecord(
    field="license",
    candidates=(_MIT, _APACHE),
    grades=(Grade((0, 1), "compatible"),),
    schema=v.CONFLICT_SCHEMA,
    kind=v.CONFLICT_KIND,
)
_HUB = Candidate(
    value="7",
    status="passed-over",
    asserter="other-party",
    basis="detected",
    source=SourceRef(label="Hugging Face Hub API", kind="registry"),
)
_SUM = Candidate(
    value="8",
    status="selected",
    slot="parameter-count",
    asserter="sbom-tool",
    basis="measured",
    method="derived",
    technique="tensor-element-sum",
    source=_MODEL,
)
_COUNT = ConflictRecord(
    field="parameter-count",
    candidates=(_SUM, _HUB),
    rules=(("parameter-count", "basis-order"),),
    no_conclusion=v.NO_CONCLUSION_RELATION_UNKNOWN,
)


def _with(record: ConflictRecord, place: int, **changes: Any) -> ConflictRecord:
    candidates = list(record.candidates)
    candidates[place] = dataclasses.replace(candidates[place], **changes)
    return dataclasses.replace(record, candidates=tuple(candidates))


_NC, _NEAR = v.RULE_NOT_COMPARABLE, v.NO_CLAIM_NEAR_MISS


def _grades(*grades: Grade) -> ConflictRecord:
    return dataclasses.replace(_PAGE, grades=grades)


BAD_RECORDS: dict[str, tuple[ConflictRecord, tuple[str, ...]]] = {
    "one-candidate": (
        dataclasses.replace(_PAGE, candidates=(_MIT,), grades=()),
        ("R15",),
    ),
    "facet": (_with(_PAGE, 1, basis="measured"), ("candidate 1: R4",)),
    "status-list": (_with(_PAGE, 0, status="won"), ("candidate 0: R1",)),
    "no-slot": (_with(_COUNT, 0, slot=None), ("candidate 0: R15",)),
    "coexisting-elsewhere": (
        _with(_COUNT, 0, status="coexisting"),
        ("candidate 0: R15",),
    ),
    "selected-declared": (_with(_PAGE, 0, status="selected"), ("candidate 0: R15",)),
    "two-selected": (dataclasses.replace(_COUNT, candidates=(_SUM, _SUM)), ("R15",)),
    "other-party-slot": (
        _with(_PAGE, 0, asserter="other-party"),
        ("candidate 0: R14",),
    ),
    "tool-linked-slot": (
        _with(
            _PAGE,
            1,
            asserter="sbom-tool",
            basis="detected",
            status="selected",
            slot=_CONC,
            source=_LINKED,
        ),
        ("candidate 1: R14",),
    ),
    "rule-list": (
        dataclasses.replace(_COUNT, rules=(("parameter-count", "newest"),)),
        ("R1",),
    ),
    "two-rules": (
        dataclasses.replace(_COUNT, rules=(("x", "latest"), ("x", "tie-break"))),
        ("R15",),
    ),
    "grade-self": (_grades(Grade((0, 0), "compatible")), ("R15",)),
    "grade-range": (_grades(Grade((0, 2), "compatible")), ("R15",)),
    "grade-negative": (_grades(Grade((-1, 0), "compatible")), ("R15",)),
    "grade-twice": (
        _grades(Grade((0, 1), "compatible"), Grade((1, 0), "incompatible")),
        ("R15",),
    ),
    "grade-list": (_grades(Grade((0, 1), _BAD["grade"])), ("R1",)),
    "no-conclusion": (dataclasses.replace(_COUNT, no_conclusion="over-cap"), ("R15",)),
    "kind": (dataclasses.replace(_PAGE, kind="clash"), ("R15",)),
    "schema": (dataclasses.replace(_PAGE, schema="conflict/1"), ("R15",)),
    "rule-not-selection": (
        _with(_COUNT, 1, rule=v.CONCLUSION_SOLE_STATEMENT),
        ("candidate 1: R15",),
    ),
    "reason-not-no-claim": (
        _with(_COUNT, 1, reason=v.NO_CONCLUSION_DIFFERS),
        ("candidate 1: R15",),
    ),
    "rule-selected": (_with(_COUNT, 0, rule=_NC), ("candidate 0: R15",)),
    "reason-selected": (_with(_COUNT, 0, reason=_NEAR), ("candidate 0: R15",)),
    "rule-and-reason": (
        _with(_COUNT, 1, rule=_NC, reason=_NEAR),
        ("candidate 1: R15",),
    ),
}


def test_good_records_break_no_rule() -> None:
    """The record of conflict.md, a selection with a passed-over other
    party, and an other-party licence with no slot pass."""
    licence = dataclasses.replace(_PAGE, candidates=(_MIT, _APACHE, _HUB))
    assert not conflict_problems(_PAGE)
    assert not conflict_problems(_COUNT)
    assert not conflict_problems(licence)
    # A passed-over candidate with its selection rule, or its no-claim reason.
    assert not conflict_problems(_with(_COUNT, 1, rule=_NC))
    assert not conflict_problems(_with(_COUNT, 1, reason=_NEAR))


@pytest.mark.parametrize(
    "reason",
    [v.NO_CLAIM_SEVERAL_TEXTS, v.NO_CONCLUSION_DIFFERS, v.NO_CONCLUSION_NO_STATEMENT],
    ids=["no-claim", "own", "own-first"],
)
def test_no_conclusion_takes_a_no_claim_or_its_own_reason(reason: str) -> None:
    """R15: the key holds a source's no-claim reason or a conclusion's own."""
    assert not conflict_problems(dataclasses.replace(_COUNT, no_conclusion=reason))
    assert reason in v.NO_CONCLUSION_REASONS


def test_licence_slot_is_checked_for_a_licence_with_a_slot_only() -> None:
    """R14 needs a licence field and a slot: each condition alone."""
    other = _with(_PAGE, 0, asserter="other-party")
    assert not conflict_problems(dataclasses.replace(other, field="x"))
    no_slot = _with(other, 0, slot=None, status="passed-over")
    assert not conflict_problems(no_slot)


@pytest.mark.parametrize(
    ("record", "expected"), BAD_RECORDS.values(), ids=BAD_RECORDS.keys()
)
def test_bad_records_break_their_rule(
    record: ConflictRecord, expected: tuple[str, ...]
) -> None:
    """Each case breaks exactly the rules it names."""
    assert rules_of(conflict_problems(record)) == expected
