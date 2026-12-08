# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of the claim model that code can check.

:func:`claim_problems` checks one :class:`~pitloom.core.claim._records.Claim`,
:func:`outcome_problems` one
:class:`~pitloom.core.claim._records.SourceOutcome`, and
:func:`vocabulary_problems` the vocabularies themselves;
:func:`pitloom.core.claim._check_conflict.conflict_problems` checks a
conflict record with the facet rules of this module. Each returns its
problems as a tuple of strings in a fixed order, empty when there is none;
each problem starts with the rule it breaks (``R3: ...``), numbered as in
the plan of the claim model, and a problem of a candidate with its place
(``candidate 1: R9: ...``). Nothing is raised: a parsed fragment can break
any rule, and the caller decides what to do with it.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._check_conflict` (the rules of a
conflict record), :mod:`pitloom.core.claim._defaults` (the defaults the
rules lean on), :mod:`pitloom.core.claim._techniques`,
:mod:`pitloom.core.claim._reasons`.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from pitloom.core.claim import _vocab as v
from pitloom.core.claim._defaults import default_basis, effective_method
from pitloom.core.claim._reasons import reasons_of_outcome
from pitloom.core.claim._techniques import TECHNIQUES, technique_class

if TYPE_CHECKING:
    from collections.abc import Iterable

    from pitloom.core.claim._records import (
        Candidate,
        ChangeSteps,
        Claim,
        SourceOutcome,
        SourceRef,
    )
    from pitloom.core.claim._vocab import Asserter, Basis, MethodClass

__all__ = [
    "ALLOWED_PAIRS",
    "SHARED_WORDS",
    "claim_problems",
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
# The change kinds whose result hangs on the tool's version (method.md).
_TOOL_CHANGES: Final = frozenset({v.CHANGE_RESPELLED, v.CHANGE_EXPANDED})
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


def member_problems(key: str, value: str | None, values: Iterable[str]) -> list[str]:
    """R1: *value*, when given, is one of *values*, the closed list *key*."""
    if value is None or value in values:
        return []
    return [f"R1: {key} {value!r} is not a value of its closed list"]


def _facet_lists(facets: _Facets) -> list[str]:
    kind = None if facets.source is None else facets.source.kind
    problems = [
        *member_problems("Asserter", facets.asserter, v.ASSERTERS),
        *member_problems("Basis", facets.basis, v.BASES),
        *member_problems("Method", facets.method, v.METHOD_CLASSES),
        *member_problems("Kind", kind, v.SOURCE_KINDS),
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
    if facets.tool is not None:
        return []
    if method == v.MATCHED:
        return ["R9: a matched claim carries Tool"]
    if method == v.PARSED and facets.technique == v.TECHNIQUE_LICENSE_NAME:
        return [f"R9: a {v.TECHNIQUE_LICENSE_NAME} claim carries Tool"]
    return []


def _source(facets: _Facets, method: MethodClass | None) -> list[str]:
    if facets.source is None:
        if facets.asserter == v.SBOM_TOOL and method == v.SYNTHESIZED:
            return []
        return ["R10: a claim with no Source is sbom-tool and synthesized"]
    if facets.source.kind is None:
        return ["R10: Kind is written on every claim that has a Source"]
    return []


def facet_problems(item: Claim | Candidate, tool: str | None) -> list[str]:
    """The facet rules *item* breaks (R1, R16, R4, R3, R7, R6, R8, R9, R10),
    *tool* being its one ``Tool``; shared by a claim and a candidate."""
    facets = _facets_of(item, tool)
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


def rule_problems(rule: str | None) -> list[str]:
    """R1: *rule*, when given, is a selection or conclusion rule."""
    if rule is None or rule in v.SELECTION_RULES or rule in v.CONCLUSION_RULES:
        return []
    return [f"R1: Rule {rule!r} is not a selection or conclusion rule"]


def _change(
    change: ChangeSteps | None, method: MethodClass | None, tool: str | None
) -> list[str]:
    if change is None:
        return []
    if change.written is None and not change.kinds:
        return ["R13: a Change with no Written and no step is not written"]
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
    if tool is None and _TOOL_CHANGES.intersection(change.kinds):
        problems.append("R9: a respelled or expanded step carries Tool")
    if change.written is not None:
        if all(kind == v.CHANGE_FORM for kind in change.kinds):
            problems.append("R13: Written needs a Change step other than form")
        if method == v.MATCHED:
            problems.append("R13: a matched claim has no Written")
    return problems


def claim_problems(claim: Claim) -> tuple[str, ...]:
    """The rules *claim* breaks, in a fixed order: R1 (closed lists,
    kebab-case), R16 (always written), R4 and R3 (Asserter-Basis pairs), R7
    and R6 (asserter by method), R8 (technique and class), R9 (``matched``,
    ``parsed`` by ``license-name``, carries ``Tool``), R10 (``Source`` and
    ``Kind``), R11 and R12 (budget, value and reason by basis), R1 for
    ``Rule``, then for the change R1 (closed list, each kind once), R9 (a
    ``respelled`` or ``expanded`` step carries ``Tool``) and R13
    (``Written``; an empty change is not written), and the
    one-``Tool`` rule (:attr:`Claim.tool` and the change's tool, when both
    are set, are equal)."""
    change_tool = None if claim.change is None else claim.change.tool
    tool = claim.tool or change_tool
    method = effective_method(claim.asserter, claim.method)
    problems = [
        *facet_problems(claim, tool),
        *_bounds(claim),
        *rule_problems(claim.rule),
        *_change(claim.change, method, tool),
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
