# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Why Model Provenance Kit runs that finished gave no claim: the model had
no weight signals, there was no reference to compare them with, or nothing
compared matched.

A scan ranks the models of its reference set and lists the best three above
a threshold, so a model it did compare can be missing from its report: what
the report lists never proves alone that nothing was compared. It does when
the kit's database holds no weight fingerprint (the state the kit is
installed in: they are a download of their own). A ``compare`` lists the one
pair it was run for, so its report alone tells.

See also: :mod:`pitloom.enrich.provenance_kit._enricher` (which writes the
outcome) and :mod:`pitloom.enrich.provenance_kit._kit_reference` (what the
database holds).
"""

from __future__ import annotations

from collections.abc import Iterable

from pitloom.core import claim as cm
from pitloom.core.claim import outcome_names as on
from pitloom.core.kit_report import KitReport
from pitloom.enrich.provenance_kit._kit_result import RunResult

__all__ = ["no_claim_reason"]


def _compared_nothing(report: KitReport, fingerprints: bool | None) -> bool:
    """Whether *report* is known to be of a run that compared no weights."""
    if report.kind == "scan" and fingerprints is not False:
        return False
    return all(candidate.uncompared for candidate in report.candidates)


def no_claim_reason(results: Iterable[RunResult], fingerprints: bool | None) -> str:
    """The reason of *results*, runs of one model that finished and gave no
    claim, by a kit whose database holds weight fingerprints or not
    (*fingerprints*; ``None``: not known): ``no-weight-signals`` when one
    has no report for want of them; ``no-reference`` when a scan says the
    model has weight signals and every run is known to have compared none;
    else ``no-match``."""
    reports = [result.report for result in results]
    known = [report for report in reports if report is not None]
    if len(known) < len(reports):
        return on.NO_CLAIM_NO_WEIGHT_SIGNALS
    # Without it, a compare may lack the model's own signals, not the base's.
    signals = any(report.weight_signals is True for report in known)
    if signals and all(_compared_nothing(report, fingerprints) for report in known):
        return on.NO_CLAIM_NO_REFERENCE
    return cm.NO_CLAIM_NO_MATCH
