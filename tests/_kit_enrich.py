# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model, the results of Model Provenance Kit runs and an enricher over a
stand-in runner (spec'd on the real class), for the tests of what the runs
become on a model.

See also: :mod:`tests.enrich.provenance_kit.test_enricher` and
:mod:`tests.enrich.provenance_kit.test_enricher_unrecorded` (the tests).
"""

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
from pitloom.core.claim_entry import claims_entry
from pitloom.enrich.provenance_kit import BASE_FIELD, MATCH_FIELD, ProvenanceKitEnricher
from pitloom.enrich.provenance_kit._report import read_report
from pitloom.enrich.provenance_kit._runner import KitRunner, RunResult
from pitloom.logging_config import CODE_ATTR
from tests._provenance_kit import capture, capture_json

#: The capture of a scan that confirms ``gpt2``.
CONFIRMED = "scan-confirmed.json"
#: The reference set the stand-in runner states.
REFERENCE = "deep-signals-v2 sha256:" + "ab" * 32
#: The ``Note`` of that capture's claim by each technique.
WEIGHT_NOTE = "pipeline_score 1.0; identity_score 1.0"
ARCH_NOTE = "mfi_score 1.0"
#: The model's file, as lines name it.
SHOWN = "ft/model.safetensors"


def card_claim() -> ClaimEntry:
    """The card's claim of the base model."""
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


def kit_model(base: str | None = None, *, name: str | None = "ft") -> AiModelMetadata:
    """A safetensors model named *name* (``None``: by its file's stem
    only), its card declaring *base*."""
    model = AiModelMetadata(
        name=name,
        base_models=None if base is None else [base],
        format_info=AiModelFormatInfo(
            file_name="model.safetensors",
            physical_path=SHOWN,
            model_format=AiModelFormat.SAFETENSORS,
        ),
    )
    if base is not None:
        model.provenance[BASE_FIELD] = card_claim()
    return model


def scan_result(name: str = CONFIRMED, **first: Any) -> RunResult:
    """The scan result of the capture *name*, its first match changed by
    *first* (a key of ``scores`` when the match has no such key)."""
    data = capture_json(name)
    match = data["matches"][0]
    for key, value in first.items():
        (match if key in match else match["scores"])[key] = value
    report = read_report(json.dumps(data).encode("utf-8"), "provenancekit scan ft")
    return RunResult("scan", report=report)


def compare_result(name: str, base: str) -> RunResult:
    """The compare result of the capture *name*, run against *base*."""
    report = read_report(capture(name), f"provenancekit compare ft {base}", base=base)
    return RunResult("compare", base, report)


def enrich_with(
    model: AiModelMetadata, *results: RunResult, **runner: Any
) -> tuple[Any, mock.Mock]:
    """Enrich *model* with a runner that gives *results* (*runner*: its
    version, whether unsupported, its reference set, whether its database
    holds fingerprints); the result and the
    stand-in."""
    stub = mock.create_autospec(KitRunner, instance=True)
    stub.version = runner.get("version", "1.2.0")
    stub.unsupported = runner.get("unsupported", False)
    stub.reference = runner.get("reference", REFERENCE)
    stub.holds_fingerprints.return_value = runner.get("fingerprints", True)
    stub.results_for.return_value = list(results)
    result = ProvenanceKitEnricher(stub).enrich(model, model_dir=Path("ft"))
    stub.results_for.assert_called_once_with(model, Path("ft"))
    return result, stub


def kit_claims(model: AiModelMetadata) -> list[cm.Claim]:
    """The claims under the kit's field key of *model*, each well formed."""
    entry = model.provenance.get(MATCH_FIELD)
    if entry is None:
        return []
    assert isinstance(entry, ClaimEntry)
    for found in entry.claims:
        assert not cm.claim_problems(found)
    return list(entry.claims)


def said(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str | None, str]]:
    """Each line said at ``INFO`` or above: its level, code and text."""
    return [
        (r.levelname, getattr(r, CODE_ATTR, None), r.getMessage())
        for r in caplog.records
        if r.levelno >= logging.INFO
    ]
