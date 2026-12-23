# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence statements of one element, with their conclusion, as
records of the claim model.

:func:`conclusion_claims` gives the records of every statement
(:func:`~pitloom.extract._license_claims.statement_claims`), adds the
``sbom-tool`` claim of the licence concluded
(:class:`~pitloom.extract._license_conclude.Conclusion`) and, where the
statements conflict, nothing is concluded or a licence was passed over, a
conflict record with its candidates, their statuses, grades and the rule
of each slot.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.extract._license_claims` (one statement, and the
values with no constant), :mod:`pitloom.extract._license_conclude` and
:mod:`pitloom.extract._license_relation` (the typed results read here).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from itertools import combinations
from types import MappingProxyType
from typing import Final, NamedTuple

from pitloom.core import claim as vocab
from pitloom.core.claim import (
    Candidate,
    CandidateStatus,
    Claim,
    ConflictGrade,
    ConflictRecord,
    Grade,
    SourceRef,
)
from pitloom.core.claim.conflict import ordered_conflict
from pitloom.core.internal_error import InternalError
from pitloom.extract import _license_conclude as conclude
from pitloom.extract import _license_rules as rules
from pitloom.extract import _license_statement as typed
from pitloom.extract._license_claims import (
    NAMING_REASONS,
    ClaimRecords,
    Unmapped,
    licenseid_tool,
    statement_claims,
    statement_facets,
    statement_source,
)
from pitloom.extract._license_relation import (
    DIFFERS,
    VARIANT,
    holds_licence,
    relate,
    statement_family,
)

#: The licence that excludes any licence (a grade of its own).
_NONE: Final = "NONE"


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


def _named_only(
    statement: typed.LicenseStatement,
    source: SourceRef,
    conclusion: conclude.Conclusion,
    tool: str,
) -> list[Candidate]:
    """Each licence *statement* names without declaring it, passed over; not
    one the concluded licence holds
    (:func:`~pitloom.extract._license_relation.holds_licence`), which lost
    nothing."""
    reason = NAMING_REASONS[statement.outcome]
    concluded = conclusion.expression
    found: list[Candidate] = []
    for licence in statement.candidates:
        if concluded is not None and holds_licence(concluded, licence):
            continue
        # Named by the reading, never declared: the detection is Pitloom's.
        claim = replace(
            statement_facets(statement, source, licence, tool),
            asserter=vocab.SBOM_TOOL,
            basis=vocab.DETECTED,
        )
        found.append(_candidate(claim, vocab.PASSED_OVER, None, reason=reason))
    return found


def _passed_over(
    statements: Sequence[typed.LicenseStatement],
    sources: Sequence[SourceRef],
    conclusion: conclude.Conclusion,
    tool: str,
) -> _Passed:
    """The candidates of *statements* that fill no slot: each value left out
    (it cannot be compared; a family of licences has a claim of its own),
    and each licence a statement names without declaring it
    (:func:`_named_only`), whether or not a licence is concluded (only those
    of the statements that block when any does)."""
    found: list[Candidate] = []
    unmapped: list[Unmapped] = []
    blocks = conclusion.reason == conclude.STATEMENT_BLOCKS
    for statement, source in zip(statements, sources, strict=True):
        if statement.expression is not None or statement_family(statement):
            continue
        if statement.path is None and statement.label in conclusion.left_out:
            if statement.written is None:
                unmapped.append(
                    Unmapped("left-out-text", statement.outcome, statement.label)
                )
                continue
            claim = statement_facets(statement, source, statement.written, tool)
            rule = vocab.RULE_NOT_COMPARABLE
            found.append(_candidate(claim, vocab.PASSED_OVER, None, rule=rule))
            continue
        place = statement.path or statement.label
        if statement.outcome in NAMING_REASONS and (
            not blocks or place in conclusion.blocked_by
        ):
            found += _named_only(statement, source, conclusion, tool)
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
    *passed* over and the *concluded* claim, in the one order of
    :func:`~pitloom.core.claim.conflict.ordered_conflict`: made when two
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
    return ordered_conflict(record), unmapped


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


__all__ = ["conclusion_claims"]
