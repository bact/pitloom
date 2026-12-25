# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence concluded from the statements of one element.

:func:`conclude` takes every licence statement read alone
(:class:`~pitloom.extract._license_statement.LicenseStatement`), how each
pair relates (:func:`~pitloom.extract._license_relation.relate`) and a
convention for a variant nothing states, and gives one licence with the
rule that decided it, or none with the reason. A relation that
``differs`` or is ``unknown`` concludes nothing; from ``same`` the
licence, from ``silent`` the side that says more. A value that names no
licence and no family of licences is left out; one that names a family
(``BSD License``) agrees with a member and is never what is concluded; a
statement that declares none and names only
licences the others conflict with blocks. A guessed variant appears
here only, by ``variant-default``, never in a declared licence.

See also: :mod:`pitloom.extract._license_statement`,
:mod:`pitloom.extract._license_relation` and
:mod:`pitloom.extract._license_rules` (the rule ids of 0.25.2, five of
which are rules of a conclusion here).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import combinations
from typing import Final, NamedTuple

from pitloom.core import licence_settings
from pitloom.core.internal_error import InternalError
from pitloom.extract._license_relation import (
    DIFFERS,
    EXCEPTION,
    LEFT,
    RIGHT,
    SAME,
    UNKNOWN,
    VARIANT,
    Relation,
    relate,
    statement_family,
    states_proprietary,
)
from pitloom.extract._license_rules import (
    STATED_AGREES,
    STATED_TIE,
    STATED_TWIN,
    TEXT_VARIANT,
    VARIANT_DEFAULT,
)
from pitloom.extract._license_statement import (
    ID,
    MATCHED,
    NEAR_MISS,
    NO_MATCH,
    NOTICE,
    READ,
    SEVERAL_TEXTS,
    TIE,
    LicenseStatement,
)
from pitloom.extract._license_variant import variant_candidates

#: The convention for a variant nothing states (D1): which variant the
#: conclusion takes, or ``none`` to keep the bare id.
Convention = licence_settings.LicenseVariant
ONLY: Final = "only"
OR_LATER: Final = "or-later"
NO_CONVENTION: Final = "none"
CONVENTIONS: Final = licence_settings.LICENSE_VARIANTS
DEFAULT_CONVENTION: Final = licence_settings.DEFAULT_LICENSE_VARIANT

#: One declared licence, from one source.
SOLE_STATEMENT: Final = "sole-statement"
#: Several sources, the same licence.
STATEMENTS_AGREE: Final = "statements-agree"
#: A statement says nothing at the family, member or exception level; another
#: gives it.
NARROWED: Final = "narrowed"

#: The rules of a conclusion, the one that names it first: a rule that
#: changes the licence before one that only confirms it.
CONCLUSION_RULES: Final = (
    VARIANT_DEFAULT,
    NARROWED,
    TEXT_VARIANT,
    STATED_TWIN,
    STATED_TIE,
    STATED_AGREES,
    STATEMENTS_AGREE,
    SOLE_STATEMENT,
)

#: Why nothing is concluded.
NO_STATEMENT: Final = "no-statement"
SEVERAL: Final = "several-texts"
STATEMENTS_DIFFER: Final = "differs"
RELATION_UNKNOWN: Final = "unknown"
NOTICE_NOT_AGREED: Final = "notice-not-agreed"
TIE_UNBROKEN: Final = "tie-unbroken"
NOT_COMBINED: Final = "not-combined"
#: A statement that declares no licence names only licences that conflict
#: with the one the others conclude (:attr:`Conclusion.blocked_by`).
STATEMENT_BLOCKS: Final = "statement-blocks"

#: The outcomes that declare no licence and name candidates.
_WEAK: Final = frozenset({NOTICE, TIE, NEAR_MISS})

#: The levels at which a notice that agrees with no statement still says
#: something against one: it is of that licence, with other details.
_NOTICE_BLOCKS: Final = frozenset({VARIANT, EXCEPTION})


@dataclass(frozen=True)
class Conclusion:
    """What the statements of one element conclude: the *expression*, or
    ``None``; the *rule* that decided it (:data:`CONCLUSION_RULES`); the
    *relations* found between the statements that took part; for ``None``
    the *reason*, and for :data:`STATEMENT_BLOCKS` every statement that
    blocks (*blocked_by*, each path, else label, sorted). *left_out*: the labels of
    the values that name no licence, or only a family LicenseID can tell
    nothing of, which took no part."""

    expression: str | None
    rule: str | None = None
    relations: tuple[Relation, ...] = ()
    reason: str | None = None
    blocked_by: tuple[str, ...] = ()
    left_out: tuple[str, ...] = ()


class _Pair(NamedTuple):
    """Two statements, by their place among the claims, and their relation."""

    first: int
    second: int
    relation: Relation


def _names_nothing(statement: LicenseStatement) -> bool:
    """Whether *statement* is a value, short or long, that names no
    licence LicenseID reads and no family of licences (``Public Domain``,
    the terms of a proprietary licence): it cannot be compared, so it is
    left out of the relations.
    A file's text that matches nothing is no such value."""
    return (
        statement.expression is None
        and statement.path is None
        and statement.outcome == NO_MATCH
        and statement_family(statement) is None
        and not states_proprietary(statement)
    )


def _part(pair: _Pair) -> tuple[int, int] | None:
    """The claim of *pair* that corroborates one term of the other, a stated
    expression, and that other; ``None`` when neither does."""
    relation = pair.relation
    if relation.term is None or relation.specific is None:
        return None
    if relation.specific == LEFT:
        return pair.second, pair.first
    return pair.first, pair.second


def _pairs(claims: Sequence[LicenseStatement]) -> list[_Pair]:
    """Every pair of *claims* with its relation, but for what a family of
    licences (``BSD License``) says nothing about: a claim LicenseID cannot
    compare it with (``BSD-2-Clause OR Apache-2.0``), and a licence outside
    it that corroborates a term of that claim (the ``Apache-2.0`` file)."""
    pairs = [
        _Pair(i, j, relate(claims[i], claims[j]))
        for i, j in combinations(range(len(claims)), 2)
    ]
    families = {i for i, c in enumerate(claims) if statement_family(c) is not None}
    untold = {
        frozenset((p.first, p.second))
        for p in pairs
        if p.relation.kind == UNKNOWN and families & {p.first, p.second}
    }
    parts = [part for part in map(_part, pairs) if part is not None]
    excused = {
        frozenset((family, single))
        for family in families
        for single, whole in parts
        if frozenset((family, whole)) in untold
    }
    return [
        p
        for p in pairs
        if frozenset((p.first, p.second)) not in untold
        and not (
            p.relation.kind == DIFFERS and frozenset((p.first, p.second)) in excused
        )
    ]


def _untold(family: LicenseStatement, claims: Sequence[LicenseStatement]) -> bool:
    """Whether *family*, a value that names a family of licences, says
    nothing of any of *claims* (:func:`_pairs`): it is left out, as a name
    of no licence is."""
    last = len(claims)
    return bool(claims) and all(p.second != last for p in _pairs([*claims, family]))


def _counted(pairs: Sequence[_Pair]) -> list[_Pair]:
    """*pairs* without those of two claims that each corroborate a term of
    a stated expression: the licence files of ``MIT OR Apache-2.0`` differ
    from each other and agree with it (D6)."""
    corroborating = {part[0] for part in map(_part, pairs) if part is not None}
    return [
        pair
        for pair in pairs
        if not (pair.first in corroborating and pair.second in corroborating)
    ]


def _as_claim(notice: LicenseStatement) -> LicenseStatement:
    """*notice*, a notice that declares nothing alone, as a claim of the
    licence it names."""
    return replace(notice, expression=notice.candidates[0])


def _prevails(index: int, pair: _Pair) -> bool:
    """Whether the claim at *index* holds all that both sides of *pair*,
    which do not conflict, say: the relation takes its side, or is a
    ``same`` that takes none. A ``silent`` that takes no side (a file
    narrower than one term of a stated expression) has no such claim."""
    relation = pair.relation
    if relation.specific is None:
        return relation.kind == SAME
    return relation.specific == (LEFT if pair.first == index else RIGHT)


def _winner(count: int, pairs: Sequence[_Pair]) -> int | None:
    """The first of *count* claims that holds all every other says;
    ``None`` when none does."""
    for index in range(count):
        mine = [p for p in pairs if index in (p.first, p.second)]
        if all(_prevails(index, p) for p in mine):
            return index
    return None


def _rule_of(
    relation: Relation, winner: LicenseStatement, other: LicenseStatement
) -> str:
    """The rule by which *winner* stands beside *other*, which it is the
    same as or says more than."""
    beside_notice = NOTICE in (winner.outcome, other.outcome)
    read = READ in (winner.method, other.method)
    if relation.kind == SAME:
        return STATED_AGREES if beside_notice and read else STATEMENTS_AGREE
    if relation.levels[0] != VARIANT:
        return NARROWED
    if winner.method == MATCHED:
        return TEXT_VARIANT
    return STATED_AGREES if other.outcome == NOTICE else STATED_TWIN


def _settles(winner: LicenseStatement, tie: LicenseStatement) -> Relation | None:
    """The relation by which *winner* is one of the licences of *tie*
    (the same, or differing only in a variant one side does not state),
    the input more than a fragment of it; ``None`` when it is none."""
    for candidate in tie.candidates:
        if candidate in tie.fragments:
            continue
        one = LicenseStatement(tie.label, READ, ID, expression=candidate)
        relation = relate(winner, one)
        if not relation.conflict:
            return relation
    return None


def with_variant(expression: str, convention: Convention) -> str:
    """*expression* with each bare id (``GPL-2.0``) written as the variant
    *convention* names (``only``: ``GPL-2.0-only``); unchanged for
    ``none``, and where it has no bare id."""
    if convention == NO_CONVENTION:
        return expression
    for bare, candidates in variant_candidates(expression).items():
        chosen = f"{bare}-{convention}"
        if chosen in candidates:
            word = rf"(?<![A-Za-z0-9.+-]){re.escape(bare)}(?![A-Za-z0-9.+-])"
            expression = re.sub(word, chosen, expression)
    return expression


def _without_claims(statements: Sequence[LicenseStatement]) -> str:
    """Why statements of which none declares a licence conclude nothing."""
    outcomes = {statement.outcome for statement in statements}
    if TIE in outcomes:
        return TIE_UNBROKEN
    return NOTICE_NOT_AGREED if NOTICE in outcomes else NO_STATEMENT


class _Joined(NamedTuple):
    """The claims with the notices that agree with them; *blocked*, the
    relation of a notice that differs from a claim in a detail."""

    claims: list[LicenseStatement]
    blocked: Relation | None = None


def _join_notices(
    claims: Sequence[LicenseStatement], statements: Sequence[LicenseStatement]
) -> _Joined:
    """*claims* and each notice of *statements* that declares nothing
    alone and agrees with a claim (``same`` or ``silent``): it is then a
    claim, and what it says against another claim counts. A notice that
    differs from a claim in the variant or the exception blocks; one that
    agrees with none (another licence, an unknown relation) gives
    nothing. A notice of one term of a stated expression is not compared
    with the claims of its other terms (:func:`_counted`)."""
    joined = list(claims)
    for statement in statements:
        weak = statement.outcome == NOTICE and statement.expression is None
        if not (weak and statement.candidates):
            continue
        notice = _as_claim(statement)
        pairs = _counted(_pairs([*claims, notice]))
        relations = [p.relation for p in pairs if p.second == len(claims)]
        for relation in relations:
            if relation.kind == DIFFERS and relation.levels[0] in _NOTICE_BLOCKS:
                return _Joined(joined, relation)
        if not all(relation.conflict for relation in relations):
            joined.append(notice)
    return _Joined(joined)


def _blockers(
    winner: LicenseStatement, statements: Sequence[LicenseStatement]
) -> tuple[str, ...]:
    """The places (path, else label) of each of *statements* that declares
    no licence, names candidates (a notice that is not the whole file, a
    tie, a near miss) and of whose candidates none agrees with *winner*,
    the statement the others conclude by; sorted, each once. A statement
    that names no candidate blocks nothing."""
    found: set[str] = set()
    for statement in statements:
        if statement.outcome not in _WEAK or statement.expression is not None:
            continue
        named = [
            LicenseStatement(statement.label, READ, ID, expression=candidate)
            for candidate in statement.candidates
        ]
        agrees = any(not relate(winner, one).conflict for one in named)
        if named and not agrees:
            found.add(statement.path or statement.label)
    return tuple(sorted(found))


def _decide(
    claims: Sequence[LicenseStatement],
    statements: Sequence[LicenseStatement],
    convention: Convention,
) -> tuple[Conclusion, LicenseStatement | None]:
    """The conclusion of *claims* that agree, pair by pair, and the claim
    it takes (``None`` when nothing is concluded): the one that
    holds all the others say, the rule first in :data:`CONCLUSION_RULES`
    among those of its relations and of the ties it settles, then the
    convention for a variant none states. Two claims that each corroborate
    a term of a third are not compared with each other."""
    pairs = _counted(_pairs(claims))
    relations = [pair.relation for pair in pairs]
    kinds = {relation.kind for relation in relations}
    if kinds & {DIFFERS, UNKNOWN}:
        # whatever the order of the statements: a differs before an unknown
        reason = STATEMENTS_DIFFER if DIFFERS in kinds else RELATION_UNKNOWN
        return Conclusion(None, None, tuple(relations), reason), None
    index = _winner(len(claims), pairs)
    if index is None:
        return Conclusion(None, None, tuple(relations), NOT_COMBINED), None
    winner = claims[index]
    rules = {SOLE_STATEMENT}
    for pair in pairs:
        if index in (pair.first, pair.second):
            other = claims[pair.second if pair.first == index else pair.first]
            rules.add(_rule_of(pair.relation, winner, other))
    for statement in statements:
        settled = _settles(winner, statement) if statement.outcome == TIE else None
        if settled is not None:
            relations.append(settled)
            rules.add(STATED_TIE)
    expression = with_variant(str(winner.expression), convention)
    if expression != winner.expression:
        rules.add(VARIANT_DEFAULT)
    rule = next(r for r in CONCLUSION_RULES if r in rules)
    return Conclusion(expression, rule, tuple(relations)), winner


def conclude(
    statements: Sequence[LicenseStatement],
    *,
    convention: Convention = DEFAULT_CONVENTION,
) -> Conclusion:
    """Conclude the licence of one element from its *statements*, each
    read alone, and the *convention* for a variant none states
    (:data:`CONVENTIONS`).

    A value that names no licence LicenseID reads and no family of
    licences (``Public Domain``) takes no part: it neither agrees nor
    conflicts (:attr:`Conclusion.left_out`). One that names a family
    (``BSD License``) takes part once another statement declares a licence:
    a member of the family is concluded (:data:`NARROWED`), a licence
    outside it differs. What LicenseID cannot tell of a family (an
    expression of several licences) counts for nothing, nor does the family
    against a file that corroborates a term of it, and a family of which
    nothing is told is left out. It makes no notice a declaration. A bare
    ``Proprietary`` differs from every licence and family, and alone
    concludes nothing.

    Nothing is concluded, with the reason, when: a statement holds the
    texts of several licences; two statements ``differ`` at any level or
    their relation is ``unknown``; a notice differs from a statement in
    the variant or the exception; none declares a licence (a notice no
    statement agrees with, a tie nothing breaks); no statement holds all
    the others say; or a statement that declares none (a notice that is
    not the whole file, a tie, a near miss) names only licences that
    conflict with every statement that does
    (:data:`STATEMENT_BLOCKS`). A statement that names no candidate (no
    match, not read) gives nothing, and the others decide.

    Raises:
        pitloom.core.internal_error.InternalError: *convention* is none
            of :data:`CONVENTIONS`.
    """
    if convention not in CONVENTIONS:
        raise InternalError(f"unknown licence variant convention: {convention!r}")
    claims = [s for s in statements if s.expression is not None]
    left_out = tuple(
        s.label
        for s in statements
        if _names_nothing(s) or (statement_family(s) and _untold(s, claims))
    )
    return replace(_concluded(statements, convention), left_out=left_out)


def _concluded(
    statements: Sequence[LicenseStatement], convention: Convention
) -> Conclusion:
    """The conclusion of *statements* (:func:`conclude`), the values left
    out not yet named."""
    if any(statement.outcome == SEVERAL_TEXTS for statement in statements):
        return Conclusion(None, reason=SEVERAL)
    claims = [s for s in statements if s.expression is not None]
    closed = next(filter(states_proprietary, statements), None)
    named = [*claims, *filter(statement_family, statements)]
    if closed is not None and named:
        apart = tuple(relate(closed, one) for one in named)
        return Conclusion(None, None, apart, STATEMENTS_DIFFER)
    if not claims:
        return Conclusion(None, reason=_without_claims(statements))
    joined = _join_notices(claims, statements)
    if joined.blocked is not None:
        return Conclusion(None, None, (joined.blocked,), STATEMENTS_DIFFER)
    families = [s for s in statements if statement_family(s) and not _untold(s, claims)]
    decided, winner = _decide([*joined.claims, *families], statements, convention)
    blockers = () if winner is None else _blockers(winner, statements)
    if not blockers:
        return decided
    return Conclusion(
        None,
        None,
        decided.relations,
        STATEMENT_BLOCKS,
        blocked_by=blockers,
    )


__all__ = [
    "CONCLUSION_RULES",
    "CONVENTIONS",
    "DEFAULT_CONVENTION",
    "NARROWED",
    "NOTICE_NOT_AGREED",
    "NOT_COMBINED",
    "NO_CONVENTION",
    "NO_STATEMENT",
    "ONLY",
    "OR_LATER",
    "RELATION_UNKNOWN",
    "SEVERAL",
    "SOLE_STATEMENT",
    "STATEMENT_BLOCKS",
    "STATEMENTS_AGREE",
    "STATEMENTS_DIFFER",
    "TIE_UNBROKEN",
    "Conclusion",
    "Convention",
    "conclude",
    "with_variant",
]
