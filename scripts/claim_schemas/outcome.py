# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The schema of a source outcome, a string: the pattern of its keys and
of the reasons each outcome may carry.

See also: :mod:`scripts.claim_schemas.records` (the schemas that hold it).
"""

from __future__ import annotations

from typing import Final

from pitloom.core import claim as cm
from scripts.claim_schemas.parts import Schema, same_keys

__all__ = ["outcome_pattern", "source_outcome"]

#: A value of the string form: no ``|`` (the sanitiser writes ``/``) and
#: no line break (escaped).
_VALUE: Final = r"[^|\n\r]*"
_JOIN: Final = r" \| "


def _outcome_ends() -> list[str]:
    """Each way an outcome string may end its ``Outcome`` and ``Reason``:
    asked of :func:`pitloom.core.claim.outcome_problems`, one outcome and
    one reason at a time."""
    probe = cm.SourceRef(label="s", kind=cm.SOURCE_KINDS[0])
    reasons: list[str] = []
    for outcome in cm.OUTCOMES:
        reasons += [r for r in cm.reasons_of_outcome(outcome) if r not in reasons]
    by_reasons: dict[tuple[str | None, ...], list[str]] = {}
    for outcome in cm.OUTCOMES:
        allowed = tuple(
            reason
            for reason in (None, *reasons)
            if not cm.outcome_problems(
                cm.SourceOutcome(source=probe, outcome=outcome, reason=reason)
            )
        )
        if allowed:
            by_reasons.setdefault(allowed, []).append(outcome)
    ends: list[str] = []
    for allowed, outcomes in by_reasons.items():
        named = "|".join(reason for reason in allowed if reason is not None)
        end = f"(?:{'|'.join(outcomes)})"
        if named:
            reason = f"{_JOIN}Reason: (?:{named})"
            end += f"(?:{reason})?" if None in allowed else reason
        ends.append(end)
    return ends


def outcome_pattern() -> str:
    """The pattern of an outcome string
    (:func:`pitloom.core.claim.outcome_string`): its keys in their one
    order, ``Source`` and ``Kind`` always, the outcomes that are recorded,
    each with the reasons it may carry."""
    segments: Final = {
        "Source": f"Source: {_VALUE}",
        "Kind": f"{_JOIN}Kind: (?:{'|'.join(cm.SOURCE_KINDS)})",
        "Location": f"(?:{_JOIN}Location: {_VALUE})?",
        "Container": f"(?:{_JOIN}Container: {_VALUE})?",
        "Listed": f"(?:{_JOIN}Listed: {_VALUE})?",
        "Outcome": f"{_JOIN}Outcome: (?:{'|'.join(_outcome_ends())})",
        "Reason": "",
        "Note": f"(?:{_JOIN}Note: {_VALUE})?",
    }
    same_keys("source outcome", segments, cm.OUTCOME_KEY_ORDER)
    return "^" + "".join(segments[key] for key in cm.OUTCOME_KEY_ORDER) + "$"


def source_outcome() -> Schema:
    """A source outcome."""
    return {"type": "string", "pattern": outcome_pattern()}
