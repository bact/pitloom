# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The relations between the claims of one licence, pair by pair: which count
for its conclusion, and which claim holds what the others say.

See also: :mod:`pitloom.extract._license_conclude` (the caller) and
:mod:`pitloom.extract._license_many` (the same for many claims, of which not
every pair is related).
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from itertools import combinations
from typing import NamedTuple

from pitloom.extract._license_relation import (
    DIFFERS,
    LEFT,
    RIGHT,
    SAME,
    UNKNOWN,
    Relation,
    relate,
    statement_family,
)
from pitloom.extract._license_statement import LicenseStatement

__all__ = ["Pair", "counted", "is_untold", "related_pairs", "relations_of", "winner_of"]


class Pair(NamedTuple):
    """Two statements, by their place among the claims, and their relation."""

    first: int
    second: int
    relation: Relation


def _part(pair: Pair) -> tuple[int, int] | None:
    """The claim of *pair* that corroborates one term of the other, a stated
    expression, and that other; ``None`` when neither does."""
    relation = pair.relation
    if relation.term is None or relation.specific is None:
        return None
    if relation.specific == LEFT:
        return pair.second, pair.first
    return pair.first, pair.second


def related_pairs(claims: Sequence[LicenseStatement]) -> list[Pair]:
    """Every pair of *claims* with its relation, but for what a family of
    licences (``BSD License``) says nothing about: a claim LicenseID cannot
    compare it with (``BSD-2-Clause OR Apache-2.0``), and a licence outside
    it that corroborates a term of that claim (the ``Apache-2.0`` file)."""
    pairs = [
        Pair(i, j, relate(claims[i], claims[j]))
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


def is_untold(
    family: LicenseStatement, claims: Sequence[LicenseStatement], held: Collection[int]
) -> bool:
    """Whether *family*, a value that names a family of licences, says
    nothing of any of *claims* (:func:`related_pairs`), those *held* the
    places of the ones that corroborate a term of another: it is left out, as
    a name of no licence is."""
    kinds = ((i, relate(claim, family).kind) for i, claim in enumerate(claims))
    return bool(claims) and all(
        kind == UNKNOWN or (kind == DIFFERS and i in held) for i, kind in kinds
    )


def counted(pairs: Sequence[Pair]) -> list[Pair]:
    """*pairs* without those of two claims that each corroborate a term of
    a stated expression: the licence files of ``MIT OR Apache-2.0`` differ
    from each other and agree with it (D6)."""
    corroborating = {part[0] for part in map(_part, pairs) if part is not None}
    return [
        pair
        for pair in pairs
        if not (pair.first in corroborating and pair.second in corroborating)
    ]


def relations_of(
    claim: LicenseStatement, others: Sequence[LicenseStatement], held: Collection[int]
) -> list[Relation]:
    """The relations of *claim* with each of *others*, expressions, that count
    (:func:`counted`); those *held* the places of the ones that corroborate a
    term of another."""
    last = len(others)
    pairs = [Pair(i, last, relate(other, claim)) for i, other in enumerate(others)]
    parts = {part[0] for part in map(_part, pairs) if part is not None}
    if last not in parts:
        return [pair.relation for pair in pairs]
    return [p.relation for p in pairs if p.first not in held and p.first not in parts]


def _prevails(index: int, pair: Pair) -> bool:
    """Whether the claim at *index* holds all that both sides of *pair*,
    which do not conflict, say: the relation takes its side, or is a
    ``same`` that takes none. A ``silent`` that takes no side (a file
    narrower than one term of a stated expression) has no such claim."""
    relation = pair.relation
    if relation.specific is None:
        return relation.kind == SAME
    return relation.specific == (LEFT if pair.first == index else RIGHT)


def winner_of(count: int, pairs: Sequence[Pair]) -> int | None:
    """The first of *count* claims that holds all every other says;
    ``None`` when none does."""
    for index in range(count):
        mine = [p for p in pairs if index in (p.first, p.second)]
        if all(_prevails(index, p) for p in mine):
            return index
    return None
