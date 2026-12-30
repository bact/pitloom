# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcomes of Model Provenance Kit runs: of one that was not
started, and of those that gave no claim.

See also: :mod:`pitloom.enrich.provenance_kit._enricher` (which records them)
and :mod:`pitloom.enrich.provenance_kit._kit_inconclusive` (the reason of runs
that finished).
"""

from __future__ import annotations

from collections.abc import Callable

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim.outcome_names import REASON_TOOL_FAILED
from pitloom.core.kit_report import KIT_TOOL
from pitloom.enrich.provenance_kit._kit_inconclusive import no_claim_reason
from pitloom.enrich.provenance_kit._runner import FAILED_NO_SIGNALS as NO_SIGNALS
from pitloom.enrich.provenance_kit._runner import UNFINISHED, RunResult
from pitloom.extract._format_only import source_outcome

__all__ = ["no_claim_outcome", "not_run_outcome"]


def not_run_outcome(model: AiModelMetadata, result: RunResult) -> cm.SourceOutcome:
    """The outcome of the run *result* of *model* that was not started:
    ``refused``, with its reason
    (:attr:`~._runner.RunResult.reason`); its note names the run and why, in
    fixed words (:attr:`~._runner.RunResult.not_run`)."""
    info = model.format_info
    return source_outcome(
        model.source_name,
        cm.OUTCOME_REFUSED,
        result.reason,
        info.container,
        f"{KIT_TOOL} {result.kind}: {result.not_run}",
        listed=info.source_listed,
    )


def no_claim_outcome(
    model: AiModelMetadata,
    results: list[RunResult],
    *,
    matched: bool,
    fingerprints: Callable[[], bool | None],
    untied_compare: bool,
) -> cm.SourceOutcome | None:
    """The outcome of the kit's runs for *model* that gave no claim:
    ``failed`` when one gave no report, reason ``tool-failed`` when the
    first that failed did not finish properly
    (:data:`~._runner.UNFINISHED`), else ``tool-incompatible``; else
    ``inconclusive``, its reason by
    :func:`~._kit_inconclusive.no_claim_reason` (*fingerprints*
    and *untied_compare* are its arguments); its note names each run and, for
    one that gave nothing, why, in fixed words. ``None`` when no run failed and a
    confirmed match was left unrecorded (*matched*): no outcome says that
    truly."""
    info = model.format_info
    told = [r.failure for r in results if r.failure is not None]
    failures = [f for f in told if f != NO_SIGNALS]
    if matched and not told:
        return None
    if not failures:
        reason = no_claim_reason(results, fingerprints, untied_compare=untied_compare)
    elif failures[0] in UNFINISHED:
        reason = REASON_TOOL_FAILED
    else:
        reason = cm.REASON_TOOL_INCOMPATIBLE
    note = "; ".join(
        f"{KIT_TOOL} {result.kind}"
        + ("" if result.failure is None else f": {result.failure}")
        for result in results
    )
    return source_outcome(
        model.source_name,
        cm.OUTCOME_FAILED if failures else cm.OUTCOME_INCONCLUSIVE,
        reason,
        info.container,
        note,
        listed=info.source_listed,
    )
