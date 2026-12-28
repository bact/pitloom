# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The reader of what a run of the Model Provenance Kit wrote to its
standard output: ``provenancekit scan --json`` or ``provenancekit compare
--json``, as bytes.

The shape is the one measured from kit 1.2.0
(``tests/fixtures/provenance-kit/``): a key Pitloom does not know is
ignored; a known key holding another type than the kit writes makes the
whole report malformed, never half read. An unknown string where the kit
writes one of a few (a ``verification``, a decision) is kept as stated and
never counts as confirmed. A lone surrogate in a key or a string, which no
SBOM can hold, is written as the text ``\\udXXX``
(:func:`~pitloom.enrich.provenance_kit._shape.text_safe`) with one
``text-malformed`` ``WARNING:`` per report.

Output that is no report is one ``WARNING:``
(``provenance-report-malformed``) and no report: not JSON, nested deeper
than :data:`~pitloom.enrich.provenance_kit._shape.REPORT_DEPTH_MAX` levels,
no JSON object, or another shape. A ``scan`` keeps its first
:data:`~pitloom.enrich.provenance_kit._shape.SCAN_MATCHES_MAX` matches.

See also: :mod:`pitloom.core.kit_report` (what is kept) and
:mod:`pitloom.enrich.provenance_kit._shape` (the typed reads).
"""

from __future__ import annotations

import logging
from typing import Final

from pitloom.core.internal_error import reraise_internal
from pitloom.core.kit_report import (
    SCORE_KEYS,
    ConfigInconsistency,
    KitCandidate,
    KitReport,
)
from pitloom.enrich.provenance_kit._shape import (
    REPORT_DEPTH_MAX,
    ReportShapeError,
    Table,
    json_text,
    parse_json,
    text_safe,
)
from pitloom.extract._extract_utils import json_nests_over
from pitloom.messages.files import Cap
from pitloom.messages.provenance_match import (
    warn_not_a_report,
    warn_report_not_json,
    warn_report_not_object,
    warn_report_too_deep,
)
from pitloom.messages.text import warn_run_surrogates

__all__ = [
    "PROVENANCE_REPORT_CAP",
    "PROVENANCE_REPORT_MAX_BYTES",
    "read_report",
]

log = logging.getLogger(__name__)

#: The most bytes of one report read. A real report is a few KiB (a scan
#: lists three matches); 16 MiB leaves room for orders of magnitude more
#: while crafted output of gigabytes is never parsed.
PROVENANCE_REPORT_MAX_BYTES: Final = 16 * 1024 * 1024
#: :data:`PROVENANCE_REPORT_MAX_BYTES` as an ``over-cap`` line names it.
PROVENANCE_REPORT_CAP: Final = Cap(
    PROVENANCE_REPORT_MAX_BYTES, "byte", "provenance-report", "RUN"
)

#: The most characters of a score kept: a number the kit writes is a few
#: digits, and a crafted one of megabytes is no score.
_SCORE_CHARS: Final = 32


def _scores(*tables: Table | None) -> dict[str, str | None]:
    """Each key of :data:`~pitloom.core.kit_report.SCORE_KEYS` *tables*
    hold (the first that holds it) -> its number as spelt, ``None`` for
    ``null`` or a number over :data:`_SCORE_CHARS` characters."""
    found: dict[str, str | None] = {}
    for table in tables:
        if table is None:
            continue
        for key in SCORE_KEYS:
            if key not in found and table.has(key):
                found[key] = table.number(key, most=_SCORE_CHARS)
    return {key: found[key] for key in SCORE_KEYS if key in found}


def _inconsistencies(holder: Table) -> tuple[ConfigInconsistency, ...]:
    """The ``config_inconsistent`` entries *holder* lists."""
    entries = []
    for index, entry in enumerate(holder.items("config_inconsistent")):
        place = holder.key(f"config_inconsistent[{index}]")
        table = Table(entry, place, holder.shown)
        declared = table.raw("declared")
        entries.append(
            ConfigInconsistency(
                field=str(table.text("field", required=True)),
                declared=None if declared is None else json_text(declared),
                observed=tuple(json_text(v) for v in table.items("observed")),
                model=table.text("model"),
            )
        )
    return tuple(entries)


def _match(entry: object, path: str, shown: str) -> KitCandidate:
    """One ``scan`` match."""
    match = Table(entry, path, shown)
    scores = match.table("scores")
    return KitCandidate(
        model_id=str(match.text("model_id", required=True)),
        family_id=match.text("family_id"),
        scores=_scores(scores),
        mfi_match=None if scores is None else scores.text("mfi_match_type"),
        verification=None if scores is None else scores.text("verification"),
        decision=match.text("provenance_decision"),
    )


def _scan(top: Table, shown: str) -> KitReport:
    """A ``scan`` report."""
    info = top.required_table("model_info")
    matches = top.items("matches", required=True, matches=True)
    return KitReport(
        kind="scan",
        candidates=tuple(
            _match(entry, top.key(f"matches[{index}]"), shown)
            for index, entry in enumerate(matches)
        ),
        config_inconsistent=_inconsistencies(info),
        weight_signals=info.flag("has_weight_signals"),
    )


def _compare(top: Table, base: str) -> KitReport:
    """A ``compare`` report of a run against *base*: one candidate, named
    as the run was given it (the report's ``model_a`` and ``model_b`` are
    the operands as typed, the model's folder among them)."""
    top.text("model_a", required=True)
    top.text("model_b", required=True)
    scores = top.required_table("scores")
    candidate = KitCandidate(
        model_id=base,
        scores=_scores(scores, top.table("signals")),
        mfi_match=scores.text("mfi_match"),
        verification=scores.text("verification"),
        decision=scores.text("provenance_decision"),
    )
    return KitReport(
        kind="compare",
        candidates=(candidate,),
        config_inconsistent=tuple(
            entry for entry in _inconsistencies(top) if entry.model != base
        ),
    )


def read_report(raw: bytes, shown: str, *, base: str | None = None) -> KitReport | None:
    """The report *raw* holds: the output of the run *shown* (as messages
    name it), a ``scan``'s, or with *base* a ``compare``'s against that
    base model. ``None``, with one ``WARNING:``
    (``provenance-report-malformed``), for output that is not JSON, nested
    too deep, no JSON object, or not a report of that subcommand (the line
    names the first key that is missing or of the wrong type). A lone
    surrogate in a report read is written as text, said once
    (``text-malformed``)."""
    # Before the parse and every walk, which recurse: counted on the text,
    # so the answer is the same whatever depth this Python parses.
    if json_nests_over(raw, REPORT_DEPTH_MAX):
        warn_report_too_deep(log, shown, REPORT_DEPTH_MAX)
        return None
    try:
        data = parse_json(raw)
        if not isinstance(data, dict):
            warn_report_not_object(log, shown)
            return None
        data, lone = text_safe(data)
        top = Table(data, "top level", shown)
        report = _scan(top, shown) if base is None else _compare(top, base)
    except ReportShapeError as exc:
        warn_not_a_report(log, shown, exc.report_key)
        return None
    # Any other ValueError: a JSONDecodeError, bytes that are no UTF-8, a
    # constant that is no JSON; a RecursionError: nesting too deep to
    # parse, or to walk.
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        warn_report_not_json(log, shown, exc)
        return None
    if lone:  # said of a report read, never before a refusal
        warn_run_surrogates(log, run=shown)
    return report
