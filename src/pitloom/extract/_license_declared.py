# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A value beside the licences a package declares, taken together: whether its
words name one of them, or another.

See also: :mod:`pitloom.extract._license_words` (the words) and
:mod:`pitloom.extract._license_each` (a value beside each one of many).
"""

from __future__ import annotations

import functools
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from itertools import chain
from typing import Final

from pitloom.extract._license_apart import Others, without_expression
from pitloom.extract._license_gnu_names import respelled
from pitloom.extract._license_many import FEW
from pitloom.extract._license_relation import (
    DIFFERS,
    UNKNOWN,
    names_no_licence,
    relate,
    statement_family,
    states_proprietary,
)
from pitloom.extract._license_statement import LicenseStatement
from pitloom.extract._license_words import (
    Told,
    licence_names,
    listed_in,
    names_licence_of,
    naming_words,
    told_by_value,
    told_words,
    versions_of,
    words_that_name,
)

__all__ = [
    "DeclaredLicences",
    "is_name_of",
    "names_another_licence",
    "tells_another_licence",
]

#: One id of a licence expression.
_ID: Final = re.compile(r"[A-Za-z0-9.+-]+")
#: The exception of an expression, in a deprecated id too (``-with-GCC-exception``).
_EXCEPTION: Final = re.compile(r"(?i)[ -]with[ -][\w.-]+")


def tells_another_licence(
    statement: LicenseStatement, declared: Iterable[LicenseStatement]
) -> bool:
    """:meth:`DeclaredLicences.tells_another` of those *declared*."""
    return DeclaredLicences(declared).tells_another(statement)


def is_name_of(text: str, statement: LicenseStatement) -> bool:
    """Whether *text* is the name of the licence *statement* states, less
    exact, and no more (``LGPL`` or ``GNU LGPL`` of ``LGPL-3.0-or-later``,
    ``BSD`` of ``BSD License``; not ``MIT, but not for evil``)."""
    return DeclaredLicences([statement]).are_named_by(text)


def _may_be(statement: LicenseStatement, licence: LicenseStatement) -> bool:
    """Whether *statement* names *licence*, or that cannot be told; the words
    of a name that is not read tell."""
    kind = relate(licence, statement).kind
    if kind == UNKNOWN and statement.expression is None:
        return names_licence_of(statement.written or "", licence)
    return kind != DIFFERS


def names_another_licence(
    statement: LicenseStatement, declared: Iterable[LicenseStatement]
) -> bool:
    """:meth:`DeclaredLicences.has_not` of those *declared*."""
    return DeclaredLicences(declared).has_not(statement)


# pylint: disable-next=too-few-public-methods
class _Unread:
    """Values that are no expression, for each licence that one may name."""

    def __init__(self, values: Sequence[LicenseStatement]) -> None:
        self._values: Final = values
        self._told: Final = [
            one
            for one in without_expression(values)
            if states_proprietary(one) or statement_family(one) is not None
        ]

    @functools.cached_property
    def _by_word(self) -> dict[str, list[frozenset[str]]]:
        """The sets of words by which each names a licence, by the one of the
        set that the fewest have."""
        texts = (one.written or "" for one in self._values)
        found = set(chain.from_iterable(map(naming_words, texts)))
        uses = Counter(chain.from_iterable(found))
        held: dict[str, list[frozenset[str]]] = {}
        for words in found:
            rarest = min(words, key=lambda word: (uses[word], word))
            held.setdefault(rarest, []).append(words)
        return held

    def may_be(self, licence: LicenseStatement) -> bool:
        """Whether one names *licence*, or that cannot be told (:func:`_may_be`
        of any)."""
        if len(self._values) <= FEW:
            return any(_may_be(one, licence) for one in self._values)
        if any(_may_be(one, licence) for one in self._told):
            return True
        words = words_that_name(licence)
        near = chain.from_iterable(self._by_word.get(word, ()) for word in words)
        return any(one <= words for one in near)


class DeclaredLicences:
    """The licences *declared*, for each value that is compared with them:
    what is made of them all is made once."""

    def __init__(self, declared: Iterable[LicenseStatement]) -> None:
        self.statements: Final = tuple(declared)
        self._held: tuple[object, dict[str, list[set[str]]]] | None = None
        self._named: dict[str, bool] = {}

    @functools.cached_property
    def _expressions(self) -> str:
        return " ".join(one.expression or "" for one in self.statements)

    @functools.cached_property
    def _versions(self) -> set[str]:
        return versions_of(self._expressions)

    def _by_word(self) -> dict[str, list[set[str]]]:
        """The words that may name each, by every one of them; found again
        when the names of the licences are others."""
        names = licence_names()
        if self._held is None or self._held[0] is not names:
            found: dict[str, list[set[str]]] = {}
            for words in map(words_that_name, self.statements):
                for word in words:
                    found.setdefault(word, []).append(words)
            self._held = names, found
        return self._held[1]

    @functools.cached_property
    def _others(self) -> Others:
        return Others(self.statements)

    @functools.cached_property
    def _expressed(self) -> Others:
        return Others(one for one in self.statements if one.expression is not None)

    @functools.cached_property
    def _unread(self) -> _Unread:
        return _Unread([one for one in self.statements if one.expression is None])

    def _state_less(self, told: Told) -> bool:
        """Whether no expression of these has an exception, or a version, that
        a value states."""
        if not self._expressions.strip():
            return False
        if told.has_exception and " WITH " not in self._expressions:
            return True
        return bool(self._versions) and not told.versions <= self._versions

    def tells_another(self, statement: LicenseStatement) -> bool:
        """Whether the words of *statement* name a licence that is none of
        these. ``MIT/X11``, the old name of one licence, is ``MIT``.
        ``False`` when nothing is declared, and with no LicenseID database,
        which holds the list."""
        text = statement.written or ""
        told = told_by_value(text) if self.statements else None
        if told is None:
            return False
        known = self._by_word()
        if any(not any(one in known for one in part) for part in told.parts):
            return True
        if any(map(self._others.all_differ_from, listed_in(text))):
            return True
        return bool(told.parts) and self._state_less(told)

    def has_not(self, statement: LicenseStatement) -> bool:
        """Whether *statement*, a value read as no licence and no family,
        names a licence (``GPL``) that is none of these
        (:meth:`tells_another`)."""
        if not self.statements or not names_no_licence(statement):
            return False
        again = respelled(statement)
        if again is None:
            return self.tells_another(statement)
        said = str(again.expression)
        if said not in self._named:
            self._named[said] = not self._expressed.all_differ_from(again) or (
                self._unread.may_be(again) and not self._lack_a_part_of(said)
            )
        return not self._named[said]

    def _lack_a_part_of(self, licence: str) -> bool:
        """Whether no expression of these has the exception that *licence*, an
        expression, has; or some state its first licence and none the version
        (``GPL-2.0`` for ``GPL-3.0-or-later``): a name that tells neither beside
        them (``GNU GPL``) does not say that it is meant."""
        held = self._expressions
        if _EXCEPTION.search(licence) and not _EXCEPTION.search(held):
            return True
        first = _EXCEPTION.sub("", licence)
        kind = first.partition("-")[0]
        same = [one for one in _ID.findall(held) if one.partition("-")[0] == kind]
        return bool(same) and not versions_of(first) <= versions_of(" ".join(same))

    def are_named_by(self, text: str) -> bool:
        """Whether *text* is the name of one of these (:func:`is_name_of`)."""
        if not self.statements:
            return False
        return _is_in_one(*told_words(text), self._by_word())


def _is_in_one(
    every: set[str], some: set[str], held: Mapping[str, list[set[str]]]
) -> bool:
    """Whether one of the sets of words *held*, by each word, has *every*
    word and one of *some*."""
    if not every:
        return any(word in held for word in some)
    # those with the word that the fewest have
    few = min((held.get(word, []) for word in every), key=len)
    return any(every <= words and not some.isdisjoint(words) for words in few)
