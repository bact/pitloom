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

See also: :mod:`tests.enrich.provenance_kit.test_enricher_unrecorded` (a
confirmed match that is not recorded), :mod:`tests._kit_enrich` (the
stand-in), :mod:`tests.enrich.provenance_kit.test_report` (the reader) and
:mod:`tests.assemble.test_ai_weight_match` (the SBOM).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.base_model_caller import mark_read
from pitloom.core.claim.outcome_names import REASON_TOOL_FAILED
from pitloom.core.field_conflict import conflict_candidates
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich.provenance_kit import BASE_FIELD, MATCH_FIELD
from pitloom.enrich.provenance_kit._enricher import UNSUPPORTED_NOTE
from pitloom.enrich.provenance_kit._report import read_report
from pitloom.enrich.provenance_kit._runner import (
    FAILED_EXIT,
    FAILED_TIMEOUT,
    RunResult,
)
from tests._kit_enrich import ARCH_NOTE as _ARCH_NOTE
from tests._kit_enrich import CONFIRMED as _CONFIRMED
from tests._kit_enrich import REFERENCE as _REFERENCE
from tests._kit_enrich import SHOWN as _SHOWN
from tests._kit_enrich import WEIGHT_NOTE as _NOTE
from tests._kit_enrich import compare_result as _compare
from tests._kit_enrich import enrich_with as _enrich
from tests._kit_enrich import kit_claims as _claims
from tests._kit_enrich import kit_model as _model
from tests._kit_enrich import said as _said
from tests._kit_enrich import scan_result as _scan
from tests._provenance_kit import capture, capture_json

_NO_MATCH = "scan-base-not-in-database.json"
_COMPARED = "compare-finetune-confirmed.json"
_NOT_MATCHED = "compare-unrelated-not-matched.json"
_TOOL = "cisco-ai-provenance-kit 1.2.0"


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
    # Each claim states the scores of its own technique, and no other's.
    assert cm.claim_text(architecture) == cm.claim_text(weights).replace(
        "weight-comparison", "architecture-comparison"
    ).replace(_NOTE, _ARCH_NOTE)
    assert model.weight_matches == ["gpt2"] and model.base_models is None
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
    ("runner", "tool", "noted", "reference"),
    [
        ({}, _TOOL, "", _REFERENCE),
        ({"version": None}, "cisco-ai-provenance-kit", "", _REFERENCE),
        (
            {"version": "1.3.0", "unsupported": True},
            "cisco-ai-provenance-kit 1.3.0",
            f"; {UNSUPPORTED_NOTE}",
            _REFERENCE,
        ),
        ({"reference": None}, _TOOL, "", None),
    ],
    ids=["tested", "no-version", "unsupported", "no-reference"],
)
def test_the_kit_s_version_and_reference_set_are_on_each_claim(
    runner: dict[str, Any], tool: str, noted: str, reference: str | None
) -> None:
    model = _model()
    _enrich(model, _scan(), **runner)
    weights, architecture = _claims(model)
    assert (weights.note, architecture.note) == (_NOTE + noted, _ARCH_NOTE + noted)
    for found in (weights, architecture):
        assert (found.tool, found.reference) == (tool, reference)


def test_a_compare_claim_states_every_score() -> None:
    """Of no technique: the one claim of the run holds them all."""
    model = _model("openai-community/gpt2")
    _enrich(model, _compare(_COMPARED, "openai-community/gpt2"))
    (found,) = _claims(model)
    assert found.technique is None
    assert [part.split()[0] for part in (found.note or "").split("; ")] == [
        "pipeline_score",
        "identity_score",
        "mfi_score",
    ]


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
    assert model.base_models == ["openai-community/gpt2"]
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
    assert model.base_models == ["acme/other"] and model.provenance[BASE_FIELD] is card
    assert conflict_candidates(model.base_model_conflicts) == [
        {"value": "acme/other", "role": "declared", "source": card},
        {"value": "gpt2", "role": "detected", "source": claims_entry(weights)},
    ]
    assert _said(caplog)[0] == (
        "WARNING",
        "base-model-conflict",
        f"FILE={_SHOWN}: model ft shares weights with gpt2, none of its "
        "declared base models; both kept, acme/other first",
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


def test_a_compare_agrees_with_the_card_and_names_the_base_it_ran_with() -> None:
    """One claim shape: ``Value`` on every compare claim, one base model
    declared too (#761, question 9)."""
    base = "distilbert/distilgpt2"
    model = _model(base)
    result, _ = _enrich(model, _compare(_COMPARED, base))
    (only,) = _claims(model)
    assert cm.claim_text(only) == (
        "Source: model.safetensors | Kind: artifact-content | Asserter: sbom-tool | "
        f"Method: matched | Tool: {_TOOL} | Basis: detected | Agrees: README.md | "
        f"Value: {base} | "
        "Note: pipeline_score 0.8293; identity_score 0.8293; mfi_score 1.0"
    )
    assert (only.value, only.technique, only.reference) == (base, None, None)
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
    mark_read(model)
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
        (None, base, _AGREES),
    ]
    assert not model.weight_matches


def test_a_compare_the_weights_rule_out_is_said_and_the_card_stands(
    caplog: pytest.LogCaptureFixture,
) -> None:
    base = "distilbert/distilgpt2"
    model = _model(base)
    result, _ = _enrich(model, _scan(_NO_MATCH), _compare(_NOT_MATCHED, base))
    assert not _claims(model) and not result.fields
    assert model.base_models == [base] and not model.base_model_conflicts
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
            REASON_TOOL_FAILED,
            f"cisco-ai-provenance-kit scan: {FAILED_TIMEOUT}",
        ),
        (
            [_scan(_NO_MATCH), RunResult("compare", "a/b", failure=FAILED_EXIT)],
            cm.OUTCOME_FAILED,
            REASON_TOOL_FAILED,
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


def test_a_claim_beside_a_failed_run_keeps_the_run_s_outcome() -> None:
    """Owner ruling 2026-12-21 (slice-8 point 4): the claims stay, and the
    failed run has its own outcome."""
    model = _model()
    _enrich(model, _scan(), RunResult("compare", "a/b", failure=FAILED_EXIT))
    assert len(_claims(model)) == 2
    assert [o.reason for o in model.source_outcome] == [REASON_TOOL_FAILED]


def test_a_model_the_kit_does_not_read_is_left_as_it_is() -> None:
    model = _model()
    result, _ = _enrich(model)
    assert not result.fields and not model.provenance
    assert not model.source_outcome and not model.weight_matches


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
