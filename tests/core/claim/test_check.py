# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the rules of the claim model that code can check: one claim
(R1, R3, R4, R6 to R13, R16 and the one-``Tool`` rule), a source's outcome
(R10, R12) and the vocabularies (R1, R2).

Each case asserts the exact problem codes, so a case breaks the one rule it
names and no other.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._check`, ``test_check_conflict.py``
(a conflict record, R14, R15), ``test_defaults.py``.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from pitloom.core.claim import _check_vocabulary
from pitloom.core.claim import _vocab as v
from pitloom.core.claim import _vocab_outcome as vo
from pitloom.core.claim._check import (
    SHARED_WORDS,
    claim_problems,
    default_problems,
    is_kebab_case,
    outcome_problems,
    vocabulary_problems,
)
from pitloom.core.claim._defaults import FIELD_DEFAULTS
from pitloom.core.claim._problems import ClaimProblem
from pitloom.core.claim._records import (
    ChangeSteps,
    Claim,
    SourceOutcome,
    SourceRef,
)

_TOOL = "licenseid 0.10.1"
_MANIFEST = SourceRef(label="pyproject.toml", kind="manifest", location="license")
_LICENSE = SourceRef(label="LICENSE", kind="package-file")
_LINKED = SourceRef(label="https://example.org/l", kind="linked-document")
_MODEL = SourceRef(label="model.gguf", kind="artifact-content")
# A name in Unicode form NFD: "e" then a combining acute accent.
_NFD = "cafe\u0301.py"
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
NOT_MEASURED = dataclasses.replace(
    HASH, basis="not-measured", reason="over-dataset-hash-size"
)


def codes_of(problems: tuple[ClaimProblem, ...]) -> tuple[str, ...]:
    """The codes of *problems*, in order."""
    return tuple(problem.code for problem in problems)


GOOD_CLAIMS = {
    "orig": ORIG,
    "match": MATCH,
    "hash": HASH,
    "agent": AGENT,
    "not-measured": NOT_MEASURED,
    # derived from what the file states: Pitloom's work, the file's word
    "derived-from-stated": dataclasses.replace(
        HASH, field="parameter_count", technique="tensor-element-sum", basis="declared"
    ),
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
    "asserter-list": (ORIG, {"asserter": "Originator"}, ("value-not-in-list",)),
    "basis-reserved": (ORIG, {"basis": "withheld"}, ("value-not-in-list",)),
    "method-list": (ORIG, {"method": "guessed"}, ("value-not-in-list",)),
    "kind-list": (
        ORIG,
        {"source": SourceRef(label="x", kind=_BAD["kind"])},
        ("value-not-in-list",),
    ),
    "technique-case": (
        ORIG,
        {"technique": "File_Directive"},
        (
            "technique-not-kebab",
            "technique-unregistered",
        ),
    ),
    "rule-list": (ORIG, {"rule": "newest"}, ("rule-unknown",)),
    "change-list": (
        ORIG,
        {"change": ChangeSteps(kinds=(_BAD["change"],))},
        ("value-not-in-list",),
    ),
    "no-asserter": (ORIG, {"asserter": None}, ("facet-missing",)),
    "no-basis": (ORIG, {"basis": None}, ("facet-missing",)),
    "read-written": (ORIG, {"method": "read"}, ("method-read-written",)),
    "orig-measured": (ORIG, {"basis": "measured"}, ("basis-tool-only",)),
    "other-lower": (
        ORIG,
        {"asserter": "other-party", "basis": "lower-bound", "budget": "9"},
        ("basis-tool-only",),
    ),
    # sbom-tool has declared for a derived value only: not for a match, a
    # value it composed, or one with no method
    "tool-declared-matched": (
        dataclasses.replace(MATCH, asserter="sbom-tool", basis="detected"),
        {"basis": "declared"},
        ("tool-declared",),
    ),
    "tool-declared-synthesized": (
        Claim(
            field="name", asserter="sbom-tool", method="synthesized", basis="inferred"
        ),
        {"basis": "declared"},
        ("tool-declared",),
    ),
    "tool-declared-no-method": (
        dataclasses.replace(HASH, method=None, technique=None),
        {"basis": "declared"},
        ("tool-declared",),
    ),
    "agent-declared": (AGENT, {"basis": "declared"}, ("asserter-basis-pair",)),
    "author-detected": (
        AGENT,
        {"asserter": "sbom-author", "basis": "detected"},
        ("asserter-basis-pair",),
    ),
    "orig-inferred": (ORIG, {"basis": "inferred"}, ("asserter-basis-pair",)),
    "tool-by-method": (HASH, {"basis": "inferred"}, ("tool-basis-by-method",)),
    "agent-method": (AGENT, {"method": "parsed"}, ("method-not-allowed",)),
    "author-method": (
        AGENT,
        {"asserter": "sbom-author", "method": "derived"},
        ("method-not-allowed",),
    ),
    "orig-derived": (ORIG, {"method": "derived"}, ("asserter-not-tool",)),
    "orig-match-type": (MATCH, {"technique": "content-type"}, ("asserter-not-tool",)),
    "orig-match-linked": (MATCH, {"source": _LINKED}, ("asserter-not-tool",)),
    "other-match": (MATCH, {"asserter": "other-party"}, ("asserter-not-tool",)),
    "stand-in": (
        HASH,
        {"method": "synthesized", "basis": "inferred", "technique": "stand-in-root"},
        ("technique-stand-in",),
    ),
    "agent-technique": (
        AGENT,
        {"technique": "list-split"},
        ("technique-without-method",),
    ),
    "unregistered": (HASH, {"technique": "magic-guess"}, ("technique-unregistered",)),
    "wrong-class": (HASH, {"technique": "license-text"}, ("technique-wrong-class",)),
    "read-class": (ORIG, {"technique": "list-split"}, ("technique-wrong-class",)),
    "matched-no-tool": (MATCH, {"tool": None}, ("tool-missing-matched",)),
    "license-name-no-tool": (
        GOOD_CLAIMS["license-name"],
        {"tool": None},
        ("tool-missing-license-name",),
    ),
    "respelled-no-tool": (
        GOOD_CLAIMS["respelled"],
        {"change": ChangeSteps(written="apache 2", kinds=("respelled",))},
        ("tool-missing-change",),
    ),
    "expanded-no-tool": (
        GOOD_CLAIMS["expanded-claim-tool"],
        {"tool": None},
        ("tool-missing-change",),
    ),
    "empty-change": (ORIG, {"change": ChangeSteps()}, ("change-empty",)),
    "empty-change-tool": (ORIG, {"change": ChangeSteps(tool=_TOOL)}, ("change-empty",)),
    "tool-differs": (
        MATCH,
        {"change": ChangeSteps(kinds=("expanded",), tool="x==1")},
        ("tool-differs",),
    ),
    "no-kind": (ORIG, {"source": SourceRef(label="pyproject.toml")}, ("kind-missing",)),
    "location-one-key": (
        ORIG,
        {"source": SourceRef(label="m", kind="manifest", location=("k",))},
        ("location-not-several",),
    ),
    "listed-same": (
        ORIG,
        {"source": SourceRef(label="a.py", kind="manifest", listed="a.py")},
        ("listed-same-as-source",),
    ),
    "listed-other-name": (
        ORIG,
        {"source": SourceRef(label="a.py", kind="manifest", listed="b.py")},
        ("listed-not-of-source",),
    ),
    "listed-of-unnormalised-source": (
        ORIG,
        {"source": SourceRef(label=_NFD, kind="manifest", listed=_NFD)},
        ("listed-same-as-source",),
    ),
    "no-source-orig": (ORIG, {"source": None}, ("source-missing",)),
    "no-source-derived": (HASH, {"source": None}, ("source-missing",)),
    "no-source-root-of-other": (
        HASH,
        {"source": None, "technique": "merkle-root", "asserter": "other-party"},
        ("basis-tool-only", "asserter-not-tool", "source-missing"),
    ),
    "no-source-other": (
        ORIG,
        {
            "source": None,
            "asserter": "other-party",
            "method": "synthesized",
            "basis": "inferred",
        },
        (
            "asserter-not-tool",
            "source-missing",
        ),
    ),
    "lower-no-budget": (HASH, {"basis": "lower-bound"}, ("budget-missing",)),
    "lower-value": (
        HASH,
        {"basis": "lower-bound", "budget": "9", "value": "3"},
        ("value-not-allowed",),
    ),
    "not-measured-value": (NOT_MEASURED, {"value": "3"}, ("value-not-allowed",)),
    "reason-declared": (
        ORIG,
        {"reason": "over-dataset-hash-size"},
        ("reason-not-allowed",),
    ),
    "not-measured-no-reason": (NOT_MEASURED, {"reason": None}, ("reason-missing",)),
    "not-measured-no-claim-reason": (
        NOT_MEASURED,
        {"reason": "several-texts"},
        ("reason-unknown",),
    ),
    "written-form": (
        ORIG,
        {"change": ChangeSteps(written="mit", kinds=("form",))},
        ("written-form-only",),
    ),
    "written-no-kind": (
        ORIG,
        {"change": ChangeSteps(written="mit")},
        ("written-form-only",),
    ),
    "change-repeated": (
        ORIG,
        {
            "change": ChangeSteps(
                written="x", kinds=("respelled", "respelled"), tool=_TOOL
            )
        },
        ("change-repeated",),
    ),
    "written-matched": (
        MATCH,
        {"change": ChangeSteps(written="x", kinds=("expanded",))},
        ("written-matched",),
    ),
    "reference-on-a-read-value": (
        ORIG,
        {"reference": "deep-signals-v2 sha256:00"},
        ("reference-not-matched",),
    ),
    "reference-on-a-derived-value": (
        HASH,
        {"reference": "deep-signals-v2 sha256:00"},
        ("reference-not-matched",),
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
    assert codes_of(claim_problems(dataclasses.replace(base, **changes))) == expected


def test_a_default_has_no_source_and_still_breaks_the_other_rules() -> None:
    """``default_problems`` leaves ``source-missing`` out, only."""
    default = dataclasses.replace(HASH, source=None)
    assert codes_of(claim_problems(default)) == ("source-missing",)
    assert not default_problems(default)
    broken = dataclasses.replace(default, method=v.READ)
    assert "source-missing" in codes_of(claim_problems(broken))
    rest = default_problems(broken)
    assert rest
    assert "source-missing" not in codes_of(rest)
    assert "method-read-written" in codes_of(rest)


@pytest.mark.parametrize(
    ("outcome", "reason", "kind", "expected"),
    [
        ("used", None, "registry", ()),
        ("refused", "over-dataset-hash-size", "registry", ()),
        ("failed", "download-timeout", "repository", ()),
        ("inconclusive", "several-texts", "package-file", ()),
        ("used", "over-dataset-hash-size", "registry", ("reason-not-allowed",)),
        ("unavailable", None, "registry", ("outcome-unavailable",)),
        ("failed", None, "registry", ("reason-not-of-outcome",)),
        (
            "inconclusive",
            "over-dataset-hash-size",
            "registry",
            ("reason-not-of-outcome",),
        ),
        ("refused", "several-texts", "registry", ("reason-not-of-outcome",)),
        ("used", None, None, ("kind-missing",)),
    ],
    ids=["used", "refused", "failed", "inconclusive", "used-reason", "unavailable"]
    + ["no-reason", "wrong-list", "wrong-list-2", "no-kind"],
)
def test_outcome_problems(
    outcome: vo.Outcome,
    reason: str | None,
    kind: v.SourceKind | None,
    expected: tuple[str, ...],
) -> None:
    """R12: an outcome's reason by outcome; R10: its source's kind."""
    record = SourceOutcome(
        source=SourceRef(label="s", kind=kind), outcome=outcome, reason=reason
    )
    assert codes_of(outcome_problems(record)) == expected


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
        ({"a": ("ok", "Foo")}, (("vocabulary-not-kebab", "a[1]"),)),
        ({"b": ("y", "x"), "a": ("x",)}, (("value-in-two-lists", "a[0]"),)),
        (
            {"b": ("tie-break",), "a": ("x", "tie")},
            (("value-is-word-of-other", "a[1]"),),
        ),
        ({"a": ("tie", "tie-break")}, ()),
        ({"a": ("caller",), "b": ("caller-frame",)}, ()),
    ],
    ids=["case", "value", "word", "same-vocabulary", "shared"],
)
def test_vocabulary_problems(
    vocabularies: dict[str, tuple[str, ...]], expected: tuple[tuple[str, str], ...]
) -> None:
    """R1 per value; R2 across vocabularies only, with the allow-list; a
    problem is at the value's place in the first vocabulary by name."""
    found = vocabulary_problems(vocabularies)
    assert tuple((p.code, p.place) for p in found) == expected


@pytest.mark.parametrize("word", sorted(SHARED_WORDS))
def test_every_shared_word_is_needed(
    word: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R2: the allow-list holds no word the vocabularies do not share."""
    rest = {key: note for key, note in SHARED_WORDS.items() if key != word}
    monkeypatch.setattr(_check_vocabulary, "SHARED_WORDS", rest)
    problems = vocabulary_problems()
    assert codes_of(problems) == ("value-is-word-of-other",)
    name, index = problems[0].place.rstrip("]").split("[")
    assert v.VOCABULARIES[name][int(index)] == word


def test_r8_names_the_cause_of_a_technique_it_refuses() -> None:
    """R8: a technique with no Method and an unregistered one each give their
    own problem, so the two branches cannot be swapped."""
    no_method = claim_problems(dataclasses.replace(AGENT, technique="list-split"))
    unregistered = claim_problems(dataclasses.replace(HASH, technique="magic-guess"))
    assert codes_of(no_method) == ("technique-without-method",)
    assert codes_of(unregistered) == ("technique-unregistered",)


def test_a_tool_on_the_change_only_carries_a_licence_name() -> None:
    """R9: the change's Tool is the one Tool of a ``license-name`` claim."""
    claim = dataclasses.replace(
        GOOD_CLAIMS["license-name"],
        tool=None,
        change=ChangeSteps(kinds=("form",), tool=_TOOL),
    )
    assert not claim_problems(claim)
