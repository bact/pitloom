# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a value that names no licence tells, by its words, of another than
each one of many licences, without comparing it with them one by one: what is
told of each is a set of their places, kept as the bits of a number, so all
are compared at once.

See also: :mod:`pitloom.extract._license_words` (the words, and a value beside
licences taken together) and :mod:`pitloom.extract._license_apart` (one
licence beside many).
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable
from itertools import chain
from typing import Final

from pitloom.extract._license_declared import DeclaredLicences
from pitloom.extract._license_gnu_names import respelled
from pitloom.extract._license_many import FEW
from pitloom.extract._license_relation import (
    DIFFERS,
    SAME,
    SILENT,
    Term,
    relate,
    statement_family,
    states_proprietary,
    terms_of,
)
from pitloom.extract._license_statement import LicenseStatement
from pitloom.extract._license_value_beside import is_none_of, says_more
from pitloom.extract._license_words import (
    listed_in,
    told_by_value,
    versions_of,
    words_that_name,
)

__all__ = ["EachLicence"]

#: A set of more places than this is kept once made: there are few of them.
_MANY: Final = 64
#: How many answers for a licence that a value lists are kept.
_MAX_KEPT: Final = 256


class _Places:
    """The places in a list of *size*, by a key of what is there."""

    def __init__(self, size: int) -> None:
        self._size: Final = size
        self._places: Final[dict[Hashable, list[int]]] = {}
        self._kept: Final[dict[Hashable, int]] = {}

    def add(self, keys: Iterable[Hashable], place: int) -> None:
        """Have *place* under each of *keys*."""
        for key in dict.fromkeys(keys):
            self._places.setdefault(key, []).append(place)

    def under(self, key: Hashable) -> list[int]:
        """The places under *key*, in order."""
        return self._places.get(key, [])

    def bits(self, *keys: Hashable) -> int:
        """The places under any of *keys*, each a bit."""
        found = 0
        for key in keys:
            places = self.under(key)
            if key in self._kept:
                found |= self._kept[key]
                continue
            made = bytearray(self._size // 8 + 1)
            for place in places:
                made[place >> 3] |= 1 << (place & 7)
            bits = int.from_bytes(made, "little")
            if len(places) > _MANY:
                self._kept[key] = bits
            found |= bits
        return found


def _forms(terms: Iterable[Term]) -> list[tuple[str, str | None]]:
    """What a term that agrees with one of *terms* has too."""
    return [(one, term.exception) for term in terms for one in sorted(term.ids)]


#: The keys of :class:`_Places` for what is of no one id, word or version.
_LISTED, _ALONE, _CLOSED = range(3)
_EXPRESSED, _WITH, _VERSIONED = range(3)


# pylint: disable-next=too-few-public-methods
class EachLicence:
    """Each of *statements*, which name a licence, for the values that are
    compared with every one."""

    def __init__(self, statements: Iterable[LicenseStatement]) -> None:
        # the words of one that declares an expression are not compared
        self._stated: Final = list(
            {
                (
                    s.expression,
                    tuple(s.open_ids),
                    s.written if s.expression is None else None,
                ): s
                for s in statements
            }.values()
        )
        size = len(self._stated)
        self._all: Final = (1 << size) - 1
        self._together: Final = DeclaredLicences(self._stated)
        self._words: _Places | None = None
        self._ids: Final = _Places(size)
        self._by_form: Final = _Places(size)
        self._alone_by_form: Final = _Places(size)
        self._told: Final = _Places(size)
        self._families: Final[list[int]] = []
        self._differing: Final[dict[str, int]] = {}
        for place, one in enumerate(self._stated):
            self._add(place, one)

    def _add(self, place: int, one: LicenseStatement) -> None:
        terms = terms_of(one)
        self._ids.add(chain.from_iterable(term.group for term in terms), place)
        self._by_form.add(_forms(terms), place)
        if any(term.listed for term in terms):
            self._ids.add([_LISTED], place)
        if len(terms) == 1:
            self._ids.add([_ALONE], place)
            self._alone_by_form.add(_forms(terms), place)
        if states_proprietary(one):
            self._ids.add([_CLOSED], place)
        elif statement_family(one) is not None:
            self._families.append(place)
        said = one.expression or ""
        versions = versions_of(said)
        self._told.add(versions, place)
        for key, holds in (
            (_EXPRESSED, said.strip()),
            (_WITH, " WITH " in said),
            (_VERSIONED, versions),
        ):
            if holds:
                self._told.add([key], place)

    def _by_word(self) -> _Places:
        """The words that name each; made with a LicenseID database only."""
        if self._words is None:
            self._words = _Places(len(self._stated))
            for place, one in enumerate(self._stated):
                self._words.add(words_that_name(one), place)
        return self._words

    def _state_less(self, has_exception: bool, versions: set[str]) -> int:
        """Those whose expression has no exception, when a value *has* one, or
        states a version and not all of *versions*."""
        found = 0
        if has_exception:
            found = self._told.bits(_EXPRESSED) & ~self._told.bits(_WITH)
        have = self._all
        for version in versions:
            have &= self._told.bits(version)
        return found | (self._told.bits(_VERSIONED) & ~have)

    def _differ_from(self, licence: LicenseStatement) -> int:
        """Those that ``differs`` from *licence*, an expression, as
        :func:`~pitloom.extract._license_relation.relate` answers."""
        said = str(licence.expression)
        if said not in self._differing:
            if len(self._differing) >= _MAX_KEPT:
                self._differing.clear()
            self._differing[said] = self._find_differing(licence)
        return self._differing[said]

    def _find_differing(self, licence: LicenseStatement) -> int:
        terms = terms_of(licence)
        ids = sorted(set(chain.from_iterable(term.ids for term in terms)))
        near = self._ids.bits(*ids)
        forms = self._by_form
        if any(term.listed for term in terms):
            near |= self._ids.bits(_LISTED)
        if len(terms) > 1:
            near &= self._ids.bits(_ALONE)
            forms = self._alone_by_form
        agree = {place for form in _forms(terms) for place in forms.under(form)}
        for place in agree:
            if relate(licence, self._stated[place]).kind in (SAME, SILENT):
                near &= ~(1 << place)
        for place in self._families:
            if relate(licence, self._stated[place]).kind == DIFFERS:
                near |= 1 << place
        return near | self._ids.bits(_CLOSED)

    def is_none_of(self, statement: LicenseStatement) -> bool:
        """Whether *statement*, a value that names no licence, names one that
        is not that of any one of these, each taken alone
        (:func:`~pitloom.extract._license_value_beside.names_another_licence`)."""
        if respelled(statement) is not None:
            return is_none_of(statement, self._together)
        text = statement.written or ""
        told = told_by_value(text)
        if told is None:
            return False
        left = self._all
        for part in told.parts:
            left &= self._by_word().bits(*sorted(part))
        if told.parts:
            left &= ~self._state_less(told.has_exception, told.versions)
        listed = listed_in(text)
        while left and (licence := next(listed, None)) is not None:
            left &= ~self._differ_from(licence)
        if left.bit_count() > FEW:
            return False
        near = (one for place, one in enumerate(self._stated) if left >> place & 1)
        return all(says_more(statement, [one]) for one in near)
