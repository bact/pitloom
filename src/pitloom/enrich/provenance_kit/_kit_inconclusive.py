# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Why Model Provenance Kit runs that finished gave no claim: the model had
no weight signals, there was no reference to compare them with, or no match
was confirmed.

A scan ranks the models of its reference set and lists the best three above
a threshold, so a model it did compare can be missing from its report: what
the report lists never proves alone that nothing was compared. It does when
the kit's database holds no weight fingerprint (the state the kit is
installed in: they are a download of their own). A ``compare`` that says it
compared no weights never proves that the reference was missing: the model
may be the side with nothing to compare, which its scan does not say.

See also: :mod:`pitloom.enrich.provenance_kit._kit_outcome` (which writes the
outcome) and :mod:`pitloom.enrich.provenance_kit._kit_reference` (what the
database holds).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

from pitloom.core import claim as cm
from pitloom.core.claim import outcome_names as on
from pitloom.core.kit_report import KitReport
from pitloom.enrich.provenance_kit._kit_result import RunResult

__all__ = ["has_untied_compare", "no_claim_reason"]


def has_untied_compare(results: Iterable[RunResult]) -> bool:
    """Whether a compare among *results* ran whose report is not tied to the
    model's file."""
    return any(r.kind == "compare" and r.unattributed is not None for r in results)


def _scan_of_nothing(report: KitReport) -> bool:
    """Whether *report* is a scan's, of a model with weight signals, that
    lists no candidate it compared weights with."""
    return (
        report.kind == "scan"
        and report.weight_signals is True
        and all(candidate.uncompared for candidate in report.candidates)
    )


def no_claim_reason(
    results: Iterable[RunResult],
    fingerprints: Callable[[], bool | None],
    *,
    untied_compare: bool = False,
) -> str:
    """The reason of *results*, runs of one model that finished and gave no
    claim: ``no-weight-signals`` when one has no report for want of them;
    ``no-reference`` when each is a scan that lists nothing it compared and
    the kit's database holds no weight fingerprint (*fingerprints*, asked
    only then; ``None``: not known), and no compare ran besides that is not
    tied to the model's file (*untied_compare*); else ``no-match``."""
    reports = [result.report for result in results]
    known = [report for report in reports if report is not None]
    if len(known) < len(reports):
        return on.NO_CLAIM_NO_WEIGHT_SIGNALS
    nothing = not untied_compare and all(map(_scan_of_nothing, known))
    if nothing and fingerprints() is False:
        return on.NO_CLAIM_NO_REFERENCE
    return cm.NO_CLAIM_NO_MATCH
