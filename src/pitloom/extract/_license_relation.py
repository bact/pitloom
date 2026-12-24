# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How two licence statements about one element relate.

A licence statement has four levels: family, member (the version),
variant and exception. :func:`relate` gives ``same``; else the first level
at which the two statements part and how: ``silent`` (one side says
nothing at that level) or ``differs`` (both say something, and not the
same); or ``unknown`` (a side names no SPDX licence). A ``differs`` at any
level outranks a ``silent`` at an earlier one.

A name that is no SPDX id is a statement when it names a family of
licences (``BSD License``: :mod:`pitloom.extract._license_family`): beside
a member it is ``silent`` at the member, beside a licence of another
family it ``differs`` at the family, and what LicenseID cannot tell is
``unknown``, as any other name is. Two different SPDX ids ``differ`` at a
level that is the family or the member, which this module does not tell
apart (:attr:`Relation.levels` holds both). The variant level is read from the
expressions (a bare id beside its ``-only`` and ``-or-later``) and from
the ids LicenseID says share a text; the exception level from the
``WITH`` operand: a full SPDX id with no ``WITH`` states that there is
none.

See also: :mod:`pitloom.extract._license_statement` (a statement) and
:mod:`pitloom.extract._license_conclude` (what the relations conclude).
"""

from __future__ import annotations

import functools
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, Literal, NamedTuple

from pitloom.extract._license_classify import (
    is_broken_expression,
    is_proprietary,
    same_value,
)
from pitloom.extract._license_family import in_named_family, named_family
from pitloom.extract._license_resolve import forget_with_resolutions, shared_resolution
from pitloom.extract._license_statement import ID, NO_MATCH, READ, LicenseStatement
from pitloom.extract._license_variant import variant_twins

if TYPE_CHECKING:
    from licenseid import Operand

Kind = Literal["same", "silent", "differs", "unknown"]
SAME: Final = "same"
SILENT: Final = "silent"
DIFFERS: Final = "differs"
UNKNOWN: Final = "unknown"

Level = Literal["family", "member", "variant", "exception"]
FAMILY: Final = "family"
MEMBER: Final = "member"
VARIANT: Final = "variant"
EXCEPTION: Final = "exception"

Side = Literal["left", "right"]
LEFT: Final = "left"
RIGHT: Final = "right"

#: Why a relation is unknown.
NO_LICENCE_NAMED: Final = "a side names no SPDX licence"
NOT_ON_THE_LIST: Final = "an id is not on the SPDX License List"
SEVERAL_TERMS: Final = "two expressions of several terms"
TWO_FAMILIES: Final = "two names of families"
MEMBER_NOT_TOLD: Final = "not known whether the licence is in the family"

#: The SPDX value for an element stated to have no licence.
_NO_LICENCE: Final = "NONE"
_REFERENCE_PREFIXES: Final = ("LicenseRef-", "DocumentRef-")


@dataclass(frozen=True)
class Relation:
    """How two statements relate. *kind*: ``same``, ``silent``, ``differs``
    or ``unknown``. *levels*: the level that parts, for ``silent`` and
    ``differs``; both ``family`` and ``member`` when they cannot be told
    apart. *specific*: the side a conclusion takes, for ``silent`` the one
    that says more, for a corroborated *term* the whole expression;
    ``None`` when neither side holds all that both say. *term*: the term
    of an expression of several that the other side was compared with.
    *left*, *right*: the expressions compared, a family by its name.
    *reason*: why it is ``unknown``."""

    kind: Kind
    levels: tuple[Level, ...] = ()
    specific: Side | None = None
    term: str | None = None
    left: str | None = None
    right: str | None = None
    reason: str | None = None

    @property
    def level(self) -> Level | None:
        """The level that parts, when it is told; ``None`` for ``same``
        and ``unknown``, and when it is the family or the member."""
        return self.levels[0] if len(self.levels) == 1 else None

    @property
    def conflict(self) -> bool:
        """Whether the two statements conflict: ``differs`` or ``unknown``."""
        return self.kind in (DIFFERS, UNKNOWN)


class _Term(NamedTuple):
    """One term of an expression: its *text*; *ids*, the licence ids it may
    be (several when it does not say which); *group*, the ids known to
    differ from them only in the variant; its *exception*; *listed*,
    whether it names a licence of the SPDX License List."""

    text: str
    ids: frozenset[str]
    group: frozenset[str]
    exception: str | None
    listed: bool


def _term(operand: Operand, open_ids: tuple[str, ...]) -> _Term:
    """*operand*, one leaf of a resolved expression, as a term; *open_ids*:
    the other ids its statement supports as well."""
    text = operand["expression"] or ""
    licence, _, exception = text.partition(" WITH ")
    may_be = {c.split(" WITH ", 1)[0] for c in operand["candidates"]}
    ids = frozenset(may_be or {licence}) | frozenset(open_ids)
    group = ids.union(*(variant_twins(i) for i in ids))
    listed = not licence.startswith(_REFERENCE_PREFIXES)
    return _Term(text, ids, group, exception or None, listed)


def _terms(statement: LicenseStatement) -> tuple[_Term, ...]:
    """The terms of *statement*'s expression; none when it declares no
    expression LicenseID reads. The ids a matched text shares count for a
    statement of one term."""
    if statement.expression is None:
        return ()
    found = shared_resolution(statement.expression)
    if found is None or found["expression"] is None:
        return ()
    return _terms_read(statement.expression, tuple(statement.open_ids))


@functools.lru_cache(maxsize=4096)
def _terms_read(expression: str, open_ids: tuple[str, ...]) -> tuple[_Term, ...]:
    """The terms of *expression*, which LicenseID reads: two lists are
    compared pair by pair."""
    found = shared_resolution(expression)
    operands = found["operands"] if found is not None else []
    shared = open_ids if len(operands) == 1 else ()
    return tuple(_term(operand, shared) for operand in operands)


forget_with_resolutions(_terms_read.cache_clear)


def each_term(statement: LicenseStatement) -> list[LicenseStatement]:
    """*statement*, or one for each term of an expression of several."""
    terms = _terms(statement)
    if len(terms) < 2:
        return [statement]
    return [replace(statement, expression=t.text, candidates=()) for t in terms]


def _licences(left: _Term, right: _Term) -> Relation:
    """How the licences of two terms relate, their exceptions aside."""
    if left.ids == right.ids:
        return Relation(SAME)
    if left.ids < right.ids:
        return Relation(SILENT, (VARIANT,), LEFT)
    if right.ids < left.ids:
        return Relation(SILENT, (VARIANT,), RIGHT)
    # symmetric: an id of one side in the other's group has a twin there
    if left.ids & right.group:
        return Relation(DIFFERS, (VARIANT,))
    if not (left.listed and right.listed):
        return Relation(UNKNOWN, reason=NOT_ON_THE_LIST)
    return Relation(DIFFERS, (FAMILY, MEMBER))


def _compare(left: _Term, right: _Term) -> Relation:
    """How two terms relate: their licences, then their exceptions. Both
    are SPDX terms, so an exception one side lacks ``differs``."""
    licences = _licences(left, right)
    if licences.conflict or left.exception == right.exception:
        return licences
    return Relation(DIFFERS, (EXCEPTION,))


#: Nearest first: the relation a term is corroborated or contradicted by.
_NEARNESS: Final = (SAME, SILENT, DIFFERS, UNKNOWN)
_LEVEL_NEARNESS: Final = (EXCEPTION, VARIANT, MEMBER, FAMILY)


def _nearness(relation: Relation) -> tuple[int, int]:
    """The sort key of *relation*, nearest first."""
    level = relation.levels[0] if relation.levels else EXCEPTION
    return _NEARNESS.index(relation.kind), _LEVEL_NEARNESS.index(level)


def _against_expression(one: _Term, several: Sequence[_Term], whole: Side) -> Relation:
    """How the single term *one* relates to an expression of *several*,
    the *whole* side: its nearest term. A term it is the same as, or says
    less than, corroborates the expression, which is the side to conclude;
    a term it says more than leaves neither side holding all."""
    single: Side = LEFT if whole == RIGHT else RIGHT
    found: list[Relation] = []
    for term in several:
        if whole == RIGHT:
            relation = _compare(one, term)
        else:
            relation = _compare(term, one)
        found.append(replace(relation, term=term.text))
    nearest = min(found, key=_nearness)
    if nearest.conflict:
        return nearest
    narrowed = nearest.kind == SILENT and nearest.specific == single
    return replace(nearest, specific=None if narrowed else whole)


def statement_family(statement: LicenseStatement) -> str | None:
    """The family of licences *statement*, a value read, names without
    naming a licence (``BSD License``); ``None`` for any other statement,
    a file's text included."""
    if statement.outcome != NO_MATCH or statement.path is not None:
        return None
    return named_family(statement.written)


def states_proprietary(statement: LicenseStatement) -> bool:
    """Whether *statement* is a bare ``Proprietary``
    (:func:`~pitloom.extract._license_classify.is_proprietary`)."""
    return statement.expression is None and is_proprietary(statement.written)


def names_no_licence(statement: LicenseStatement) -> bool:
    """Whether *statement*, read, names neither a licence nor a family of
    licences (``Dual``). An expression that is broken (``MIT OR Foo``) does
    name one, and so does ``Proprietary``."""
    if statement.outcome != NO_MATCH or statement_family(statement) is not None:
        return False
    if states_proprietary(statement):
        return False
    return not is_broken_expression(statement.written or "")


def _family_against_term(family: str, term: _Term, side: Side) -> Relation:
    """How *family* relates to the one *term* of the statement on *side*."""
    if not term.listed:
        return Relation(UNKNOWN, reason=NOT_ON_THE_LIST)
    member = in_named_family(family, term.text)
    if member is None:
        return Relation(UNKNOWN, reason=MEMBER_NOT_TOLD)
    return Relation(SILENT, (MEMBER,), side) if member else Relation(DIFFERS, (FAMILY,))


def _against_family(family: str, other: LicenseStatement, side: Side) -> Relation:
    """How *family* relates to *other*, the statement on *side*: the same
    family, else whether *other*'s one term is in it. ``NONE`` is no
    licence, so none of the family. LicenseID cannot tell of an expression
    of several."""
    theirs = statement_family(other)
    if theirs is not None:
        return (
            Relation(SAME)
            if same_value(theirs, family)
            else Relation(UNKNOWN, reason=TWO_FAMILIES)
        )
    if other.expression == _NO_LICENCE:
        return Relation(DIFFERS, (FAMILY,))
    terms = _terms(other)
    if len(terms) == 1:
        return _family_against_term(family, terms[0], side)
    return Relation(UNKNOWN, reason=MEMBER_NOT_TOLD if terms else NO_LICENCE_NAMED)


def _shape(expression: str | None, terms: Sequence[_Term]) -> str:
    """*expression* without its *terms*: how it joins them."""
    shape = expression or ""
    for term in terms:
        shape = shape.replace(term.text, "", 1)
    return shape


def _by_variants(left: LicenseStatement, right: LicenseStatement) -> Relation | None:
    """How two expressions of several terms relate when they join the same
    ones alike, some with a variant only one side states (``MIT OR GPL-3.0``
    beside ``MIT OR GPL-3.0-or-later``); ``None`` for any other two."""
    ours, theirs = _terms(left), _terms(right)
    if len(ours) < 2 or len(ours) != len(theirs):
        return None
    if _shape(left.expression, ours) != _shape(right.expression, theirs):
        return None
    sides: set[Side | None] = set()
    for one, other in zip(ours, theirs, strict=True):
        found = _compare(one, other)
        if found.kind != SAME and (found.kind, found.levels) != (SILENT, (VARIANT,)):
            return None
        if found.kind != SAME:
            sides.add(found.specific)
    if len(sides) != 1:
        return None
    return Relation(SILENT, (VARIANT,), sides.pop())


def _relate_terms(ours: Sequence[_Term], theirs: Sequence[_Term]) -> Relation:
    """How two expressions relate, by their terms *ours* (left) and *theirs*."""
    if not ours or not theirs:
        return Relation(UNKNOWN, reason=NO_LICENCE_NAMED)
    if len(ours) > 1 and len(theirs) > 1:
        return Relation(UNKNOWN, reason=SEVERAL_TERMS)
    if len(theirs) > 1:
        return _against_expression(ours[0], theirs, RIGHT)
    if len(ours) > 1:
        return _against_expression(theirs[0], ours, LEFT)
    return _compare(ours[0], theirs[0])


def relate(left: LicenseStatement, right: LicenseStatement) -> Relation:
    """How the statements *left* and *right* relate, by their expressions.

    A name of a family of licences relates by its members
    (:func:`_against_family`). Any other statement that declares no
    expression LicenseID reads (another name that is no SPDX id, ``NONE``)
    is ``unknown``, unless both declare the same one; a bare ``Proprietary``
    differs from every licence and family. Two single terms are
    compared level by level. A single term is compared with each term of
    an expression of several (``MIT OR Apache-2.0``) and relates as the
    nearest does: a file whose id is one term corroborates it. Two
    expressions of several terms are ``same`` when equal, ``silent``
    when one only adds a variant (:func:`_by_variants`), else ``unknown``:
    they are not compared further."""
    if (
        left.expression is not None
        and left.expression == right.expression
        and left.open_ids == right.open_ids
    ):
        return _between(Relation(SAME), left, right)
    closed = [states_proprietary(one) for one in (left, right)]
    if any(closed) and not any(map(names_no_licence, (left, right))):
        found = Relation(SAME) if all(closed) else Relation(DIFFERS, (FAMILY, MEMBER))
        return _between(found, left, right)
    if (family := statement_family(left)) is not None:
        return _between(_against_family(family, right, RIGHT), left, right)
    if (family := statement_family(right)) is not None:
        return _between(_against_family(family, left, LEFT), left, right)
    by_variants = _by_variants(left, right)
    found = by_variants or _relate_terms(_terms(left), _terms(right))
    return _between(found, left, right)


def holds_licence(expression: str, licence: str) -> bool:
    """Whether *expression* holds *licence*: a single licence that is one of
    its terms by canonical id (``MIT`` in ``MIT OR Apache-2.0``), or says
    less than one (``GPL-2.0`` beside ``GPL-2.0-only``). One that says more,
    or that LicenseID does not read, is not held. An expression of several
    terms is held only by itself."""
    whole, parts = (
        _terms(LicenseStatement(value, READ, ID, expression=value))
        for value in (expression, licence)
    )
    if len(parts) != 1:
        return bool(parts) and expression == licence
    return any(
        found.kind == SAME or (found.kind == SILENT and found.specific == LEFT)
        for found in (_compare(term, parts[0]) for term in whole)
    )


def _between(
    relation: Relation, left: LicenseStatement, right: LicenseStatement
) -> Relation:
    """*relation* with what the statements it relates declare: the
    expression, else the family."""
    return replace(
        relation,
        left=left.expression or statement_family(left),
        right=right.expression or statement_family(right),
    )


__all__ = [
    "DIFFERS",
    "EXCEPTION",
    "FAMILY",
    "LEFT",
    "MEMBER",
    "MEMBER_NOT_TOLD",
    "NOT_ON_THE_LIST",
    "NO_LICENCE_NAMED",
    "RIGHT",
    "SAME",
    "SEVERAL_TERMS",
    "SILENT",
    "TWO_FAMILIES",
    "UNKNOWN",
    "VARIANT",
    "Kind",
    "Level",
    "Relation",
    "Side",
    "each_term",
    "holds_licence",
    "relate",
    "statement_family",
    "states_proprietary",
]
