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
conflict record, the claim of each candidate with :func:`claim_problems`.
Each returns its problems as a tuple of
:class:`~pitloom.core.claim._problems.ClaimProblem` in a fixed order,
empty when there is none: each names its code, the rule it breaks
(numbered as in the plan of the claim model) and its place, never text of
the value. Nothing is raised: a parsed fragment can break any rule, and
the caller decides what to do with it.

Pitloom runs :func:`claim_problems` on each claim a writer builds (both
printers of :mod:`pitloom.core.legacy_entry` refuse one with a problem),
and :func:`default_problems` on the run record's default;
:mod:`pitloom.core.field_conflict` and :mod:`pitloom.core.locked_conflict`
run ``conflict_problems`` on each conflict they hold as a record.

See also: :mod:`pitloom.core.claim._check_conflict` (the rules of a
conflict record), :mod:`pitloom.core.claim._defaults` (the defaults the
rules lean on), :mod:`pitloom.core.claim._techniques`,
:mod:`pitloom.core.claim._reasons`.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from pitloom.core.claim import _vocab as v
from pitloom.core.claim import _vocab_outcome as vo
from pitloom.core.claim._agrees import AGREES_KEY, AGREES_VOCABULARIES, entry_values
from pitloom.core.claim._defaults import default_basis, effective_method
from pitloom.core.claim._problems import ClaimProblem, problem
from pitloom.core.claim._reasons import reasons_of_outcome
from pitloom.core.claim._techniques import (
    TECHNIQUE_MERKLE_ROOT,
    TECHNIQUES,
    technique_class,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from pitloom.core.claim._records import (
        Agreeing,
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
    "default_problems",
    "is_kebab_case",
    "location_problems",
    "outcome_problems",
    "vocabulary_problems",
]

_KEBAB: Final = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

#: The bases each asserter may have (basis.md, rule 4).
ALLOWED_PAIRS: Final[Mapping[str, frozenset[str]]] = MappingProxyType(
    {
        v.ORIGINATOR: frozenset({v.DECLARED}),
        v.SBOM_TOOL: frozenset(
            {
                v.DECLARED,
                v.MEASURED,
                v.DETECTED,
                v.INFERRED,
                v.LOWER_BOUND,
                v.NOT_MEASURED,
            }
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
        "pointer": "found: source kind, in the reason lfs-pointer and the "
        "technique pointer-oid",
        "failed": "found: outcome, in the reason download-network-failed",
        "caller": "found: source kind, in the technique caller-frame",
        "split": "found: change kind, in the technique list-split",
        "incompatible": "found: grade, in the reason tool-incompatible",
        "refused": "found: outcome, in the reason address-refused",
        "partial": "found: outcome, in the no-claim reason partial-notice",
    }
)


def is_kebab_case(value: str) -> bool:
    """Whether *value* is lower-case words joined by one hyphen (README,
    rule 3)."""
    return _KEBAB.fullmatch(value) is not None


@dataclass(frozen=True)
class _Facets:
    """The facets of a claim that the rules read together."""

    asserter: Asserter | None
    basis: Basis | None
    method: MethodClass | None
    technique: str | None
    tool: str | None
    source: SourceRef | None


def _facets_of(claim: Claim, tool: str | None) -> _Facets:
    return _Facets(
        claim.asserter, claim.basis, claim.method, claim.technique, tool, claim.source
    )


def member_problems(
    place: str, value: str | None, values: Iterable[str]
) -> list[ClaimProblem]:
    """R1: *value*, when given, is one of *values*, the closed list of the
    key at *place*."""
    if value is None or value in values:
        return []
    return [problem("value-not-in-list", place)]


def _facet_lists(facets: _Facets) -> list[ClaimProblem]:
    kind = None if facets.source is None else facets.source.kind
    problems = [
        *member_problems("asserter", facets.asserter, v.ASSERTERS),
        *member_problems("basis", facets.basis, v.BASES),
        *member_problems("method", facets.method, v.METHOD_CLASSES),
        *member_problems("kind", kind, v.SOURCE_KINDS),
    ]
    if facets.technique is not None and not is_kebab_case(facets.technique):
        problems.append(problem("technique-not-kebab", "technique"))
    return problems


def _written(facets: _Facets) -> list[ClaimProblem]:
    problems = [
        problem("facet-missing", key)
        for key, value in (("asserter", facets.asserter), ("basis", facets.basis))
        if value is None
    ]
    if facets.method == v.READ:
        problems.append(problem("method-read-written", "method"))
    return problems


def _pair(facets: _Facets, method: MethodClass | None) -> list[ClaimProblem]:
    asserter, basis = facets.asserter, facets.basis
    allowed = ALLOWED_PAIRS.get(asserter or "")
    if allowed is None or basis not in v.BASES:
        return []
    if basis in _TOOL_ONLY_BASES and asserter != v.SBOM_TOOL:
        return [problem("basis-tool-only", "basis")]
    if asserter == v.SBOM_TOOL and basis == v.DECLARED:
        # Pitloom states nothing of its own: only a value it derived from
        # what the source states rests on a statement (rule 3).
        return [] if method == v.DERIVED else [problem("tool-declared", "basis")]
    if basis not in allowed:
        return [problem("asserter-basis-pair", "basis")]
    by_method = default_basis(v.SBOM_TOOL, method)
    if (
        asserter == v.SBOM_TOOL
        and basis in _BY_METHOD_BASES
        and by_method is not None
        and by_method != basis
    ):
        return [problem("tool-basis-by-method", "basis")]
    return []


def _asserter_method(facets: _Facets, method: MethodClass | None) -> list[ClaimProblem]:
    asserter = facets.asserter
    if asserter in (v.SBOM_AUTHOR, v.AI_AGENT) and facets.method is not None:
        return [problem("method-not-allowed", "method")]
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
    # A value Pitloom got by a method of its own is sbom-tool's; only the
    # element's own licence text matched stays the originator's.
    return [problem("asserter-not-tool", "asserter")]


def _technique(facets: _Facets, method: MethodClass | None) -> list[ClaimProblem]:
    technique = facets.technique
    if technique is None:
        return []
    if technique in v.STAND_IN_TECHNIQUES:
        return [problem("technique-stand-in", "technique")]
    if method is None:
        return [problem("technique-without-method", "technique")]
    registered = technique_class(technique)
    if registered is None:
        return [problem("technique-unregistered", "technique")]
    if registered != method:
        return [problem("technique-wrong-class", "technique")]
    return []


def _tool(facets: _Facets, method: MethodClass | None) -> list[ClaimProblem]:
    if facets.tool is not None:
        return []
    if method == v.MATCHED:
        return [problem("tool-missing-matched", "tool")]
    if method == v.PARSED and facets.technique == v.TECHNIQUE_LICENSE_NAME:
        return [problem("tool-missing-license-name", "tool")]
    return []


def _source(facets: _Facets, method: MethodClass | None) -> list[ClaimProblem]:
    if facets.source is None:
        # A value Pitloom made up, or a root over the element's own files.
        if facets.asserter == v.SBOM_TOOL and (
            method == v.SYNTHESIZED or facets.technique == TECHNIQUE_MERKLE_ROOT
        ):
            return []
        return [problem("source-missing", "source")]
    if facets.source.kind is None:
        return [problem("kind-missing", "kind")]
    return source_part_problems(facets.source)


def listed_problems(source: SourceRef) -> list[ClaimProblem]:
    """R10: ``Listed`` is written only when it differs from ``Source``,
    and ``Source`` is its NFC form."""
    if source.listed is None:
        return []
    if source.listed == source.label:
        return [problem("listed-same-as-source", "listed")]
    if unicodedata.normalize("NFC", source.listed) != source.label:
        return [problem("listed-not-of-source", "listed")]
    return []


def source_part_problems(source: SourceRef) -> list[ClaimProblem]:
    """R10 for the parts of a source beside its label and kind: of a
    claim's source and of a source outcome's."""
    return location_problems(source.location) + listed_problems(source)


def location_problems(location: str | tuple[str, ...] | None) -> list[ClaimProblem]:
    """R10: a ``Location`` of several keys (a tuple) has at least two; the
    rule of a claim's source and of a source outcome's."""
    if not isinstance(location, tuple):
        return []
    if len(location) < 2:
        return [problem("location-not-several", "location")]
    return []


def _facet_problems(claim: Claim, tool: str | None) -> list[ClaimProblem]:
    """The facet rules *claim* breaks (R1, R16, R4, R3, R7, R6, R8, R9,
    R10), *tool* being its one ``Tool``."""
    facets = _facets_of(claim, tool)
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


def _bounds(claim: Claim) -> list[ClaimProblem]:
    problems: list[ClaimProblem] = []
    if claim.basis == v.LOWER_BOUND and claim.budget is None:
        problems.append(problem("budget-missing", "budget"))
    if claim.basis in (v.LOWER_BOUND, v.NOT_MEASURED) and claim.value is not None:
        problems.append(problem("value-not-allowed", "value"))
    if claim.reason is not None and claim.basis != v.NOT_MEASURED:
        problems.append(problem("reason-not-allowed", "reason"))
    elif claim.basis == v.NOT_MEASURED and claim.reason is None:
        problems.append(problem("reason-missing", "reason"))
    elif claim.reason is not None and claim.reason not in vo.REASONS:
        problems.append(problem("reason-unknown", "reason"))
    return problems


def _reference(claim: Claim, method: MethodClass | None) -> list[ClaimProblem]:
    """R9: ``Reference`` names the reference set of a ``matched`` value."""
    if claim.reference is None or method == v.MATCHED:
        return []
    return [problem("reference-not-matched", "reference")]


def rule_problems(rule: str | None, place: str = "rule") -> list[ClaimProblem]:
    """R1: *rule*, when given, is a selection or conclusion rule; a problem
    is at *place*."""
    if rule is None or rule in v.SELECTION_RULES or rule in v.CONCLUSION_RULES:
        return []
    return [problem("rule-unknown", place)]


def _change(
    change: ChangeSteps | None, method: MethodClass | None, tool: str | None
) -> list[ClaimProblem]:
    if change is None:
        return []
    if change.written is None and not change.kinds:
        return [problem("change-empty", "change")]
    problems = [
        problem("value-not-in-list", "change")
        for kind in change.kinds
        if kind not in v.CHANGE_KINDS
    ]
    counts = Counter(change.kinds)
    problems.extend(
        problem("change-repeated", "change")
        for kind in dict.fromkeys(change.kinds)
        if counts[kind] > 1
    )
    if tool is None and _TOOL_CHANGES.intersection(change.kinds):
        problems.append(problem("tool-missing-change", "tool"))
    if change.written is not None:
        if all(kind == v.CHANGE_FORM for kind in change.kinds):
            problems.append(problem("written-form-only", "written"))
        if method == v.MATCHED:
            problems.append(problem("written-matched", "written"))
    return problems


def _agrees(agrees: tuple[Agreeing, ...]) -> list[ClaimProblem]:
    """The rules the entries of ``agrees`` break, each at
    ``agrees[<i>].<key>``: R1 (closed lists, a kebab-case technique) and
    R10 (an entry names its source)."""
    problems: list[ClaimProblem] = []
    for index, entry in enumerate(agrees):
        place = f"{AGREES_KEY}[{index}]"
        values = entry_values(entry)
        if not entry.source:
            problems.append(problem("source-missing", f"{place}.source"))
        for key, vocabulary in AGREES_VOCABULARIES.items():
            problems += member_problems(f"{place}.{key}", values[key], vocabulary)
        if entry.technique is not None and not is_kebab_case(entry.technique):
            problems.append(problem("technique-not-kebab", f"{place}.technique"))
    return problems


def claim_problems(claim: Claim) -> tuple[ClaimProblem, ...]:
    """The rules *claim* breaks, in a fixed order: R1 (closed lists,
    kebab-case), R16 (always written), R4 and R3 (Asserter-Basis pairs), R7
    and R6 (asserter by method), R8 (technique and class), R9 (``matched``,
    ``parsed`` by ``license-name``, carries ``Tool``), R10 (``Source`` and
    ``Kind``), R9 again (``Reference`` on a ``matched`` claim only), R11
    and R12 (budget, value and reason by basis), R1 for
    ``Rule``, then for the change R1 (closed list, each kind once), R9 (a
    ``respelled`` or ``expanded`` step carries ``Tool``) and R13
    (``Written``; an empty change is not written), R1 and R10 for each
    entry of ``agrees`` (which claim may stand is not checked), and the
    one-``Tool`` rule (:attr:`Claim.tool` and the change's tool, when both
    are set, are equal)."""
    change_tool = None if claim.change is None else claim.change.tool
    tool = claim.tool or change_tool
    method = effective_method(claim.asserter, claim.method)
    problems = [
        *_facet_problems(claim, tool),
        *_reference(claim, method),
        *_bounds(claim),
        *rule_problems(claim.rule),
        *_change(claim.change, method, tool),
        *_agrees(claim.agrees),
    ]
    if claim.tool is not None and change_tool not in (None, claim.tool):
        problems.append(problem("tool-differs", "tool"))
    return tuple(problems)


def default_problems(claim: Claim) -> tuple[ClaimProblem, ...]:
    """The rules a default of the run record breaks: those of
    :func:`claim_problems`, but a default has no source (it holds for
    every element of its types, flip.md O-2), so ``source-missing`` is not
    one."""
    return tuple(
        found for found in claim_problems(claim) if found.code != "source-missing"
    )


def outcome_problems(outcome: SourceOutcome) -> tuple[ClaimProblem, ...]:
    """The rules a source's *outcome* breaks: ``unavailable`` is never
    recorded, ``used`` has no reason, any other outcome has one of the
    reasons it may carry (R12), and the source's ``Kind`` is written and
    a ``Location`` of several keys has at least two (R10)."""
    problems: list[ClaimProblem] = []
    allowed = reasons_of_outcome(outcome.outcome)
    if outcome.outcome == vo.OUTCOME_UNAVAILABLE:
        problems.append(problem("outcome-unavailable", "outcome"))
    elif outcome.outcome == vo.OUTCOME_USED and outcome.reason is not None:
        problems.append(problem("reason-not-allowed", "reason"))
    elif outcome.outcome != vo.OUTCOME_USED and outcome.reason not in allowed:
        problems.append(problem("reason-not-of-outcome", "reason"))
    if outcome.source.kind is None:
        problems.append(problem("kind-missing", "kind"))
    problems += source_part_problems(outcome.source)
    return tuple(problems)


def _default_vocabularies() -> dict[str, tuple[str, ...]]:
    vocabularies = dict(v.VOCABULARIES)
    vocabularies["technique"] = tuple(
        t.name for t in TECHNIQUES if t.name not in v.STAND_IN_TECHNIQUES
    )
    return vocabularies


def vocabulary_problems(
    vocabularies: Mapping[str, Iterable[str]] | None = None,
) -> tuple[ClaimProblem, ...]:
    """The rules the *vocabularies* break (default: every closed vocabulary
    and the technique registry, its stand-ins counted once): R1, every value
    kebab-case; R2, no value in two vocabularies, and no value that is a word
    of another vocabulary's value unless :data:`SHARED_WORDS` lets it
    through. A problem is at ``<vocabulary>[<n>]``: the value's place in
    its vocabulary, counted from 0; for R2, its first place in the first
    by name of the vocabularies that hold it."""
    named = {
        name: tuple(values)
        for name, values in (vocabularies or _default_vocabularies()).items()
    }
    problems = [
        problem("vocabulary-not-kebab", f"{name}[{index}]")
        for name, values in named.items()
        for index, value in enumerate(values)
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
        owner = min(owners[value])
        place = f"{owner}[{named[owner].index(value)}]"
        if len(owners[value]) > 1:
            problems.append(problem("value-in-two-lists", place))
        elif (
            value in words
            and value not in SHARED_WORDS
            and words[value] - owners[value]
        ):
            problems.append(problem("value-is-word-of-other", place))
    return tuple(problems)
