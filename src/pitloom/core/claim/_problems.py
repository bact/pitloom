# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one problem record of the claim model's checks and of the parser
of the claim string.

A :class:`ClaimProblem` names what is wrong by a stable kebab-case
*code*, the *rule* it breaks and the *place* it is at; it holds no text
of the value checked, so a problem can be logged, counted and compared
as it is. :data:`PROBLEM_CODES` is every code with its rule.

Both printers of :mod:`pitloom.core.legacy_entry` refuse a claim with a
problem, and a reader of a claim string checks the problems of its parse.

See also: :mod:`pitloom.core.claim._check`,
:mod:`pitloom.core.claim._check_conflict` (the checks) and
:mod:`pitloom.core.claim._string` (the parser).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

__all__ = ["PROBLEM_CODES", "ClaimProblem", "problem"]

# The parser's own rule: the grammar of the claim string.
_GRAMMAR: Final = "grammar"
# The rule that a claim has one Tool.
_ONE_TOOL: Final = "one-tool"

#: Every problem code with the rule it breaks: ``R1`` .. ``R16`` as
#: numbered in the plan of the claim model, ``one-tool`` (the claim's and
#: the change's ``Tool`` agree) or ``grammar`` (the shape of the claim
#: string, of the JSON record, of a version 2 ``fields`` statement and of
#: a conflict statement).
PROBLEM_CODES: Final[Mapping[str, str]] = MappingProxyType(
    {
        # R1: closed lists and spelling.
        "value-not-in-list": "R1",
        "technique-not-kebab": "R1",
        "rule-unknown": "R1",
        "change-repeated": "R1",
        "vocabulary-not-kebab": "R1",
        # R2: no value shared between vocabularies.
        "value-in-two-lists": "R2",
        "value-is-word-of-other": "R2",
        # R3, R4: Asserter-Basis pairs.
        "asserter-basis-pair": "R3",
        "tool-basis-by-method": "R3",
        "basis-tool-only": "R4",
        "tool-declared": "R4",
        # R6, R7: asserter by method.
        "asserter-not-tool": "R6",
        "method-not-allowed": "R7",
        # R8: technique and class.
        "technique-stand-in": "R8",
        "technique-without-method": "R8",
        "technique-unregistered": "R8",
        "technique-wrong-class": "R8",
        # R9: Tool.
        "tool-missing-matched": "R9",
        "tool-missing-license-name": "R9",
        "tool-missing-change": "R9",
        # Reference names the reference set of a matched value.
        "reference-not-matched": "R9",
        # R10: Source and Kind.
        "source-missing": "R10",
        "kind-missing": "R10",
        # A tuple location names two keys or more; one key is a string.
        "location-not-several": "R10",
        # Listed is a file's name as its directory lists it, written only
        # when it differs from Source, which is its NFC form.
        "listed-same-as-source": "R10",
        "listed-not-of-source": "R10",
        # R11: budget and value by basis.
        "budget-missing": "R11",
        "value-not-allowed": "R11",
        # R12: reasons and outcomes.
        "reason-not-allowed": "R12",
        "reason-missing": "R12",
        "reason-unknown": "R12",
        "reason-class-missing": "R12",
        "reason-class-wrong": "R12",
        "reason-class-without-reason": "R12",
        "reason-class-malformed": "R12",
        "reason-not-of-outcome": "R12",
        "outcome-unavailable": "R12",
        "outcome-missing": "R12",
        # R13: Change and Written.
        "change-empty": "R13",
        "written-form-only": "R13",
        "written-matched": "R13",
        # R14: the licence slot of an asserter.
        "licence-slot-wrong": "R14",
        # R15: the conflict record.
        "slot-missing": "R15",
        "passed-over-with-slot": "R15",
        "slot-not-of-field": "R15",
        "rule-slot-not-of-field": "R15",
        "coexisting-wrong-slot": "R15",
        "coexisting-with-selected": "R15",
        "coexisting-rule-wrong": "R15",
        "selected-in-declared-slot": "R15",
        "candidate-field-differs": "R15",
        "candidate-names-element": "R15",
        "rule-not-eligibility": "R15",
        "reason-not-naming": "R15",
        "why-not-passed-over": "R15",
        "eligibility-rule-and-reason": "R15",
        "selected-repeated": "R15",
        "no-conclusion-with-selected": "R15",
        "rule-repeated": "R15",
        "grade-pair-invalid": "R15",
        "grade-pair-repeated": "R15",
        "candidates-too-few": "R15",
        "candidate-repeated": "R15",
        "no-conclusion-unknown": "R15",
        "record-kind-wrong": "R15",
        "record-schema-wrong": "R15",
        # R16: always written, never written.
        "facet-missing": "R16",
        "method-read-written": "R16",
        # The one-Tool rule.
        "tool-differs": _ONE_TOOL,
        # The grammar of the claim string.
        "empty-string": _GRAMMAR,
        "bad-separator": _GRAMMAR,
        "no-key": _GRAMMAR,
        "unknown-key": _GRAMMAR,
        "repeated-key": _GRAMMAR,
        "no-source": _GRAMMAR,
        # The shape of the JSON record and of a version 2 fields statement.
        "value-not-string": _GRAMMAR,
        "legacy-key": _GRAMMAR,
        "statement-schema-wrong": _GRAMMAR,
        "statement-kind-wrong": _GRAMMAR,
        "statement-key-unknown": _GRAMMAR,
        "map-not-object": _GRAMMAR,
        "map-empty": _GRAMMAR,
        "key-not-string": _GRAMMAR,
        "entry-not-object": _GRAMMAR,
        "key-in-both-maps": _GRAMMAR,
        "list-not-array": _GRAMMAR,
        "list-empty": _GRAMMAR,
        # The shape of a conflict statement.
        "key-missing": _GRAMMAR,
        "pair-not-places": _GRAMMAR,
    }
)


@dataclass(frozen=True)
class ClaimProblem:
    """One problem a check or the parser found: its *code* (a key of
    :data:`PROBLEM_CODES`), the *rule* it breaks (the code's value there)
    and the *place* it is at.

    *place* is a key path that never holds text of the value checked:
    ``""`` for the whole object; a key in lower case (``asserter``,
    ``basis``, ``kind``, ``change``, ``written``, ``tool``, ``no_conclusion``)
    for a claim or a record; ``candidate[1].basis`` for a key of a
    candidate, ``grade[0]`` and ``rule[0]`` for a grade and a slot's rule of
    a conflict record, all counted from 0 as in the record's tuples;
    ``<vocabulary>[2]`` for a value of a vocabulary, counted from 0;
    ``segment[3]`` (or ``segment[3].basis``, naming the key) for a segment
    of a claim string, counted from 1 as the parser counts them;
    ``key[2]`` for a key of a JSON record that is not one of its keys,
    ``resolution.key[0]`` and ``resolution[1]`` for a key and a value of a
    numbered key's object, and
    ``fields[1]`` or ``legacy[0]`` (``fields[1].basis`` for a key of its
    record) for an entry of a ``fields`` statement, each counted from 0 in
    the sorted order of the keys."""

    code: str
    rule: str
    place: str


def problem(code: str, place: str = "") -> ClaimProblem:
    """The :class:`ClaimProblem` of *code* at *place*, with its rule from
    :data:`PROBLEM_CODES`; *code* is one of its keys."""
    return ClaimProblem(code, PROBLEM_CODES[code], place)
