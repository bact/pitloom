# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcome of each way a Model Provenance Kit run gives no
claim: a run that did not finish properly (``tool-failed``), output that
is no report (``tool-incompatible``), a report of no weight signals
(``inconclusive``, ``no-weight-signals``), and a compare not started, its
base model not cached (``not-cached``).

See also: :mod:`tests.enrich.provenance_kit.test_enricher` (what is
recorded) and :mod:`tests.enrich.provenance_kit.test_runner_cache` (the
runs a cache decides).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.outcome_names import (
    NO_CLAIM_NO_WEIGHT_SIGNALS,
    REASON_NOT_CACHED,
    REASON_TOOL_FAILED,
)
from pitloom.enrich.provenance_kit._runner import (
    FAILED_BROKEN,
    FAILED_EMPTY,
    FAILED_EXIT,
    FAILED_NO_REPORT,
    FAILED_NO_SIGNALS,
    FAILED_NOT_STOPPED,
    FAILED_OVER_CAP,
    FAILED_TIMEOUT,
    NOT_RUN_NOT_CACHED,
    UNFINISHED,
    RunResult,
)
from tests._kit_enrich import compare_result as _compare
from tests._kit_enrich import enrich_with, kit_claims, kit_model
from tests._kit_enrich import scan_result as _scan

_BASE = "distilbert/distilgpt2"
_NOT_RUN = RunResult(
    "compare",
    _BASE,
    not_run=NOT_RUN_NOT_CACHED.format(base=_BASE),
    reason=REASON_NOT_CACHED,
)
_REFUSED = (
    cm.OUTCOME_REFUSED,
    REASON_NOT_CACHED,
    f"cisco-ai-provenance-kit compare: {_BASE} not in the local Hugging Face cache",
)


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        (FAILED_TIMEOUT, REASON_TOOL_FAILED),
        (FAILED_EXIT, REASON_TOOL_FAILED),
        (FAILED_EMPTY, REASON_TOOL_FAILED),
        (FAILED_BROKEN, REASON_TOOL_FAILED),
        (FAILED_NOT_STOPPED, REASON_TOOL_FAILED),
        (FAILED_OVER_CAP, REASON_TOOL_FAILED),
        (FAILED_NO_REPORT, cm.REASON_TOOL_INCOMPATIBLE),
        (FAILED_NO_SIGNALS, NO_CLAIM_NO_WEIGHT_SIGNALS),
    ],
    ids=[
        "timeout",
        "exit",
        "empty",
        "broken",
        "not-stopped",
        "over-cap",
        "no-report",
        "no-signals",
    ],
)
def test_each_failure_has_its_reason(failure: str, reason: str) -> None:
    model = kit_model()
    enrich_with(model, RunResult("scan", failure=failure))
    ((outcome, said, note),) = [
        (o.outcome, o.reason, o.note) for o in model.source_outcome
    ]
    told = cm.OUTCOME_INCONCLUSIVE if failure == FAILED_NO_SIGNALS else None
    assert (outcome, said) == (told or cm.OUTCOME_FAILED, reason)
    assert note == f"cisco-ai-provenance-kit scan: {failure}"


def test_a_failure_beside_no_weight_signals_is_the_failure() -> None:
    """A run that gave nothing outweighs a report of no weight signals."""
    model = kit_model()
    runs = [RunResult("scan", failure=FAILED_NO_SIGNALS)]
    enrich_with(model, *runs, RunResult("compare", _BASE, failure=FAILED_EXIT))
    ((outcome, said),) = [(o.outcome, o.reason) for o in model.source_outcome]
    assert (outcome, said) == (cm.OUTCOME_FAILED, REASON_TOOL_FAILED)


@pytest.mark.parametrize("kit_claim", [False, True], ids=["card-only", "scan-claim"])
def test_a_failed_run_beside_a_claim_still_records_its_outcome(kit_claim: bool) -> None:
    """Owner ruling 2026-12-21 (slice-8 point 4): a failed run leaves its
    own ``failed`` outcome beside the card's claim and a scan's claim, its
    note naming the failed run only."""
    model = kit_model(_BASE)
    assert model.provenance  # the card's claim of the base model
    scan = _scan() if kit_claim else RunResult("scan", failure=FAILED_NO_REPORT)
    enrich_with(model, scan, RunResult("compare", _BASE, failure=FAILED_EXIT))
    assert bool(kit_claims(model)) == kit_claim
    note = "cisco-ai-provenance-kit compare: exited with an error status"
    if not kit_claim:
        note = f"cisco-ai-provenance-kit scan: {FAILED_NO_REPORT}; {note}"
    reason = REASON_TOOL_FAILED if kit_claim else cm.REASON_TOOL_INCOMPATIBLE
    assert [(o.outcome, o.reason, o.note) for o in model.source_outcome] == [
        (cm.OUTCOME_FAILED, reason, note)
    ]


def test_the_unfinished_failures_are_the_ruled_six() -> None:
    """Output over the cap is a run that did not finish properly (owner
    ruling 2026-12-21), not output Pitloom cannot read."""
    assert UNFINISHED == {
        FAILED_TIMEOUT,
        FAILED_OVER_CAP,
        FAILED_EXIT,
        FAILED_EMPTY,
        FAILED_BROKEN,
        FAILED_NOT_STOPPED,
    }


@pytest.mark.parametrize(
    ("first", "second", "reason"),
    [
        (FAILED_EXIT, FAILED_NO_REPORT, REASON_TOOL_FAILED),
        (FAILED_NO_REPORT, FAILED_EXIT, cm.REASON_TOOL_INCOMPATIBLE),
    ],
    ids=["unfinished-first", "unreadable-first"],
)
def test_of_two_failed_runs_the_first_gives_the_reason(
    first: str, second: str, reason: str
) -> None:
    model = kit_model(_BASE)
    enrich_with(
        model,
        RunResult("scan", failure=first),
        RunResult("compare", _BASE, failure=second),
    )
    ((outcome, said),) = [(o.outcome, o.reason) for o in model.source_outcome]
    assert (outcome, said) == (cm.OUTCOME_FAILED, reason)


@pytest.mark.parametrize(
    ("scan", "before"),
    [
        (_scan("scan-base-not-in-database.json"), [cm.OUTCOME_INCONCLUSIVE]),
        (RunResult("scan", failure=FAILED_TIMEOUT), [cm.OUTCOME_FAILED]),
        (_scan(), []),
    ],
    ids=["no-match", "failed", "matched"],
)
def test_a_compare_not_cached_is_refused_beside_what_the_scan_gave(
    scan: RunResult, before: list[str]
) -> None:
    """Its own outcome, after the scan's (in the order the runs were
    tried), and beside a scan's claims too; the scan's note names the scan
    only."""
    model = kit_model(_BASE)
    enrich_with(model, scan, _NOT_RUN)
    found = [(o.outcome, o.reason, o.note) for o in model.source_outcome]
    assert [f[0] for f in found[:-1]] == before and found[-1] == _REFUSED
    assert all("compare" not in str(f[2]) for f in found[:-1])
    assert bool(kit_claims(model)) == (not before)


def test_a_compare_that_ran_leaves_no_refused_outcome() -> None:
    model = kit_model(_BASE)
    enrich_with(model, _scan(), _compare("compare-finetune-confirmed.json", _BASE))
    assert not model.source_outcome


@pytest.mark.parametrize(
    "others",
    [(), (RunResult("scan", unattributed="it streamed the weights"),)],
    ids=["alone", "beside-unattributed-scan"],
)
def test_a_compare_not_run_always_records_its_outcome(
    others: tuple[RunResult, ...],
) -> None:
    """With no run read (none other, or a scan not tied to the model's
    file), the compare not started still records why: refused,
    ``not-cached``, and nothing else."""
    model = kit_model(_BASE)
    enrich_with(model, *others, _NOT_RUN)
    found = [(o.outcome, o.reason, o.note) for o in model.source_outcome]
    assert found == [_REFUSED] and not kit_claims(model)


@pytest.mark.parametrize(
    "result", [_scan(), RunResult("scan", failure=FAILED_EXIT), _NOT_RUN]
)
def test_a_model_with_no_file_name_is_named_all_the_same(result: RunResult) -> None:
    """An empty source would be one of nothing."""
    model = kit_model(_BASE)
    model.format_info.file_name = model.format_info.physical_path = None
    enrich_with(model, result)
    claims = [] if result.failure or result.not_run else kit_claims(model)
    found = [one.source for one in claims]
    found += [one.source for one in model.source_outcome]
    assert found and {one.label for one in found if one} == {model.name}
