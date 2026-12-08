# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the rules of the claim model that code can check: one claim
(R1, R3, R4, R6 to R13, R16 and the one-``Tool`` rule), a source's outcome
(R10, R12) and the vocabularies (R1, R2).

Each case asserts the exact rules broken, so a case breaks the one rule it
names and no other.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._check`, ``test_check_conflict.py``
(a conflict record, R14, R15), ``test_defaults.py``.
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
    is_kebab_case,
    outcome_problems,
    vocabulary_problems,
)
from pitloom.core.claim._defaults import FIELD_DEFAULTS
from pitloom.core.claim._records import (
    ChangeSteps,
    Claim,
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
_BAD: dict[str, Any] = {"kind": "website", "change": "renamed"}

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
    "license-name": dataclasses.replace(
        ORIG, method="parsed", technique="license-name", tool=_TOOL
    ),
    "license-name-change-tool": dataclasses.replace(
        ORIG,
        method="parsed",
        technique="license-name",
        change=ChangeSteps(written="MIT License", kinds=("respelled",), tool=_TOOL),
    ),
    "expanded-claim-tool": dataclasses.replace(
        ORIG, tool=_TOOL, change=ChangeSteps(kinds=("expanded",))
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
    "license-name-no-tool": (
        GOOD_CLAIMS["license-name"],
        {"tool": None},
        ("R9",),
    ),
    "respelled-no-tool": (
        GOOD_CLAIMS["respelled"],
        {"change": ChangeSteps(written="apache 2", kinds=("respelled",))},
        ("R9",),
    ),
    "expanded-no-tool": (
        GOOD_CLAIMS["expanded-claim-tool"],
        {"tool": None},
        ("R9",),
    ),
    "empty-change": (ORIG, {"change": ChangeSteps()}, ("R13",)),
    "empty-change-tool": (ORIG, {"change": ChangeSteps(tool=_TOOL)}, ("R13",)),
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
        {
            "change": ChangeSteps(
                written="x", kinds=("respelled", "respelled"), tool=_TOOL
            )
        },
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


def test_r8_names_the_cause_of_a_technique_it_refuses() -> None:
    """R8: a technique with no Method and an unregistered one each give their
    own problem, so the two branches cannot be swapped."""
    no_method = claim_problems(dataclasses.replace(AGENT, technique="list-split"))
    unregistered = claim_problems(dataclasses.replace(HASH, technique="magic-guess"))
    assert len(no_method) == 1 and "no Method has no Technique" in no_method[0]
    assert len(unregistered) == 1 and "is not registered" in unregistered[0]


def test_a_tool_on_the_change_only_carries_a_licence_name() -> None:
    """R9: the change's Tool is the one Tool of a ``license-name`` claim."""
    claim = dataclasses.replace(
        GOOD_CLAIMS["license-name"],
        tool=None,
        change=ChangeSteps(kinds=("form",), tool=_TOOL),
    )
    assert not claim_problems(claim)
