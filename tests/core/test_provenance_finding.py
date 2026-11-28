# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Model Provenance Kit record: what is confirmed, how a kit reference is
compared with a declared base model, and the lineage rule every assembler
and the enricher share.

See also: :mod:`tests.enrich.provenance_kit.test_enricher`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model import BaseModelReference
from pitloom.core.provenance_finding import (
    KitCandidate,
    KitFinding,
    KitModel,
    KitReport,
    attach_finding,
    candidate_lineage,
    kit_references,
    reference_verdict,
)

_GPT2 = KitModel("gpt2", family_id="openaicommunity--gpt")


def _candidate(
    other: KitModel = _GPT2,
    verification: str | None = "weights_agree",
    decision: str | None = "Confirmed Match",
) -> KitCandidate:
    return KitCandidate(other, {}, verification=verification, decision=decision)


@pytest.mark.parametrize(
    ("verification", "decision", "confirmed"),
    [
        ("weights_agree", "Confirmed Match", True),
        ("weights_only", "Confirmed Match", False),  # only the verification fails
        ("weights_agree", "High-Confidence Match", False),  # only the decision
        ("unverified", "Metadata Match (unverified)", False),
        (None, None, False),
    ],
)
def test_confirmed_needs_both(
    verification: str | None, decision: str | None, confirmed: bool
) -> None:
    assert (
        _candidate(verification=verification, decision=decision).confirmed is confirmed
    )


@pytest.mark.parametrize(
    ("other", "declared", "verdict"),
    [
        (KitModel("distilbert/distilgpt2"), "DistilBERT/DistilGPT2", "same"),
        (KitModel("distilbert/distilgpt2"), "openai-community/gpt2", "different"),
        (_GPT2, "openai-community/gpt2", "same"),
        (_GPT2, "gpt2", "same"),
        (_GPT2, "https://huggingface.co/openai-community/gpt2", "same"),
        (_GPT2, "someone/gpt2", "undecided"),  # the family names another owner
        (KitModel("gpt2"), "openai-community/gpt2", "undecided"),  # no family id
        (_GPT2, "distilbert/distilgpt2", "different"),
        (KitModel("hf/hub/models--a--b/snapshots/c"), "a/b", "undecided"),  # a path
    ],
)
def test_reference_verdict(other: KitModel, declared: str, verdict: str) -> None:
    assert reference_verdict(other, declared) == verdict


_DECLARED = [
    BaseModelReference("distilbert/distilgpt2"),
    BaseModelReference("openai-community/gpt2"),
]


@pytest.mark.parametrize(
    ("other", "declared", "own", "kind", "base", "undecided"),
    [
        (_GPT2, _DECLARED, None, "corroborates", "openai-community/gpt2", False),
        (_GPT2, None, None, "shares", None, False),
        (_GPT2, [], None, "shares", None, False),
        (
            _GPT2,
            [BaseModelReference("someone/gpt2")],
            None,
            "shares",
            "someone/gpt2",
            True,
        ),
        (_GPT2, None, "openai-community/gpt2", "self", None, False),
        (KitModel("../models--a--b"), _DECLARED, None, "local", None, False),
    ],
    ids=["declared", "none-declared", "empty", "short-name", "self", "local"],
)
def test_candidate_lineage(
    other: KitModel,
    declared: list[BaseModelReference] | None,
    own: str | None,
    kind: str,
    base: str | None,
    undecided: bool,
) -> None:
    lineage = candidate_lineage(_candidate(other), declared, own)
    assert lineage.kind == kind
    assert (lineage.base.model_id if lineage.base else None) == base
    assert lineage.undecided is undecided


def _finding(sha: str, *candidates: KitCandidate) -> KitFinding:
    report = KitReport("scan", f"{sha}.json", f"{sha}.json", sha, ("m",), candidates)
    return KitFinding(report, "m", candidates, f"Source: kit {sha}")


def test_findings_are_kept_in_digest_order_whatever_the_order_given() -> None:
    orders = []
    for shas in (("b", "a"), ("a", "b")):
        model = AiModelMetadata()
        for sha in shas:
            attach_finding(model, _finding(sha * 64, _candidate()))
        orders.append([f.report.sha256[0] for f in model.provenance_findings])
    assert orders == [["a", "b"], ["a", "b"]]


def test_kit_references_name_only_confirmed_undeclared_models() -> None:
    model = AiModelMetadata(base_models=[BaseModelReference("distilbert/distilgpt2")])
    attach_finding(
        model,
        _finding(
            "a" * 64,
            _candidate(),  # gpt2: not declared here
            _candidate(KitModel("distilbert/distilgpt2")),  # declared
            _candidate(
                KitModel("roberta-base"), "unverified", "Metadata Match (unverified)"
            ),
        ),
    )
    assert [r.model_id for r in kit_references(model)] == ["gpt2"]
