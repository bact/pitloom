# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``no-reference``, the reason of Model Provenance Kit runs that compared
no weights for want of a reference, apart from ``no-match``, of runs that
compared and of those that cannot be told.

See also: :mod:`tests.enrich.provenance_kit.test_enricher_outcomes` (the
other outcomes) and :mod:`tests.enrich.provenance_kit.test_kit_fingerprints`
(what the kit's database holds).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.outcome_names import (
    NO_CLAIM_NO_REFERENCE,
    NO_CLAIM_NO_WEIGHT_SIGNALS,
    REASON_NOT_CACHED,
    REASON_TOOL_FAILED,
)
from pitloom.enrich.provenance_kit._report import read_report
from pitloom.enrich.provenance_kit._runner import (
    FAILED_EXIT,
    FAILED_NO_SIGNALS,
    RunResult,
)
from tests._kit_enrich import compare_result, enrich_with, kit_claims, kit_model
from tests._kit_enrich import scan_result as _scan
from tests._provenance_kit import capture_json

_BASE = "distilbert/distilgpt2"
#: A scan by a kit with no weight fingerprints installed, as captured.
_NOTHING = "scan-metadata-only.json"
_COMPARED = "scan-base-not-in-database.json"
_NO_REFERENCE = (cm.OUTCOME_INCONCLUSIVE, NO_CLAIM_NO_REFERENCE)
_NO_MATCH = (cm.OUTCOME_INCONCLUSIVE, cm.NO_CLAIM_NO_MATCH)


def _empty_scan() -> RunResult:
    """A scan that lists no model, as one with a high threshold does."""
    report = _scan(_NOTHING).report
    assert report is not None and report.candidates
    return RunResult("scan", report=dataclasses.replace(report, candidates=()))


def _scan_without_score() -> RunResult:
    """A scan that has no ``identity_score`` for its first model."""
    data = capture_json(_NOTHING)
    del data["matches"][0]["scores"]["identity_score"]
    report = read_report(json.dumps(data).encode("utf-8"), "provenancekit scan")
    return RunResult("scan", report=report)


def _silent_scan() -> RunResult:
    """A scan that does not say whether the model had weight signals."""
    report = _scan(_NOTHING).report
    assert report is not None and report.weight_signals is True
    return RunResult("scan", report=dataclasses.replace(report, weight_signals=None))


def _compare(**scores: Any) -> RunResult:
    """A compare, as kit 1.2.0 reports one in which either side has no
    weight signals; *scores* changes it."""
    data = capture_json("compare-unrelated-not-matched.json")
    data["scores"] |= {
        "identity_score": None,
        "verification": "unverified",
        "provenance_decision": "Metadata Match (unverified)",
        **scores,
    }
    raw = json.dumps(data).encode("utf-8")
    report = read_report(raw, "provenancekit compare", base=_BASE)
    return RunResult("compare", _BASE, report=report)


_NOT_CACHED = RunResult(
    "compare", _BASE, not_run="not cached", reason=REASON_NOT_CACHED
)


@pytest.mark.parametrize(
    ("runs", "fingerprints", "expected"),
    [
        ([_scan(_NOTHING)], False, _NO_REFERENCE),
        ([_empty_scan()], False, _NO_REFERENCE),
        ([_scan(_NOTHING), _NOT_CACHED], False, _NO_REFERENCE),
        # The scan may have compared models it does not list.
        ([_scan(_NOTHING)], True, _NO_MATCH),
        ([_empty_scan()], True, _NO_MATCH),
        ([_scan(_NOTHING)], None, _NO_MATCH),
        ([_scan(_COMPARED)], False, _NO_MATCH),
        # One candidate of three was compared.
        ([_scan(_NOTHING, identity_score=0.4)], False, _NO_MATCH),
        ([_scan(_NOTHING, verification="weights_only")], False, _NO_MATCH),
        ([_scan_without_score()], False, _NO_MATCH),
        # The compare did compare.
        (
            [
                _scan(_NOTHING),
                compare_result("compare-unrelated-not-matched.json", _BASE),
            ],
            False,
            _NO_MATCH,
        ),
        # The model itself may be the side with nothing to compare.
        ([_scan(_NOTHING), _compare()], False, _NO_MATCH),
        ([_silent_scan()], False, _NO_MATCH),
        ([_compare()], False, _NO_MATCH),
        # It ran, though its report is not tied to the model's file.
        (
            [_scan(_NOTHING), RunResult("compare", _BASE, unattributed="x")],
            False,
            _NO_MATCH,
        ),
        (
            [RunResult("scan", failure=FAILED_NO_SIGNALS)],
            False,
            (cm.OUTCOME_INCONCLUSIVE, NO_CLAIM_NO_WEIGHT_SIGNALS),
        ),
        (
            [_scan(_NOTHING), RunResult("compare", _BASE, failure=FAILED_EXIT)],
            False,
            (cm.OUTCOME_FAILED, REASON_TOOL_FAILED),
        ),
    ],
    ids=[
        "nothing",
        "none-listed",
        "nothing-and-not-cached",
        "with-fingerprints",
        "none-listed-with-fingerprints",
        "database-unknown",
        "compared",
        "one-scored",
        "one-weights-only",
        "one-without-score",
        "compare-compared",
        "compare-uncompared",
        "signals-unsaid",
        "compare-alone",
        "compare-untied",
        "no-signals",
        "compare-failed",
    ],
)
def test_the_reason_of_runs_that_gave_no_claim(
    runs: list[RunResult], fingerprints: bool | None, expected: tuple[str, str]
) -> None:
    model = kit_model(_BASE)
    enrich_with(model, *runs, fingerprints=fingerprints)
    outcome = model.source_outcome[0]
    assert (outcome.outcome, outcome.reason) == expected
    assert not kit_claims(model)


def test_the_database_is_looked_at_only_when_it_decides() -> None:
    for run, asked in ((_scan(_COMPARED), 0), (_scan(_NOTHING), 1)):
        _result, runner = enrich_with(kit_model(), run, fingerprints=False)
        assert runner.holds_fingerprints.call_count == asked


def test_the_outcome_as_written() -> None:
    model = kit_model()
    enrich_with(model, _scan(_NOTHING), fingerprints=False)
    (outcome,) = model.source_outcome
    assert cm.outcome_string(outcome) == (
        "Source: model.safetensors | Kind: artifact-content | Outcome: "
        "inconclusive | Reason: no-reference | Reason-Class: inconclusive | "
        "Note: cisco-ai-provenance-kit scan"
    )
