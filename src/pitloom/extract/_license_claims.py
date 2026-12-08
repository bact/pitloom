# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed licence results as records of the claim model.

:func:`statement_claims` turns one licence statement read alone
(:class:`~pitloom.extract._license_statement.LicenseStatement`) into the
``originator`` claim of the licence it declares, or, when it declares
none, a source outcome ``inconclusive`` (read, no claim) with its reason.
:func:`conclusion_claims` does so for every statement of one element and
adds the ``sbom-tool`` claim of the licence concluded
(:class:`~pitloom.extract._license_conclude.Conclusion`) and, where the
statements conflict, nothing is concluded or a licence was passed over, a
conflict record with its candidates, their statuses, grades and the rule
of each slot.

Every typed value is mapped to a constant of the vocabularies. A typed
value with no constant is never dropped silently nor forced into one: it
is listed in :data:`UNMAPPED` and reported, each time it is met, in
:attr:`ClaimRecords.unmapped`.

The policy of where an outcome is recorded (always for a file of the
root, for a dependency only when the file acted) is the caller's: these
functions give one for every statement.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim` (the vocabularies and records),
:mod:`pitloom.extract._license_statement`,
:mod:`pitloom.extract._license_conclude` and
:mod:`pitloom.extract._license_relation` (the typed results read here).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from importlib.metadata import version
from itertools import combinations
from types import MappingProxyType
from typing import Final, NamedTuple

from pitloom.core import claim as vocab
from pitloom.core.claim import (
    Candidate,
    CandidateStatus,
    ChangeKind,
    ChangeSteps,
    Claim,
    ConflictGrade,
    ConflictRecord,
    Grade,
    MethodClass,
    SourceOutcome,
    SourceRef,
)
from pitloom.core.internal_error import InternalError
from pitloom.extract import _license_conclude as conclude
from pitloom.extract import _license_rules as rules
from pitloom.extract import _license_statement as typed
from pitloom.extract._license_notice import is_licence_file_name
from pitloom.extract._license_relation import DIFFERS, VARIANT, relate
from pitloom.extract._license_resolve import resolve_value

#: The licence that excludes any licence (a grade of its own).
_NONE: Final = "NONE"


class Unmapped(NamedTuple):
    """A typed value with no constant in the vocabularies: *what* names
    the typed vocabulary or the fact missing, *value* the typed value, and
    *label* the statement it came from, when one did."""

    what: str
    value: str
    label: str | None = None


class ClaimRecords(NamedTuple):
    """The records of a statement, or of the statements of one element:
    the *claims* (each declared licence, then the one concluded), the
    *outcomes* of the sources read that gave no claim, the *conflict*
    record or ``None``, and every typed value met with no constant
    (*unmapped*)."""

    claims: tuple[Claim, ...] = ()
    outcomes: tuple[SourceOutcome, ...] = ()
    conflict: ConflictRecord | None = None
    unmapped: tuple[Unmapped, ...] = ()


#: How a statement was read, as a method class: ``read`` is the default
#: and never written (method.md), so ``None``.
_METHODS: Final[Mapping[str, MethodClass | None]] = MappingProxyType(
    {typed.READ: None, typed.MATCHED: vocab.MATCHED}
)

#: The reason of a statement read that declares none and names licences;
#: its values are :data:`pitloom.core.claim.NAMING_NO_CLAIM_REASONS`.
_NAMING: Final[Mapping[str, str]] = MappingProxyType(
    {
        typed.NOTICE: vocab.NO_CLAIM_PARTIAL_NOTICE,
        typed.TIE: vocab.NO_CLAIM_TIE_UNBROKEN,
        typed.NEAR_MISS: vocab.NO_CLAIM_NEAR_MISS,
        typed.SEVERAL_TEXTS: vocab.NO_CLAIM_SEVERAL_TEXTS,
    }
)

#: The rule of a conclusion, as a constant of the conclusion rules.
_CONCLUSION_RULES: Final[Mapping[str, str]] = MappingProxyType(
    {
        rules.VARIANT_DEFAULT: vocab.CONCLUSION_VARIANT_DEFAULT,
        conclude.NARROWED: vocab.CONCLUSION_NARROWED,
        rules.TEXT_VARIANT: vocab.CONCLUSION_TEXT_VARIANT,
        rules.STATED_TWIN: vocab.CONCLUSION_STATED_TWIN,
        rules.STATED_TIE: vocab.CONCLUSION_STATED_TIE,
        rules.STATED_AGREES: vocab.CONCLUSION_STATED_AGREES,
        conclude.STATEMENTS_AGREE: vocab.CONCLUSION_STATEMENTS_AGREE,
        conclude.SOLE_STATEMENT: vocab.CONCLUSION_SOLE_STATEMENT,
    }
)

#: Why nothing is concluded, as the conflict record's own key: a source's
#: no-claim reason carried up keeps its constant; a reason not here is not
#: written and is reported.
_NO_CONCLUSION: Final[Mapping[str, str]] = MappingProxyType(
    {
        conclude.NO_STATEMENT: vocab.NO_CONCLUSION_NO_STATEMENT,
        conclude.SEVERAL: vocab.NO_CLAIM_SEVERAL_TEXTS,
        conclude.STATEMENTS_DIFFER: vocab.NO_CONCLUSION_DIFFERS,
        conclude.RELATION_UNKNOWN: vocab.NO_CONCLUSION_RELATION_UNKNOWN,
        conclude.NOTICE_NOT_AGREED: vocab.NO_CONCLUSION_NOTICE_NOT_AGREED,
        conclude.TIE_UNBROKEN: vocab.NO_CLAIM_TIE_UNBROKEN,
        conclude.NOT_COMBINED: vocab.NO_CONCLUSION_NOT_COMBINED,
        conclude.STATEMENT_BLOCKS: vocab.NO_CONCLUSION_STATEMENT_BLOCKS,
    }
)

#: Every typed value with no constant. A statement not read (blank, a
#: placeholder, a database that cannot be used) and a licence file that
#: matches nothing (a custom text, not built) give no record.
UNMAPPED: Final[tuple[Unmapped, ...]] = (
    Unmapped("outcome", typed.NOT_READ),
    Unmapped("licence-file-outcome", typed.NO_MATCH),
)


def licenseid_tool() -> str:
    """The ``Tool`` of a match: LicenseID and its installed version."""
    return f"licenseid=={version('licenseid')}"


def statement_source(statement: typed.LicenseStatement) -> SourceRef:
    """The source of *statement* when the caller names none: a file by its
    path, ``package-file``; a value by its label, with no kind (the
    statement does not say which file holds it)."""
    if statement.path is not None:
        return SourceRef(label=statement.path, kind=vocab.KIND_PACKAGE_FILE)
    return SourceRef(label=statement.label)


def _facets(
    statement: typed.LicenseStatement, source: SourceRef, value: str, tool: str
) -> Claim:
    """The ``originator`` claim of *value*, read or matched from *source*
    as *statement* was: a match of the element's own text is ``declared``
    too, with its technique and *tool*."""
    method = _METHODS[statement.method]
    matched = method == vocab.MATCHED
    return Claim(
        field=vocab.LICENSE_FIELD,
        source=source,
        asserter=vocab.ORIGINATOR,
        method=method,
        technique=vocab.TECHNIQUE_LICENSE_TEXT if matched else None,
        tool=tool if matched else None,
        basis=vocab.DECLARED,
        value=value,
    )


def _change(
    claim: Claim, written: str, label: str, tool: str | None
) -> tuple[Claim, tuple[Unmapped, ...]]:
    """*claim*, a read value written as *written*, with the steps LicenseID
    took from *written* to its value, by *tool* (the resolver's own when
    ``None``); reported, with the statement's *label*, when it reads none."""
    value = str(claim.value)
    resolved = resolve_value(written)
    if resolved is None:
        unread = written != value
        return claim, (Unmapped("change", written, label),) if unread else ()
    kinds: tuple[ChangeKind, ...] = ()
    if resolved.decided:
        kinds += (vocab.CHANGE_RESPELLED,)
    if resolved.expansions:
        kinds += (vocab.CHANGE_EXPANDED,)
    superseded = "; ".join(resolved.deprecated) or None
    if not kinds:
        change = ChangeSteps(kinds=(vocab.CHANGE_FORM,)) if written != value else None
        return replace(claim, change=change, superseded=superseded), ()
    steps = ", ".join(resolved.steps) or resolved.category
    done = f"{written} -> {value} ({steps})"
    expanded = ", ".join(resolved.expansions)
    change = ChangeSteps(written=written, kinds=kinds, tool=tool or resolved.tool)
    return replace(
        claim,
        change=change,
        superseded=superseded,
        resolutions=(done,) if resolved.decided else (),
        expansions=(expanded,) if expanded else (),
    ), ()


def _no_claim(statement: typed.LicenseStatement) -> Unmapped | str:
    """The reason of *statement*, read with no licence declared; the typed
    value reported when it has none."""
    outcome = statement.outcome
    if outcome in _NAMING:
        return _NAMING[outcome]
    if outcome == typed.NO_MATCH:
        if statement.path is None:
            return vocab.NO_CLAIM_NAMES_NO_LICENSE
        if not is_licence_file_name(statement.path):
            return vocab.NO_CLAIM_NO_MATCH
        return Unmapped("licence-file-outcome", outcome, statement.label)
    return Unmapped("outcome", outcome, statement.label)


def statement_claims(
    statement: typed.LicenseStatement,
    *,
    source: SourceRef | None = None,
    tool: str | None = None,
    element: str | None = None,
) -> ClaimRecords:
    """The records of *statement*, about *element*: the ``originator``
    claim of the licence it declares, or the outcome ``inconclusive`` with
    its reason when it declares none. *source* is where it was read
    (:func:`statement_source` when ``None``: a value's kind is then
    reported missing); *tool* the one ``Tool`` of its match and change
    steps (when ``None``: :func:`licenseid_tool` for a match, the
    resolver's own for a change)."""
    unmapped: tuple[Unmapped, ...] = ()
    if source is None:
        source = statement_source(statement)
        if source.kind is None:
            unmapped = (Unmapped("source-kind", statement.label, statement.label),)
    expression = statement.expression
    if expression is not None:
        claim = _facets(statement, source, expression, tool or licenseid_tool())
        claim = replace(claim, element=element)
        if claim.method is None and statement.written is not None:
            claim, more = _change(claim, statement.written, statement.label, tool)
            unmapped += more
        return ClaimRecords(claims=(claim,), unmapped=unmapped)
    reason = _no_claim(statement)
    if isinstance(reason, Unmapped):
        return ClaimRecords(unmapped=(*unmapped, reason))
    outcome = SourceOutcome(
        source=source, outcome=vocab.OUTCOME_INCONCLUSIVE, reason=reason
    )
    outcome = replace(outcome, element=element)
    return ClaimRecords(outcomes=(outcome,), unmapped=unmapped)


def _candidate(
    claim: Claim,
    status: CandidateStatus,
    slot: str | None,
    *,
    rule: str | None = None,
    reason: str | None = None,
) -> Candidate:
    """*claim* as a candidate of a conflict record; a ``passed-over`` one
    with the *rule* that passed it over or the no-claim *reason* of its
    source."""
    change_tool = claim.change.tool if claim.change is not None else None
    return Candidate(
        value=str(claim.value),
        status=status,
        slot=slot,
        asserter=claim.asserter,
        basis=claim.basis,
        method=claim.method,
        technique=claim.technique,
        tool=claim.tool or change_tool,
        source=claim.source,
        rule=rule,
        reason=reason,
    )


class _Passed(NamedTuple):
    """The candidates passed over and the typed values met with no
    constant."""

    candidates: tuple[Candidate, ...]
    unmapped: tuple[Unmapped, ...]


def _passed_over(
    statements: Sequence[typed.LicenseStatement],
    sources: Sequence[SourceRef],
    conclusion: conclude.Conclusion,
    tool: str,
) -> _Passed:
    """The candidates of *statements* that fill no slot, in the order of
    the statements: each value left out (it cannot be compared), and each
    licence a statement names without declaring it, whether or not a
    licence is concluded (only the blocker's when one blocks)."""
    found: list[Candidate] = []
    unmapped: list[Unmapped] = []
    blocks = conclusion.reason == conclude.STATEMENT_BLOCKS
    for statement, source in zip(statements, sources, strict=True):
        if statement.expression is not None:
            continue
        if statement.path is None and statement.label in conclusion.left_out:
            if statement.written is None:
                unmapped.append(
                    Unmapped("left-out-text", statement.outcome, statement.label)
                )
                continue
            claim = _facets(statement, source, statement.written, tool)
            rule = vocab.RULE_NOT_COMPARABLE
            found.append(_candidate(claim, vocab.PASSED_OVER, None, rule=rule))
            continue
        place = statement.path or statement.label
        if statement.outcome not in _NAMING or (
            blocks and place != conclusion.blocked_by
        ):
            continue
        reason = _NAMING[statement.outcome]
        for licence in statement.candidates:
            if licence == conclusion.expression:  # the concluded one lost nothing
                continue
            # Named by the reading, never declared: the detection is Pitloom's.
            claim = replace(
                _facets(statement, source, licence, tool),
                asserter=vocab.SBOM_TOOL,
                basis=vocab.DETECTED,
            )
            found.append(_candidate(claim, vocab.PASSED_OVER, None, reason=reason))
    return _Passed(tuple(found), tuple(unmapped))


def _grade(
    left: typed.LicenseStatement, right: typed.LicenseStatement
) -> ConflictGrade | None:
    """The grade of two declared licences that may conflict: ``incompatible``
    for ``NONE`` against a licence and for two variants each spelt out
    that differ; ``compatible`` for any other two that differ; ``None``
    when Pitloom cannot tell (no conflict, or an unknown relation)."""
    if (left.expression == _NONE) != (right.expression == _NONE):
        return vocab.INCOMPATIBLE
    relation = relate(left, right)
    if relation.kind != DIFFERS:
        return None
    spelt = left.variant_stated is True and right.variant_stated is True
    variant = relation.levels == (VARIANT,)
    return vocab.INCOMPATIBLE if spelt and variant else vocab.COMPATIBLE


def _grades(declared: Sequence[typed.LicenseStatement]) -> tuple[Grade, ...]:
    """The grade of each pair of *declared* that Pitloom can grade, by
    their places."""
    found: list[Grade] = []
    for (i, left), (j, right) in combinations(enumerate(declared), 2):
        grade = _grade(left, right)
        if grade is not None:
            found.append(Grade((i, j), grade))
    return tuple(found)


def _no_conclusion(
    conclusion: conclude.Conclusion,
) -> tuple[str | None, tuple[Unmapped, ...]]:
    """The conflict record's key for why nothing is concluded, and the
    reason reported, not written, when it has no constant."""
    reason = conclusion.reason
    if conclusion.expression is not None or reason is None:
        return None, ()
    if reason in _NO_CONCLUSION:
        return _NO_CONCLUSION[reason], ()
    return None, (Unmapped("no-conclusion", reason),)


def _concluded_claim(
    conclusion: conclude.Conclusion, element: str | None
) -> tuple[Claim | None, tuple[Unmapped, ...]]:
    """The ``sbom-tool`` claim of the licence concluded, composed from the
    originator's statements, with its rule; ``None`` when none is."""
    if conclusion.expression is None:
        return None, ()
    rule = _CONCLUSION_RULES.get(str(conclusion.rule))
    unmapped = () if rule is not None else (Unmapped("rule", str(conclusion.rule)),)
    claim = Claim(
        field=vocab.LICENSE_FIELD,
        element=element,
        asserter=vocab.SBOM_TOOL,
        method=vocab.SYNTHESIZED,
        basis=vocab.INFERRED,
        rule=rule,
        value=conclusion.expression,
    )
    return claim, unmapped


def _conflict(
    declared: Sequence[tuple[typed.LicenseStatement, Claim]],
    passed: _Passed,
    concluded: Claim | None,
    conclusion: conclude.Conclusion,
    element: str | None,
) -> tuple[ConflictRecord | None, tuple[Unmapped, ...]]:
    """The conflict record of the *declared* claims, the candidates
    *passed* over and the *concluded* claim, in that order: made when two
    candidates stand and either nothing is concluded or one was passed
    over."""
    candidates = [
        _candidate(c, vocab.COEXISTING, vocab.DECLARED_LICENSE_SLOT)
        for _, c in declared
    ]
    candidates += passed.candidates
    if len(candidates) < 2 or (concluded is not None and not passed.candidates):
        return None, ()
    slot_rules: list[tuple[str, str]] = []
    grades: tuple[Grade, ...] = ()
    if concluded is None:
        grades = _grades([statement for statement, _ in declared])
    else:
        slot = vocab.CONCLUDED_LICENSE_SLOT
        candidates.append(_candidate(concluded, vocab.SELECTED, slot))
        if concluded.rule is not None:
            slot_rules.append((slot, concluded.rule))
    no_conclusion, unmapped = _no_conclusion(conclusion)
    record = ConflictRecord(
        field=vocab.LICENSE_FIELD,
        candidates=tuple(candidates),
        element=element,
        grades=grades,
        rules=tuple(slot_rules),
        no_conclusion=no_conclusion,
    )
    return record, unmapped


def conclusion_claims(
    statements: Sequence[typed.LicenseStatement],
    conclusion: conclude.Conclusion,
    *,
    sources: Sequence[SourceRef] | None = None,
    tool: str | None = None,
    element: str | None = None,
) -> ClaimRecords:
    """The records of the *statements* of one *element* and of their
    *conclusion* (:func:`~pitloom.extract._license_conclude.conclude` of
    them): each statement's (:func:`statement_claims`), the concluded
    claim last, and the conflict record. *sources*, one per statement, and
    *tool* as for :func:`statement_claims`.

    Raises:
        pitloom.core.internal_error.InternalError: *sources* is not one
            per statement.
    """
    if sources is not None and len(sources) != len(statements):
        raise InternalError("licence claims: one source per statement expected")
    given = sources is not None
    refs = tuple(sources or map(statement_source, statements))
    parts = [
        statement_claims(s, source=r if given else None, tool=tool, element=element)
        for s, r in zip(statements, refs, strict=True)
    ]
    declared = [
        (s, p.claims[0]) for s, p in zip(statements, parts, strict=True) if p.claims
    ]
    concluded, unmapped = _concluded_claim(conclusion, element)
    passed = _passed_over(statements, refs, conclusion, tool or licenseid_tool())
    record, more = _conflict(declared, passed, concluded, conclusion, element)
    claims = tuple(c for p in parts for c in p.claims)
    met = (*(u for p in parts for u in p.unmapped), *unmapped, *passed.unmapped)
    return ClaimRecords(
        claims=claims + ((concluded,) if concluded is not None else ()),
        outcomes=tuple(o for p in parts for o in p.outcomes),
        conflict=record,
        unmapped=(*met, *more),
    )


__all__ = [
    "UNMAPPED",
    "ClaimRecords",
    "Unmapped",
    "conclusion_claims",
    "licenseid_tool",
    "statement_claims",
    "statement_source",
]
