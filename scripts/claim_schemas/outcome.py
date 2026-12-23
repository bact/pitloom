# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The schema of a source outcome, a string: the ``pattern`` of its
keys, and the patterns it must not meet, one per way a known word is
wrong (:func:`pitloom.core.claim.outcome_problems`).

The kind, the outcome and the reason are words of closed lists, open here
as in every schema (:data:`scripts.claim_schemas.parts.KEBAB`). A value
holds no ``|``, so a text such as `` | Outcome: used | `` is found at the
keys only, and what is wrong is said without a lookahead, which some
engines (RE2) do not have.

See also: :mod:`scripts.claim_schemas.records` (the schemas that hold it).
"""

from __future__ import annotations

from typing import Final

from pitloom.core import claim as cm
from scripts.claim_schemas.claim import reason_words
from scripts.claim_schemas.parts import KEBAB, Schema, same_keys

__all__ = ["source_outcome"]

#: A value of the string form: no ``|`` (the sanitiser writes ``/``) and
#: no line break (escaped).
_VALUE: Final = r"[^|\n\r]*"
_JOIN: Final = r" \| "


def _pattern() -> str:
    """The pattern of an outcome string
    (:func:`pitloom.core.claim.outcome_string`): its keys in their one
    order, ``Source``, ``Kind`` and ``Outcome`` always."""
    segments: Final = {
        "Source": f"Source: {_VALUE}",
        "Kind": f"{_JOIN}Kind: {KEBAB}",
        "Location": f"(?:{_JOIN}Location: {_VALUE})?",
        "Container": f"(?:{_JOIN}Container: {_VALUE})?",
        "Listed": f"(?:{_JOIN}Listed: {_VALUE})?",
        "Outcome": f"{_JOIN}Outcome: {KEBAB}",
        "Reason": f"(?:{_JOIN}Reason: {KEBAB})?",
        "Note": f"(?:{_JOIN}Note: {_VALUE})?",
    }
    same_keys("source outcome", segments, cm.OUTCOME_KEY_ORDER)
    return "^" + "".join(segments[key] for key in cm.OUTCOME_KEY_ORDER) + "$"


def _wrong(outcome: cm.Outcome) -> list[str]:
    """The patterns of what *outcome* is not written with: anything (it is
    never recorded), any reason, no reason, or the known reasons that are
    not its own; asked of :func:`pitloom.core.claim.outcome_problems`, one
    reason at a time."""
    probe = cm.SourceRef(label="s", kind=cm.SOURCE_KINDS[0])

    def refused(reason: str | None) -> bool:
        found = cm.SourceOutcome(source=probe, outcome=outcome, reason=reason)
        return bool(cm.outcome_problems(found))

    start = f"{_JOIN}Outcome: {outcome}"
    bare = refused(None)
    reasons = [reason for reason in reason_words() if refused(reason)]
    if len(reasons) == len(reason_words()):
        return [f"{start}(?: |$)"] if bare else [f"{start}{_JOIN}Reason: "]
    found = [f"{start}(?:{_JOIN}Note: |$)"] if bare else []
    if reasons:
        found.append(f"{start}{_JOIN}Reason: (?:{'|'.join(reasons)})(?: |$)")
    return found


def source_outcome() -> Schema:
    """A source outcome. A line break has a pattern of its own: ``$``
    matches before a final line feed too in Python."""
    wrong = [r"[\n\r]"]
    for outcome in cm.OUTCOMES:
        wrong += _wrong(outcome)
    return {
        "type": "string",
        "pattern": _pattern(),
        "not": {"anyOf": [{"pattern": pattern} for pattern in wrong]},
    }
