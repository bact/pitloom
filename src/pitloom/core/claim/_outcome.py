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
over-model-extract-size | Reason-Class: limit``. ``Note`` holds a limit
that was reached, only then: today a wheel's name over its cap
(``Note: wheel name, character limit 255``,
:mod:`pitloom.extract._wheel_container`); step 3 of the plan adds a
reader's limit.

A ``fields/2`` statement holds an element's outcomes as a list of these
strings under ``source_outcome`` (the name ruled by the owner, 2026-12-09), in the
order the sources were tried; the comment form writes each as a line
of its own, ``Source outcome/1: <string>`` (owner, 2026-12-09).

See also: :mod:`pitloom.core.claim._records` (the record) and
:func:`pitloom.core.claim._check.outcome_problems` (its rules).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from pitloom.core.claim._check import outcome_problems
from pitloom.core.claim._problems import ClaimProblem
from pitloom.core.claim._reasons import reason_class
from pitloom.core.claim._records import SourceOutcome, SourceRef
from pitloom.core.claim._source_keys import (
    SOURCE_KEYS,
    optional_values,
    source_values,
)
from pitloom.core.claim._string import SegmentReader, keyed_string
from pitloom.core.claim._vocab_outcome import OUTCOMES

__all__ = [
    "OUTCOME_KEY_ORDER",
    "SOURCE_OUTCOME_KEY",
    "ParsedOutcome",
    "outcome_string",
    "outcome_text_problems",
    "parse_outcome_string",
]

#: The keys of an outcome string, in the order they are written: the
#: source's, as in a claim, then ``Outcome``, ``Reason``, its
#: ``Reason-Class`` (derived, not given) and ``Note``.
OUTCOME_KEY_ORDER: Final[tuple[str, ...]] = (
    *SOURCE_KEYS,
    "Outcome",
    "Reason",
    "Reason-Class",
    "Note",
)
#: The key of the list of source outcomes in a ``fields/2`` statement.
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
    found = None if outcome.reason is None else reason_class(outcome.reason)
    values: dict[str, tuple[str, ...]] = {
        **source_values(outcome.source),
        "Outcome": (outcome.outcome,),
        "Reason": optional_values(outcome.reason),
        "Reason-Class": optional_values(found),
        "Note": optional_values(outcome.note),
    }
    written: dict[str, tuple[str, ...]] = {}
    for key in OUTCOME_KEY_ORDER:
        if values[key]:
            written[key] = values[key]
    return keyed_string(written)


def outcome_text_problems(text: str) -> tuple[ClaimProblem, ...]:
    """The problems of *text* as an outcome string: those of its grammar
    (:func:`parse_outcome_string`) and, for one that names a source and an
    outcome, those of its rules
    (:func:`pitloom.core.claim._check.outcome_problems`); none for a string
    :func:`outcome_string` wrote of a valid outcome."""
    parsed = parse_outcome_string(text)
    if parsed.outcome is None:
        return parsed.problems
    return parsed.problems + outcome_problems(parsed.outcome)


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
    reader.check_reason_class()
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
