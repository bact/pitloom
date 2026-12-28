# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a licence statement stands apart from each of many others, without
relating it to them all: a hostile project lists thousands, and the ones that
all differ leave no pair to stop at. The answers are those of
:func:`~pitloom.extract._license_relation.relate`.

See also: :mod:`pitloom.extract._license_many` (whether any two conflict),
:mod:`pitloom.extract._license_root_conflict` (two lists of classifiers) and
:mod:`pitloom.extract._license_words` (the words of a value).
"""

from __future__ import annotations

from collections.abc import Iterable
from itertools import chain
from typing import Final

from pitloom.extract._license_many import ByForm, ById
from pitloom.extract._license_relation import (
    DIFFERS,
    SAME,
    SILENT,
    Term,
    relate,
    states_proprietary,
    terms_of,
)
from pitloom.extract._license_statement import LicenseStatement

__all__ = ["Others", "without_expression"]


def _key(statement: LicenseStatement) -> tuple[str | None, tuple[str, ...]]:
    return statement.expression, tuple(statement.open_ids)


def without_expression(
    statements: Iterable[LicenseStatement],
) -> list[LicenseStatement]:
    """Those of *statements* that declare no expression, each value once; any
    two that say ``Proprietary`` say the same."""
    found = {
        (None if states_proprietary(s) else s.written, s.outcome, s.path): s
        for s in statements
        if s.expression is None
    }
    return list(found.values())


class Others:
    """*statements*, for each one that is compared with them all."""

    def __init__(self, statements: Iterable[LicenseStatement]) -> None:
        given = list(statements)
        stated = {_key(one): one for one in given if one.expression is not None}
        self._same: Final = set(stated)
        terms = [(one, terms_of(one)) for one in stated.values()]
        self._termless: Final = [
            *without_expression(given),
            *(one for one, held in terms if not held),
        ]
        terms = [(one, held) for one, held in terms if held]
        self._count: Final = len(terms)
        self._several: Final = any(len(held) > 1 for _, held in terms)
        self._by_form: Final = ByForm(one for one, _ in terms)
        self._alone: Final = ByForm(one for one, held in terms if len(held) == 1)
        self._by_id: Final = ById(held for _, held in terms)
        self._unlisted: Final = any(
            not any(term.listed for term in held) for _, held in terms
        )

    def agree(self, statement: LicenseStatement) -> bool:
        """Whether *statement*, an expression, is the same as an expression
        of these, or one is a term of the other, more or less exact."""
        terms = terms_of(statement)
        forms = self._alone if len(terms) > 1 else self._by_form
        near = chain.from_iterable(map(forms.near, terms))
        return _key(statement) in self._same or any(
            relate(statement, one).kind in (SAME, SILENT) for one in near
        )

    def _is_unknown_beside(self, terms: tuple[Term, ...]) -> bool:
        """Whether the relation of the expression of *terms* and one of these
        is ``unknown``, when it agrees with none."""
        if len(terms) > 1 and self._several:
            return True
        if any(term.listed for term in terms):
            if not self._unlisted:
                return False
            if len(terms) == 1:
                return True
        near = {place for term in terms for place in self._by_id.near(term)}
        return len(near) < self._count

    def all_differ_from(self, statement: LicenseStatement) -> bool:
        """Whether each of these ``differs`` from *statement*, an
        expression."""
        if any(relate(statement, one).kind != DIFFERS for one in self._termless):
            return False
        terms = terms_of(statement)
        if not terms:
            return not self._count
        return not self.agree(statement) and not self._is_unknown_beside(terms)
