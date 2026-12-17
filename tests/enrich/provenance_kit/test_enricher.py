# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the Model Provenance Kit's runs become on a model: the claims
under ``base_model_match`` (``sbom-tool``, ``matched``, ``detected``, the
kit as ``Tool``), ``Agrees`` beside the card's base model, the conflict
record where they differ (the card first), the models to link, and the
source outcome of runs that gave no claim. The runner is a stand-in spec'd
on the real class; the reports are the captured ones.

See also: :mod:`tests.enrich.provenance_kit.test_report` (the reader) and
:mod:`tests.assemble.test_ai_weight_match` (the SBOM).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.field_conflict import conflict_candidates
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich.provenance_kit import BASE_FIELD, MATCH_FIELD, ProvenanceKitEnricher
from pitloom.enrich.provenance_kit._enricher import UNSUPPORTED_NOTE
from pitloom.enrich.provenance_kit._report import read_report
from pitloom.enrich.provenance_kit._runner import (
    FAILED_EXIT,
    FAILED_TIMEOUT,
    KitRunner,
    RunResult,
)
from pitloom.logging_config import CODE_ATTR
from tests._provenance_kit import capture, capture_json

_CONFIRMED = "scan-confirmed.json"
_NO_MATCH = "scan-base-not-in-database.json"
_COMPARED = "compare-finetune-confirmed.json"
_NOT_MATCHED = "compare-unrelated-not-matched.json"
_REFERENCE = "deep-signals-v2 sha256:" + "ab" * 32
_NOTE = "pipeline_score 1.0; identity_score 1.0; mfi_score 1.0"
_TOOL = "cisco-ai-provenance-kit 1.2.0"
_SHOWN = "ft/model.safetensors"


def _card_claim() -> ClaimEntry:
    return claims_entry(
        cm.Claim(
            field=BASE_FIELD,
            source=cm.SourceRef(
                label="README.md", kind=cm.KIND_CARD, location="#/base_model"
            ),
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
        )
    )


def _model(base: str | None = None, *, name: str = "ft") -> AiModelMetadata:
    model = AiModelMetadata(
        name=name,
        base_model=base,
        format_info=AiModelFormatInfo(
            file_name="model.safetensors",
            physical_path=_SHOWN,
            model_format=AiModelFormat.SAFETENSORS,
        ),
    )
    if base is not None:
        model.provenance[BASE_FIELD] = _card_claim()
    return model


def _scan(name: str = _CONFIRMED, **first: Any) -> RunResult:
    """The scan result of the capture *name*, its first match changed by
    *first* (a key of ``scores`` when the match has no such key)."""
    data = capture_json(name)
    match = data["matches"][0]
    for key, value in first.items():
        (match if key in match else match["scores"])[key] = value
    report = read_report(json.dumps(data).encode("utf-8"), "provenancekit scan ft")
    return RunResult("scan", report=report)


def _compare(name: str, base: str) -> RunResult:
    report = read_report(capture(name), f"provenancekit compare ft {base}", base=base)
    return RunResult("compare", base, report)


def _enrich(
    model: AiModelMetadata, *results: RunResult, **runner: Any
) -> tuple[Any, mock.Mock]:
    stub = mock.create_autospec(KitRunner, instance=True)
    stub.version = runner.get("version", "1.2.0")
    stub.unsupported = runner.get("unsupported", False)
    stub.reference = runner.get("reference", _REFERENCE)
    stub.results_for.return_value = list(results)
    result = ProvenanceKitEnricher(stub).enrich(model, model_dir=Path("ft"))
    stub.results_for.assert_called_once_with(model, Path("ft"))
    return result, stub


def _claims(model: AiModelMetadata) -> list[cm.Claim]:
    entry = model.provenance.get(MATCH_FIELD)
    if entry is None:
        return []
    assert isinstance(entry, ClaimEntry)
    for found in entry.claims:
        assert not cm.claim_problems(found)
    return list(entry.claims)


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str | None, str]]:
    return [
        (r.levelname, getattr(r, CODE_ATTR, None), r.getMessage())
        for r in caplog.records
        if r.levelno >= logging.INFO
    ]


def _warned(caplog: pytest.LogCaptureFixture) -> list[str | None]:
    return [code for level, code, _ in _said(caplog) if level == "WARNING"]


def test_a_confirmed_match_is_two_claims_of_the_tool(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    model = _model()
    result, _ = _enrich(model, _scan())
    weights, architecture = _claims(model)
    assert cm.claim_text(weights) == (
        "Source: model.safetensors | Kind: artifact-content | Asserter: sbom-tool | "
        f"Method: matched | Technique: weight-comparison | Tool: {_TOOL} | "
        f"Reference: {_REFERENCE} | Basis: detected | Value: gpt2 | Note: {_NOTE}"
    )
    assert cm.claim_text(architecture) == cm.claim_text(weights).replace(
        "weight-comparison", "architecture-comparison"
    )
    assert model.weight_matches == ["gpt2"] and model.base_model is None
    assert not model.base_model_conflicts and not model.source_outcome
    assert [(f.field, f.before, f.after, f.role) for f in result.fields] == [
        (f"{MATCH_FIELD}:gpt2", None, "gpt2", "detected")
    ] * 2
    assert [f.source for f in result.fields] == [
        cm.claim_text(weights),
        cm.claim_text(architecture),
    ]
    assert _said(caplog) == [
        (
            "INFO",
            None,
            f"FILE={_SHOWN}: 2 candidate(s) not confirmed by the weights for "
            "model ft; none recorded",
        )
    ]


@pytest.mark.parametrize(
    ("first", "techniques"),
    [
        ({}, ["weight-comparison", "architecture-comparison"]),
        ({"mfi_match_type": "soft_match"}, ["weight-comparison"]),
        ({"mfi_match_type": None}, ["weight-comparison"]),
        # Only A of "A and B" fails, then only B: never confirmed.
        ({"verification": "weights_only"}, []),
        ({"provenance_decision": "High-Confidence Match"}, []),
    ],
    ids=["exact", "soft", "no-kind", "not-verified", "not-decided"],
)
def test_a_technique_per_kind_of_agreement(
    first: dict[str, Any], techniques: list[str]
) -> None:
    model = _model()
    _enrich(model, _scan(**first))
    assert [c.technique for c in _claims(model)] == techniques
    assert model.weight_matches == (["gpt2"] if techniques else [])
    # An architecture-only match is no claim: the weights must confirm it.
    assert [o.outcome for o in model.source_outcome] == (
        [] if techniques else [cm.OUTCOME_INCONCLUSIVE]
    )


@pytest.mark.parametrize(
    ("runner", "tool", "note", "reference"),
    [
        ({}, _TOOL, _NOTE, _REFERENCE),
        ({"version": None}, "cisco-ai-provenance-kit", _NOTE, _REFERENCE),
        (
            {"version": "1.3.0", "unsupported": True},
            "cisco-ai-provenance-kit 1.3.0",
            f"{_NOTE}; {UNSUPPORTED_NOTE}",
            _REFERENCE,
        ),
        ({"reference": None}, _TOOL, _NOTE, None),
    ],
    ids=["tested", "no-version", "unsupported", "no-reference"],
)
def test_the_kit_s_version_and_reference_set_are_on_each_claim(
    runner: dict[str, Any], tool: str, note: str, reference: str | None
) -> None:
    model = _model()
    _enrich(model, _scan(), **runner)
    for found in _claims(model):
        assert (found.tool, found.note, found.reference) == (tool, note, reference)


def test_null_scores_leave_no_note() -> None:
    model = _model()
    _enrich(model, _scan(pipeline_score=None, identity_score=None, mfi_score=None))
    assert [c.note for c in _claims(model)] == [None, None]


_AGREES = (
    cm.Agreeing(
        source="README.md",
        kind=cm.KIND_CARD,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    ),
)


def test_a_match_that_is_the_declared_base_agrees_with_the_card() -> None:
    """The family id ties the kit's short name to the declared owner: the
    claims point at the card's, which stands; nothing is linked twice."""
    model = _model("openai-community/gpt2")
    card = model.provenance[BASE_FIELD]
    _enrich(model, _scan())
    assert [(c.agrees, c.value) for c in _claims(model)] == [(_AGREES, "gpt2")] * 2
    assert not model.weight_matches and not model.base_model_conflicts
    assert model.base_model == "openai-community/gpt2"
    assert model.provenance[BASE_FIELD] is card


def test_a_match_that_is_another_model_is_a_conflict_with_the_card_first(
    caplog: pytest.LogCaptureFixture,
) -> None:
    model = _model("acme/other")
    card = model.provenance[BASE_FIELD]
    _enrich(model, _scan())
    weights, _ = _claims(model)
    assert weights.agrees == ()
    assert model.weight_matches == ["gpt2"]
    assert model.base_model == "acme/other" and model.provenance[BASE_FIELD] is card
    assert conflict_candidates(model.base_model_conflicts) == [
        {"value": "acme/other", "role": "declared", "source": card},
        {"value": "gpt2", "role": "declared", "source": claims_entry(weights)},
    ]
    assert _said(caplog)[0] == (
        "WARNING",
        "base-model-conflict",
        f"FILE={_SHOWN}: model ft shares weights with gpt2, which is not "
        "declared base model acme/other; both kept",
    )
    assert _warned(caplog) == ["base-model-conflict"]


def test_a_short_name_that_cannot_be_told_from_the_base_is_linked_only(
    caplog: pytest.LogCaptureFixture,
) -> None:
    model = _model("someone/gpt2")
    _enrich(model, _scan())
    assert [c.agrees for c in _claims(model)] == [(), ()]
    assert model.weight_matches == ["gpt2"] and not model.base_model_conflicts
    assert _warned(caplog) == ["base-model-ambiguous"]


def test_a_compare_agrees_with_the_card_and_adds_no_second_value() -> None:
    base = "distilbert/distilgpt2"
    model = _model(base)
    result, _ = _enrich(model, _compare(_COMPARED, base))
    (only,) = _claims(model)
    assert cm.claim_text(only) == (
        "Source: model.safetensors | Kind: artifact-content | Asserter: sbom-tool | "
        f"Method: matched | Tool: {_TOOL} | Basis: detected | Agrees: README.md | "
        "Note: pipeline_score 0.8293; identity_score 0.8293; mfi_score 1.0"
    )
    assert (only.value, only.technique, only.reference) == (None, None, None)
    assert not model.weight_matches and not model.base_model_conflicts
    assert [(f.field, f.after) for f in result.fields] == [
        (f"{MATCH_FIELD}:{base}", base)
    ]


def test_a_compare_beside_no_claim_of_the_card_names_the_model() -> None:
    """A base model whose entry keeps no claim: nothing to agree with, so
    the claim states the model itself."""
    base = "distilbert/distilgpt2"
    model = _model(base)
    del model.provenance[BASE_FIELD]
    _enrich(model, _compare(_COMPARED, base))
    (only,) = _claims(model)
    assert (only.value, only.agrees) == (base, ())


def test_a_scan_and_a_compare_of_one_base_are_each_recorded() -> None:
    base = "openai-community/gpt2"
    model = _model(base)
    _enrich(model, _scan(), _compare(_COMPARED, base))
    assert [(c.technique, c.value, c.agrees) for c in _claims(model)] == [
        ("weight-comparison", "gpt2", _AGREES),
        ("architecture-comparison", "gpt2", _AGREES),
        (None, None, _AGREES),
    ]
    assert not model.weight_matches


def test_a_compare_the_weights_rule_out_is_said_and_the_card_stands(
    caplog: pytest.LogCaptureFixture,
) -> None:
    base = "distilbert/distilgpt2"
    model = _model(base)
    result, _ = _enrich(model, _scan(_NO_MATCH), _compare(_NOT_MATCHED, base))
    assert not _claims(model) and not result.fields
    assert model.base_model == base and not model.base_model_conflicts
    assert [(lvl, code, text) for lvl, code, text in _said(caplog) if code] == [
        (
            "WARNING",
            "base-model-conflict",
            f"FILE={_SHOWN}: model ft does not share weights with declared base "
            f"model {base}; declared base model kept",
        )
    ]
    (outcome,) = model.source_outcome
    assert cm.outcome_string(outcome) == (
        "Source: model.safetensors | Kind: artifact-content | Outcome: "
        "inconclusive | Reason: no-match | Note: cisco-ai-provenance-kit scan; "
        "cisco-ai-provenance-kit compare"
    )


@pytest.mark.parametrize(
    ("results", "outcome", "reason", "note"),
    [
        (
            [_scan(_NO_MATCH)],
            cm.OUTCOME_INCONCLUSIVE,
            cm.NO_CLAIM_NO_MATCH,
            "cisco-ai-provenance-kit scan",
        ),
        (
            [RunResult("scan", failure=FAILED_TIMEOUT)],
            cm.OUTCOME_FAILED,
            cm.REASON_TOOL_INCOMPATIBLE,
            f"cisco-ai-provenance-kit scan: {FAILED_TIMEOUT}",
        ),
        (
            [_scan(_NO_MATCH), RunResult("compare", "a/b", failure=FAILED_EXIT)],
            cm.OUTCOME_FAILED,
            cm.REASON_TOOL_INCOMPATIBLE,
            "cisco-ai-provenance-kit scan; cisco-ai-provenance-kit compare: "
            f"{FAILED_EXIT}",
        ),
    ],
    ids=["no-match", "failed", "one-failed"],
)
def test_runs_that_gave_no_claim_leave_one_source_outcome(
    results: list[RunResult], outcome: str, reason: str, note: str
) -> None:
    model = _model()
    result, _ = _enrich(model, *results)
    assert not result.fields and MATCH_FIELD not in model.provenance
    (found,) = model.source_outcome
    assert not cm.outcome_problems(found)
    assert (found.outcome, found.reason, found.note) == (outcome, reason, note)
    assert (found.source.label, found.source.kind) == (
        "model.safetensors",
        cm.KIND_ARTIFACT_CONTENT,
    )


def test_a_claim_beside_a_failed_run_leaves_no_outcome() -> None:
    model = _model()
    _enrich(model, _scan(), RunResult("compare", "a/b", failure=FAILED_EXIT))
    assert len(_claims(model)) == 2 and not model.source_outcome


def test_a_model_the_kit_does_not_read_is_left_as_it_is() -> None:
    model = _model()
    result, _ = _enrich(model)
    assert not result.fields and not model.provenance
    assert not model.source_outcome and not model.weight_matches


@pytest.mark.parametrize(
    "stated",
    ["a|b\n\x1b[31m::error::", "--trust-remote-code", "owner/../name", "o/n e"],
    ids=["control", "option", "dot-dot", "space"],
)
def test_a_match_named_by_no_hub_id_is_not_recorded(
    caplog: pytest.LogCaptureFixture, stated: str
) -> None:
    """The kit's text names a package and a relationship: only a Hub id
    may. One line, which does not repeat the name."""
    model = _model()
    _enrich(model, _scan(model_id=stated))
    assert not _claims(model) and not model.weight_matches
    ((level, code, text),) = [said for said in _said(caplog) if said[1]]
    assert (level, code) == ("WARNING", "base-model-ambiguous")
    assert "no Hugging Face model id; match not recorded" in text
    assert stated not in text and "\n" not in text


@pytest.mark.parametrize("name", ["gpt2", "GPT2"], ids=["same", "other-case"])
def test_a_match_naming_the_model_itself_is_nothing(
    caplog: pytest.LogCaptureFixture, name: str
) -> None:
    model = _model(name=name)
    _enrich(model, _scan())
    assert not _claims(model) and not model.weight_matches
    assert _warned(caplog) == []


def test_a_model_matched_twice_is_named_once() -> None:
    data = capture_json(_CONFIRMED)
    data["matches"][1] = {**data["matches"][0], "model_id": "GPT2"}
    report = read_report(json.dumps(data).encode("utf-8"), "run")
    model = _model("acme/other")
    _enrich(model, RunResult("scan", report=report))
    assert [c.value for c in _claims(model)] == ["gpt2", "gpt2"]
    assert model.weight_matches == ["gpt2"]


def test_the_first_differing_match_is_the_conflict_s_other_side() -> None:
    data = capture_json(_CONFIRMED)
    data["matches"][1] = {**data["matches"][0], "model_id": "acme/second"}
    report = read_report(json.dumps(data).encode("utf-8"), "run")
    model = _model("acme/other")
    _enrich(model, RunResult("scan", report=report))
    assert model.weight_matches == ["gpt2", "acme/second"]
    assert [c["value"] for c in conflict_candidates(model.base_model_conflicts)] == [
        "acme/other",
        "gpt2",
    ]


def test_the_config_line_names_declared_and_observed(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A warning only: the model's own statement stands, nothing of it is
    recorded."""
    report = read_report(
        capture("compare-config-inconsistent.json"), "run", base="acme/base"
    )
    model = _model("acme/base")
    _enrich(model, RunResult("compare", "acme/base", report))
    ((level, code, text),) = [said for said in _said(caplog) if said[1]]
    assert (level, code) == ("WARNING", "model-config-conflict")
    assert text == (
        f"FILE={_SHOWN}: model ft states config values its weights contradict: "
        "vocab_size declared 32000 observed 50257, num_hidden_layers declared 12 "
        "observed 6; declared values kept"
    )
    assert not _claims(model)
