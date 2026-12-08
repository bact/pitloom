# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The string of a source outcome, and its parser.

A :class:`~pitloom.core.claim._records.SourceOutcome` is written in the
grammar of a claim string (:mod:`pitloom.core.claim._string`), with the
key ``Outcome`` and only the keys an outcome has, in the one order of
:data:`OUTCOME_KEY_ORDER`:
``Source: big.gguf | Kind: artifact-content | Outcome: refused | Reason:
over-model-extract-size``. ``Note`` is part of the grammar (step 3 of the
plan writes the limit there); no writer sets it yet.

A ``fields/2`` statement holds an element's outcomes as a list of these
strings under ``source_outcome`` (a name proposed, not ruled), in the
order the sources were tried; the comment form writes each as an entry
``source_outcome: <string>`` of its ``Metadata provenance/2:`` line.

See also: :mod:`pitloom.core.claim._records` (the record) and
:func:`pitloom.core.claim._check.outcome_problems` (its rules).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from pitloom.core.claim._problems import ClaimProblem
from pitloom.core.claim._records import SourceOutcome, SourceRef
from pitloom.core.claim._string import SegmentReader, keyed_string
from pitloom.core.claim._vocab import OUTCOMES

__all__ = [
    "OUTCOME_KEY_ORDER",
    "SOURCE_OUTCOME_KEY",
    "ParsedOutcome",
    "outcome_string",
    "parse_outcome_string",
]

#: The keys of an outcome string, in the order they are written: the
#: source's, as in a claim, then ``Outcome``, ``Reason`` and ``Note``.
OUTCOME_KEY_ORDER: Final[tuple[str, ...]] = (
    "Source",
    "Kind",
    "Location",
    "Container",
    "Outcome",
    "Reason",
    "Note",
)
#: The key of the list of source outcomes in a ``fields/2`` statement, and
#: the name of an outcome's entry on a ``Metadata provenance/2:`` line
#: (proposed, not ruled).
SOURCE_OUTCOME_KEY: Final = "source_outcome"


@dataclass(frozen=True, kw_only=True)
class ParsedOutcome:
    """The *outcome* :func:`parse_outcome_string` read (``None`` when the
    string names no source or no outcome) and its *problems*, placed as
    those of :func:`pitloom.core.claim.parse_claim_string`."""

    outcome: SourceOutcome | None
    problems: tuple[ClaimProblem, ...] = ()


def outcome_string(outcome: SourceOutcome) -> str:
    """*outcome* as ``Key: value | Key: value`` on one line, in
    :data:`OUTCOME_KEY_ORDER`, escaped and sanitised as a claim string is
    (:func:`pitloom.core.claim._string.keyed_string`); *element* is not
    written."""
    source = outcome.source
    single = (
        ("Source", source.label),
        ("Kind", source.kind),
        ("Location", source.location),
        ("Container", source.container),
        ("Outcome", outcome.outcome),
        ("Reason", outcome.reason),
        ("Note", outcome.note),
    )
    written: dict[str, tuple[str, ...]] = {}
    for key, value in single:
        if value is not None:
            written[key] = (value,)
    return keyed_string(written)


def parse_outcome_string(text: str, *, element: str | None = None) -> ParsedOutcome:
    """The :class:`~pitloom.core.claim._records.SourceOutcome` of *element*
    that *text*, an outcome string, holds, with the problems met; never
    raises. The inverse of :func:`outcome_string` as
    :func:`pitloom.core.claim.parse_claim_string` is of a claim string. A
    key that is not an outcome's (a claim's ``Basis``) is
    ``unknown-key``; with no ``Source`` (``source-missing``) or no
    ``Outcome`` (``outcome-missing``), or an ``Outcome`` outside its list,
    there is no outcome. The rules of an outcome
    (:func:`pitloom.core.claim.outcome_problems`) are not checked here."""
    reader = SegmentReader(OUTCOME_KEY_ORDER)
    reader.read(text)
    source: SourceRef | None = reader.source()
    found = reader.term("Outcome", OUTCOMES)
    if source is None:
        reader.problem("source-missing", 0)
    if "Outcome" not in reader.plain:
        reader.problem("outcome-missing", 0)
    problems = tuple(p for _, p in sorted(reader.problems, key=lambda item: item[0]))
    if source is None or found is None:
        return ParsedOutcome(outcome=None, problems=problems)
    outcome = SourceOutcome(
        source=source,
        outcome=found,
        reason=reader.text("Reason"),
        note=reader.text("Note"),
        element=element,
    )
    return ParsedOutcome(outcome=outcome, problems=problems)
