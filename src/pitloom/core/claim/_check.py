# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of the claim model that code can check.

:func:`claim_problems` checks one :class:`~pitloom.core.claim._records.Claim`,
:func:`outcome_problems` one
:class:`~pitloom.core.claim._records.SourceOutcome`,
:func:`conflict_problems` one
:class:`~pitloom.core.claim._records.ConflictRecord`, and
:func:`vocabulary_problems` the vocabularies themselves. Each returns its
problems as a tuple of strings in a fixed order, empty when there is none;
each problem starts with the rule it breaks (``R3: ...``), numbered as in
the plan of the claim model, and a problem of a candidate with its place
(``candidate 1: R9: ...``). Nothing is raised: a parsed fragment can break
any rule, and the caller decides what to do with it.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._defaults` (the defaults the rules lean
on), :mod:`pitloom.core.claim._techniques`, :mod:`pitloom.core.claim._reasons`.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from pitloom.core.claim import _vocab as v
from pitloom.core.claim._defaults import default_basis, effective_method, licence_slot
from pitloom.core.claim._reasons import reasons_of_outcome
from pitloom.core.claim._techniques import TECHNIQUES, technique_class

if TYPE_CHECKING:
    from collections.abc import Iterable

    from pitloom.core.claim._records import (
        Candidate,
        ChangeSteps,
        Claim,
        ConflictRecord,
        SourceOutcome,
        SourceRef,
    )
    from pitloom.core.claim._vocab import Asserter, Basis, MethodClass

__all__ = [
    "ALLOWED_PAIRS",
    "SHARED_WORDS",
    "claim_problems",
    "conflict_problems",
    "is_kebab_case",
    "outcome_problems",
    "vocabulary_problems",
]

_KEBAB: Final = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

#: The bases each asserter may have (basis.md, rule 4).
ALLOWED_PAIRS: Final[Mapping[str, frozenset[str]]] = MappingProxyType(
    {
        v.ORIGINATOR: frozenset({v.DECLARED}),
        v.SBOM_TOOL: frozenset(
            {v.MEASURED, v.DETECTED, v.INFERRED, v.LOWER_BOUND, v.NOT_MEASURED}
        ),
        v.OTHER_PARTY: frozenset({v.DECLARED, v.DETECTED, v.INFERRED}),
        v.AI_AGENT: frozenset({v.INFERRED}),
        v.SBOM_AUTHOR: frozenset({v.DECLARED, v.INFERRED}),
    }
)

# Pitloom's own bases (basis.md, rule 2).
_TOOL_ONLY_BASES: Final = frozenset({v.MEASURED, v.LOWER_BOUND, v.NOT_MEASURED})
# The bases an `sbom-tool` claim has by its method class (rule 4, "by method").
_BY_METHOD_BASES: Final = frozenset({v.MEASURED, v.DETECTED, v.INFERRED})
# The method classes whose value is Pitloom's own determination.
_TOOL_METHODS: Final = frozenset({v.MATCHED, v.DERIVED, v.SYNTHESIZED})

#: Words that are a whole value of one vocabulary and a hyphen-separated
#: word of a value of another (rule R2), each with why it is let through.
#: All were found by :func:`vocabulary_problems` and wait for a review.
SHARED_WORDS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "synthesized": "found: method class, in the rule synthesized-yields",
        "environment": "found: source kind, in the rule running-environment",
        "pointer": "found: source kind, in the reason lfs-pointer",
        "failed": "found: outcome, in the reason download-network-failed",
        "caller": "found: source kind, in the technique caller-frame",
        "split": "found: change kind (provisional), in the technique list-split",
    }
)


def is_kebab_case(value: str) -> bool:
    """Whether *value* is lower-case words joined by one hyphen (README,
    rule 3)."""
    return _KEBAB.fullmatch(value) is not None


@dataclass(frozen=True)
class _Facets:
    """The facets a claim and a candidate share."""

    asserter: Asserter | None
    basis: Basis | None
    method: MethodClass | None
    technique: str | None
    tool: str | None
    source: SourceRef | None


def _facets_of(item: Claim | Candidate, tool: str | None) -> _Facets:
    return _Facets(
        item.asserter, item.basis, item.method, item.technique, tool, item.source
    )


def _member(key: str, value: str | None, values: Iterable[str]) -> list[str]:
    if value is None or value in values:
        return []
    return [f"R1: {key} {value!r} is not a value of its closed list"]


def _facet_lists(facets: _Facets) -> list[str]:
    kind = None if facets.source is None else facets.source.kind
    problems = [
        *_member("Asserter", facets.asserter, v.ASSERTERS),
        *_member("Basis", facets.basis, v.BASES),
        *_member("Method", facets.method, v.METHOD_CLASSES),
        *_member("Kind", kind, v.SOURCE_KINDS),
    ]
    if facets.technique is not None and not is_kebab_case(facets.technique):
        problems.append(f"R1: Technique {facets.technique!r} is not kebab-case")
    return problems


def _written(facets: _Facets) -> list[str]:
    problems = [
        f"R16: {key} is not written"
        for key, value in (("Asserter", facets.asserter), ("Basis", facets.basis))
        if value is None
    ]
    if facets.method == v.READ:
        problems.append("R16: Method read is the default and never written")
    return problems


def _pair(facets: _Facets, method: MethodClass | None) -> list[str]:
    asserter, basis = facets.asserter, facets.basis
    allowed = ALLOWED_PAIRS.get(asserter or "")
    if allowed is None or basis not in v.BASES:
        return []
    if basis in _TOOL_ONLY_BASES and asserter != v.SBOM_TOOL:
        return [f"R4: Basis {basis} goes with sbom-tool only, not {asserter}"]
    if asserter == v.SBOM_TOOL and basis == v.DECLARED:
        return ["R4: sbom-tool never has Basis declared"]
    if basis not in allowed:
        return [f"R3: Asserter {asserter} does not go with Basis {basis}"]
    by_method = default_basis(v.SBOM_TOOL, method)
    if (
        asserter == v.SBOM_TOOL
        and basis in _BY_METHOD_BASES
        and by_method is not None
        and by_method != basis
    ):
        return [f"R3: an sbom-tool claim by Method {method} has Basis {by_method}"]
    return []


def _asserter_method(facets: _Facets, method: MethodClass | None) -> list[str]:
    asserter = facets.asserter
    if asserter in (v.SBOM_AUTHOR, v.AI_AGENT) and facets.method is not None:
        return [f"R7: a claim by {asserter} has no Method"]
    kind = None if facets.source is None else facets.source.kind
    if asserter not in (v.ORIGINATOR, v.OTHER_PARTY) or method not in _TOOL_METHODS:
        return []
    if kind == v.KIND_FRAGMENT:
        return []
    if (
        asserter == v.ORIGINATOR
        and method == v.MATCHED
        and facets.technique == v.TECHNIQUE_LICENSE_TEXT
        and kind != v.KIND_LINKED_DOCUMENT
    ):
        return []
    return [
        f"R6: a value Pitloom got by Method {method} is sbom-tool's, not {asserter}'s"
        " (only the element's own licence text matched stays the originator's)"
    ]


def _technique(facets: _Facets, method: MethodClass | None) -> list[str]:
    technique = facets.technique
    if technique is None:
        return []
    if technique in v.STAND_IN_TECHNIQUES:
        return [f"R8: Technique {technique} marks a stand-in, which is no claim"]
    if method is None:
        return ["R8: a claim with no Method has no Technique"]
    registered = technique_class(technique)
    if registered is None:
        return [f"R8: Technique {technique!r} is not registered"]
    if registered != method:
        return [f"R8: Technique {technique} belongs to {registered}, not {method}"]
    return []


def _tool(facets: _Facets, method: MethodClass | None) -> list[str]:
    if method == v.MATCHED and facets.tool is None:
        return ["R9: a matched claim carries Tool"]
    return []


def _source(facets: _Facets, method: MethodClass | None) -> list[str]:
    if facets.source is None:
        if facets.asserter == v.SBOM_TOOL and method == v.SYNTHESIZED:
            return []
        return ["R10: a claim with no Source is sbom-tool and synthesized"]
    if facets.source.kind is None:
        return ["R10: Kind is written on every claim that has a Source"]
    return []


def _facet_problems(facets: _Facets) -> list[str]:
    method = effective_method(facets.asserter, facets.method)
    return [
        *_facet_lists(facets),
        *_written(facets),
        *_pair(facets, method),
        *_asserter_method(facets, method),
        *_technique(facets, method),
        *_tool(facets, method),
        *_source(facets, method),
    ]


def _bounds(claim: Claim) -> list[str]:
    problems: list[str] = []
    if claim.basis == v.LOWER_BOUND and claim.budget is None:
        problems.append("R11: a lower-bound claim carries Budget")
    if claim.basis in (v.LOWER_BOUND, v.NOT_MEASURED) and claim.value is not None:
        problems.append(f"R11: a {claim.basis} claim holds no value")
    if claim.reason is not None and claim.basis != v.NOT_MEASURED:
        problems.append("R12: Reason goes only with not-measured or an outcome")
    elif claim.basis == v.NOT_MEASURED and claim.reason is None:
        problems.append("R12: a not-measured claim carries Reason")
    elif claim.reason is not None and claim.reason not in v.REASONS:
        problems.append(f"R12: Reason {claim.reason!r} is not a reason")
    return problems


def _rule(rule: str | None) -> list[str]:
    if rule is None or rule in v.SELECTION_RULES or rule in v.CONCLUSION_RULES:
        return []
    return [f"R1: Rule {rule!r} is not a selection or conclusion rule"]


def _change(change: ChangeSteps | None, method: MethodClass | None) -> list[str]:
    if change is None:
        return []
    problems = [
        f"R1: Change {kind!r} is not a value of its closed list"
        for kind in change.kinds
        if kind not in v.CHANGE_KINDS
    ]
    counts = Counter(change.kinds)
    problems.extend(
        f"R1: Change {kind!r} is repeated"
        for kind in dict.fromkeys(change.kinds)
        if counts[kind] > 1
    )
    if change.written is not None:
        if all(kind == v.CHANGE_FORM for kind in change.kinds):
            problems.append("R13: Written needs a Change step other than form")
        if method == v.MATCHED:
            problems.append("R13: a matched claim has no Written")
    return problems


def claim_problems(claim: Claim) -> tuple[str, ...]:
    """The rules *claim* breaks, in a fixed order: R1 (closed lists,
    kebab-case), R16 (always written), R4 and R3 (Asserter-Basis pairs), R7
    and R6 (asserter by method), R8 (technique and class), R9 (``matched``
    carries ``Tool``), R10 (``Source`` and ``Kind``), R11 and R12 (budget,
    value and reason by basis), R1 for ``Rule``, R13 (``Written``), and the
    one-``Tool`` rule (:attr:`Claim.tool` and the change's tool, when both
    are set, are equal)."""
    change_tool = None if claim.change is None else claim.change.tool
    facets = _facets_of(claim, claim.tool or change_tool)
    method = effective_method(claim.asserter, claim.method)
    problems = [
        *_facet_problems(facets),
        *_bounds(claim),
        *_rule(claim.rule),
        *_change(claim.change, method),
    ]
    if claim.tool is not None and change_tool not in (None, claim.tool):
        problems.append("Tool: the claim's and the change's Tool differ")
    return tuple(problems)


def outcome_problems(outcome: SourceOutcome) -> tuple[str, ...]:
    """The rules a source's *outcome* breaks: ``unavailable`` is never
    recorded, ``used`` has no reason, any other outcome has one of the
    reasons it may carry (R12), and the source's ``Kind`` is written
    (R10)."""
    problems: list[str] = []
    allowed = reasons_of_outcome(outcome.outcome)
    if outcome.outcome == v.OUTCOME_UNAVAILABLE:
        problems.append("R12: the outcome unavailable is never recorded")
    elif outcome.outcome == v.OUTCOME_USED and outcome.reason is not None:
        problems.append("R12: a used source has no Reason")
    elif outcome.outcome != v.OUTCOME_USED and outcome.reason not in allowed:
        problems.append(
            f"R12: Reason {outcome.reason!r} is not one of outcome {outcome.outcome}"
        )
    if outcome.source.kind is None:
        problems.append("R10: Kind is written on every source")
    return tuple(problems)


def _slot(record: ConflictRecord, candidate: Candidate) -> list[str]:
    problems = _member("status", candidate.status, v.CANDIDATE_STATUSES)
    if candidate.slot is None and candidate.status != v.PASSED_OVER:
        problems.append("R15: a candidate with no slot is passed-over")
    if candidate.status == v.COEXISTING and candidate.slot != v.DECLARED_LICENSE_SLOT:
        problems.append("R15: coexisting is only in the declared licence slot")
    if candidate.status == v.SELECTED and candidate.slot == v.DECLARED_LICENSE_SLOT:
        problems.append("R15: the declared licence slot takes coexisting values")
    if record.field == v.LICENSE_FIELD and candidate.slot is not None:
        kind = None if candidate.source is None else candidate.source.kind
        expected = licence_slot(candidate.asserter, kind)
        if candidate.slot != expected:
            problems.append(
                f"R14: a licence by {candidate.asserter} fills {expected},"
                f" not {candidate.slot}"
            )
    return problems


def _why_passed(candidate: Candidate) -> list[str]:
    rule, reason = candidate.rule, candidate.reason
    problems: list[str] = []
    if rule is not None and rule not in v.SELECTION_RULES:
        problems.append(f"R15: rule {rule!r} is not a selection rule")
    if reason is not None and reason not in v.NO_CLAIM_REASONS:
        problems.append(f"R15: reason {reason!r} is not a no-claim reason")
    if (rule, reason) != (None, None) and candidate.status != v.PASSED_OVER:
        problems.append("R15: only a passed-over candidate carries rule or reason")
    if rule is not None and reason is not None:
        problems.append("R15: a candidate carries a rule or a reason, not both")
    return problems


def _candidate(record: ConflictRecord, candidate: Candidate) -> list[str]:
    facets = _facets_of(candidate, candidate.tool)
    return [
        *_facet_problems(facets),
        *_slot(record, candidate),
        *_why_passed(candidate),
    ]


def _selected(record: ConflictRecord) -> list[str]:
    counts = Counter(c.slot for c in record.candidates if c.status == v.SELECTED)
    return [
        f"R15: slot {slot} has {count} selected candidates"
        for slot, count in sorted(counts.items(), key=lambda item: str(item[0]))
        if count > 1
    ]


def _rules(record: ConflictRecord) -> list[str]:
    problems = [p for _, rule in record.rules for p in _rule(rule)]
    counts = Counter(slot for slot, _ in record.rules)
    problems.extend(
        f"R15: slot {slot} has {count} rules"
        for slot, count in sorted(counts.items())
        if count > 1
    )
    return problems


def _grades(record: ConflictRecord) -> list[str]:
    problems: list[str] = []
    size = len(record.candidates)
    seen: set[tuple[int, int]] = set()
    for grade in record.grades:
        first, second = grade.pair
        key = (min(first, second), max(first, second))
        if first == second or not (0 <= first < size and 0 <= second < size):
            problems.append(f"R15: grade pair {grade.pair} names no two candidates")
        elif key in seen:
            problems.append(f"R15: grade pair {grade.pair} is graded twice")
        seen.add(key)
        problems.extend(_member("grade", grade.grade, v.GRADES))
    return problems


def _envelope(record: ConflictRecord) -> list[str]:
    problems: list[str] = []
    if len(record.candidates) < 2:
        problems.append("R15: a conflict record holds at least two candidates")
    if record.no_conclusion not in (None, *v.NO_CONCLUSION_REASONS):
        problems.append(f"R15: no conclusion {record.no_conclusion!r} is not known")
    if record.kind not in (None, v.CONFLICT_KIND):
        problems.append(f"R15: kind {record.kind!r} is not {v.CONFLICT_KIND}")
    if record.schema not in (None, v.CONFLICT_SCHEMA):
        problems.append(f"R15: schema {record.schema!r} is not {v.CONFLICT_SCHEMA}")
    return problems


def conflict_problems(record: ConflictRecord) -> tuple[str, ...]:
    """The rules a conflict *record* breaks: per candidate (prefixed with its
    place) the facet rules of :func:`claim_problems`, its status and slot
    (R15), for a licence the slot of its asserter (R14), and its selection
    rule or no-claim reason, one at most and only when ``passed-over``
    (R15); then at most
    one ``selected`` per slot, one rule per slot from the registries, the
    grades, and the record's own keys (R15)."""
    problems = [
        f"candidate {place}: {problem}"
        for place, candidate in enumerate(record.candidates)
        for problem in _candidate(record, candidate)
    ]
    problems.extend(_selected(record))
    problems.extend(_rules(record))
    problems.extend(_grades(record))
    problems.extend(_envelope(record))
    return tuple(problems)


def _default_vocabularies() -> dict[str, tuple[str, ...]]:
    vocabularies = dict(v.VOCABULARIES)
    vocabularies["technique"] = tuple(
        t.name for t in TECHNIQUES if t.name not in v.STAND_IN_TECHNIQUES
    )
    return vocabularies


def vocabulary_problems(
    vocabularies: Mapping[str, Iterable[str]] | None = None,
) -> tuple[str, ...]:
    """The rules the *vocabularies* break (default: every closed vocabulary
    and the technique registry, its stand-ins counted once): R1, every value
    kebab-case; R2, no value in two vocabularies, and no value that is a word
    of another vocabulary's value unless :data:`SHARED_WORDS` lets it
    through."""
    named = {
        name: tuple(values)
        for name, values in (vocabularies or _default_vocabularies()).items()
    }
    problems = [
        f"R1: {name} value {value!r} is not kebab-case"
        for name, values in named.items()
        for value in values
        if not is_kebab_case(value)
    ]
    owners: dict[str, set[str]] = {}
    words: dict[str, set[str]] = {}
    for name, values in named.items():
        for value in values:
            owners.setdefault(value, set()).add(name)
            parts = value.split("-")
            for word in parts if len(parts) > 1 else ():
                words.setdefault(word, set()).add(name)
    for value in sorted(owners):
        if len(owners[value]) > 1:
            problems.append(f"R2: {value} is in {', '.join(sorted(owners[value]))}")
        elif value in words and value not in SHARED_WORDS:
            others = sorted(words[value] - owners[value])
            if others:
                problems.append(f"R2: {value} is a word of {', '.join(others)}")
    return tuple(problems)
