# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether any two of many licence statements conflict, without relating every
pair: a hostile project or model card lists thousands. The answer is the one
that relating every pair gives, not an estimate.

Most pairs need no comparison, by the rules of
:func:`~pitloom.extract._license_relation.relate`: two different expressions of
several terms are ``unknown``, and so is an expression beside another when they
share no licence id and are not both of the SPDX License List. The other pairs
are found by id (:class:`ById`), and a search stops at the first conflict, so
what it relates without one is the few licences that agree with each other.

See also: :mod:`pitloom.extract._license_conclude` and
:mod:`pitloom.extract._license_root_record` (the callers).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from itertools import chain
from typing import Final, Literal, NamedTuple

from pitloom.extract._license_relation import (
    DIFFERS,
    LEFT,
    SAME,
    SILENT,
    UNKNOWN,
    Term,
    relate,
    statement_family,
    states_proprietary,
    terms_of,
)
from pitloom.extract._license_statement import LicenseStatement

__all__ = [
    "FEW",
    "Agreeing",
    "ByForm",
    "ById",
    "any_differ",
    "conflict_among",
    "corroborating",
    "first_of_each",
    "two_of_each",
]

#: Up to this many statements, a caller may relate every pair.
FEW: Final = 16


# pylint: disable-next=too-few-public-methods
class ById:
    """Expressions by the licence ids of their terms, a variant's twin
    included; *listed*, those with a term of the SPDX License List."""

    def __init__(self, expressions: Iterable[Sequence[Term]]) -> None:
        self._by_id: dict[str, list[int]] = {}
        self._listed: list[int] = []
        for place, terms in enumerate(expressions):
            for one in dict.fromkeys(chain.from_iterable(t.group for t in terms)):
                self._by_id.setdefault(one, []).append(place)
            if any(term.listed for term in terms):
                self._listed.append(place)

    def near(self, term: Term) -> Iterator[int]:
        """The place of each expression that *term* may not be ``unknown``
        beside, once."""
        seen: set[int] = set()
        found = [self._by_id.get(one, []) for one in sorted(term.ids)]
        for place in chain(*found, self._listed if term.listed else ()):
            if place not in seen:
                seen.add(place)
                yield place


class _Kinds(NamedTuple):
    """Statements, each once, by what they state: *singles*, expressions of
    one term; *wholes*, of several; *unread*, of none (``NONE``); *families*;
    and the *rest*, which declare nothing that is compared."""

    singles: list[LicenseStatement]
    wholes: list[LicenseStatement]
    unread: list[LicenseStatement]
    families: list[LicenseStatement]
    rest: list[LicenseStatement]


def _said(statement: LicenseStatement) -> tuple[object, ...]:
    """What of *statement* its relations depend on."""
    if statement.expression is not None:
        return statement.expression, tuple(statement.open_ids)
    # a file's text names no family
    return None, statement.written, statement.outcome, statement.path is None


def _kinds(statements: Iterable[LicenseStatement]) -> _Kinds:
    found = _Kinds([], [], [], [], [])
    for one in {_said(s): s for s in statements}.values():
        if one.expression is not None:
            count = len(terms_of(one))
            place = found.wholes if count > 1 else found.singles
            (place if count else found.unread).append(one)
        elif statement_family(one) is not None:
            found.families.append(one)
        else:
            found.rest.append(one)
    return found


def _is_held(single: LicenseStatement, whole: LicenseStatement) -> bool:
    """Whether *single* corroborates a term of the expression *whole*."""
    return relate(whole, single).specific == LEFT


# pylint: disable-next=too-few-public-methods
class ByForm:
    """Expressions by what a term that agrees with one of theirs has too: an
    id, and the exception or none."""

    def __init__(self, expressions: Iterable[LicenseStatement]) -> None:
        self._held: dict[tuple[str, str | None], list[LicenseStatement]] = {}
        for one in expressions:
            for key in dict.fromkeys(chain.from_iterable(map(_forms, terms_of(one)))):
                self._held.setdefault(key, []).append(one)

    def near(self, term: Term) -> Iterator[LicenseStatement]:
        """Each expression that *term* may agree with, some twice."""
        return chain.from_iterable(self._held.get(key, ()) for key in _forms(term))


def _forms(term: Term) -> list[tuple[str, str | None]]:
    return [(one, term.exception) for one in sorted(term.ids)]


def corroborating(claims: Sequence[LicenseStatement]) -> frozenset[int]:
    """The places of those of *claims* that each corroborate a term of
    another, an expression of several (``MIT`` of ``MIT OR Apache-2.0``)."""
    found = _kinds(claims)
    wholes = ByForm(found.wholes)
    held = {
        _said(one)
        for one in found.singles
        if any(_is_held(one, whole) for whole in wholes.near(terms_of(one)[0]))
    }
    return frozenset(i for i, claim in enumerate(claims) if _said(claim) in held)


# pylint: disable-next=too-few-public-methods
class Agreeing:
    """Whether a statement agrees with one of *statements*, whole: is the same
    or says more or less of one licence, not of one term of several."""

    def __init__(self, statements: Iterable[LicenseStatement]) -> None:
        self._found = _kinds(statements)
        self._same = {_said(one) for one in chain(*self._found)}
        self._singles = ByForm(self._found.singles)

    def has(self, statement: LicenseStatement) -> bool:
        """Whether *statement* agrees with one."""
        found = self._found
        near: Iterable[LicenseStatement] = found.families
        if states_proprietary(statement):
            return any(map(states_proprietary, found.rest))
        if statement_family(statement) is not None:
            near = chain(found.families, found.singles)
        elif statement.expression is None:
            return False
        elif _said(statement) in self._same:
            return True
        elif len(terms := terms_of(statement)) == 1:
            near = chain(found.families, self._singles.near(terms[0]))
        relations = (relate(one, statement) for one in near)
        return any(one.kind in (SAME, SILENT) for one in relations)


def first_of_each(statements: Sequence[LicenseStatement]) -> list[int]:
    """The place of the first of each of *statements* that relate alike."""
    found: dict[tuple[object, ...], int] = {}
    for place, one in enumerate(statements):
        found.setdefault(_said(one), place)
    return list(found.values())


def _expressions_differ(found: _Kinds, held: frozenset[int]) -> bool:
    """Whether one of the ``singles`` of *found* differs from another, not
    both of those *held*, or from one of the ``wholes``."""
    singles, wholes = found.singles, found.wholes
    terms = [terms_of(one)[0] for one in singles]
    by_id = ById(map(terms_of, wholes))
    for one, term in zip(singles, terms, strict=True):
        if any(relate(one, wholes[i]).kind == DIFFERS for i in by_id.near(term)):
            return True
    by_id = ById([term] for term in terms)
    return any(
        relate(singles[i], singles[j]).kind == DIFFERS
        for i, term in enumerate(terms)
        if i not in held
        for j in by_id.near(term)
        if i != j
    )


def _families_differ(found: _Kinds, held: frozenset[int]) -> bool:
    """Whether a family of *found* differs from a licence, but for those of
    the ``singles`` that are *held*, or from ``NONE``."""
    told = [
        one
        for i, one in enumerate(found.singles)
        if i not in held and terms_of(one)[0].listed
    ]
    return any(
        relate(family, one).kind == DIFFERS
        for family in found.families
        for one in chain(found.unread, told)
    )


def any_differ(statements: Iterable[LicenseStatement]) -> bool:
    """Whether any two of *statements* differ."""
    found, none = _kinds(statements), frozenset[int]()
    closed = next(filter(states_proprietary, found.rest), None)
    if closed is not None:
        others = chain(*found)
        if any(relate(closed, one).kind == DIFFERS for one in others):
            return True
    return _expressions_differ(found, none) or _families_differ(found, none)


def conflict_among(
    claims: Iterable[LicenseStatement],
) -> Literal["differs", "unknown"] | None:
    """``differs`` when two of *claims*, each an expression or a family,
    do, else ``unknown`` when the relation of two is, else ``None``. Not
    counted: two that each corroborate a term of an expression of several (D6);
    a family beside one of these, and beside what LicenseID cannot tell of
    it."""
    found = _kinds(claims)
    held = corroborating([*found.singles, *found.wholes])
    if _expressions_differ(found, held) or _families_differ(found, held):
        return DIFFERS
    expressions = [*found.singles, *found.wholes]
    if len(found.wholes) > 1 or (
        found.unread and len(expressions) + len(found.unread) > 1
    ):
        return UNKNOWN
    unknown = any(
        relate(one, other).kind == UNKNOWN
        for i, one in enumerate(found.singles)
        if i not in held
        for other in expressions
    )
    return UNKNOWN if unknown else None


def two_of_each(claims: Iterable[LicenseStatement]) -> list[LicenseStatement]:
    """*claims*, in order, less the third and any later one that says what two
    before it do, in the same way: it changes no conclusion."""
    met: dict[tuple[object, ...], int] = {}
    kept: list[LicenseStatement] = []
    for claim in claims:
        key = (*_said(claim), claim.outcome, claim.method)
        met[key] = met.get(key, 0) + 1
        if met[key] < 3:
            kept.append(claim)
    return kept
