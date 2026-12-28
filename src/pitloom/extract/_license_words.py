# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a stated value that LicenseID reads as no licence still names
one: ``GPL``, ``GPLv3 / commercial`` and ``Mozilla Public License`` do,
``Proprietary`` does not.

A licence is told by the first part of its id (``GPL`` of ``GPL-2.0-only``)
or by its name without the version, both from the SPDX licence list
LicenseID holds; Pitloom keeps no list of its own.

See also: :mod:`pitloom.extract._license_relation` (two licences that are
read) and :mod:`pitloom.extract._license_family` (``BSD License``).
"""

from __future__ import annotations

import functools
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from itertools import accumulate
from typing import TYPE_CHECKING, Final, NamedTuple

from pitloom.extract._license_apart import Others
from pitloom.extract._license_relation import (
    DIFFERS,
    UNKNOWN,
    names_no_licence,
    relate,
)
from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_text_match import ask_detector

if TYPE_CHECKING:
    from licenseid import LicenseDetector

__all__ = [
    "DeclaredLicences",
    "is_name_of",
    "joins_licences",
    "names_a_licence",
    "names_another_licence",
    "names_licence_of",
    "operands_of",
    "plain_words",
    "respelled",
    "tells_a_licence",
    "tells_another_licence",
]

_OPERATOR: Final = re.compile(r"\s(?:AND|OR|WITH)\s")
#: What joins the licences of a broken expression, in any letter case.
_JOINER: Final = re.compile(r"\s(?:AND|OR|WITH|[Aa]nd|[Oo]r)(?=\s)")
#: What is no licence in an expression: a bracket, the ``AND/`` of ``AND/OR``.
_BETWEEN: Final = re.compile(r"[()]|(?i:(?<=\s)and/(?=or\s))")
#: ``GPLv3 or any later version``: no operand of its own.
_LATER: Final = re.compile(
    r"(?i)\W*(?:at your option\W+)?(?:any )?(?:later|newer|higher)\b"
)
_JOINED: Final = re.compile(r"(?i)\b(?:and|or)\b|/")
#: What parts the licences of one text (``MIT, Zlib``).
_PART: Final = re.compile(r"(?i)[,;/|]|\b(?:and|or)\b")
_ADDRESS: Final = re.compile(r"\w+://\S+")
_WORD: Final = re.compile(r"[A-Za-z0-9]+")
_WORD_OR_BRACKET: Final = re.compile(r"[()]|[^\s()]+")
_WORD_OF_A_NAME: Final = re.compile(r"[\w+]+")
#: The version a word ends with (``GPLv3``, ``Apache2``), or is.
_VERSION: Final = re.compile(r"(?i:v?\d+)$")
_LICENCE_WORDS: Final = frozenset({"licence", "licences", "licenses"})
#: Words of a licence's name that tell none (:func:`_words`).
_COMMON_WORDS: Final = frozenset({"license", "the", "version"})
#: Words before the first of several licences (``either MIT or BSD``).
_JOINING_WORDS: Final = frozenset({"dual", "either", "licensed", "under"})
#: The shortest abbreviation told by its capitals alone (``SSPL``).
_CAPITALS: Final = 3
#: The GNU names LicenseID does not read, in the order to replace them.
_GNU_SPELLINGS: Final = (
    (re.compile(r"(?i)\b(?:gnu\s+)?(?:lesser|library)\s+gpl"), "LGPL"),
    (re.compile(r"(?i)\b(?:gnu\s+)?affero\s+gpl"), "AGPL"),
    (re.compile(r"(?i)\bgnu\s+(?=[al]?gpl)"), ""),
    (re.compile(r"(?i)(?<=gpl)[\s,]+version\s+(?=\d)"), " v"),
)
_COPYRIGHT: Final = re.compile(r"(?i)\bcopyright\b|\(c\)|\u00a9")
_COMPATIBLE: Final = re.compile(r"(?i)(?<![\w.+-])[\w.+-]+[\s-]compatible\b")
_EXCEPTION: Final = re.compile(r"(?i)\bexceptions?\b")
#: The version of an SPDX id, and one a text states as such.
_ANY_TEXT: Final = re.compile(r"\S")
_ID_VERSION: Final = re.compile(r"-(\d+(?:\.\d+)*)")
_STATED_VERSION: Final = re.compile(r"(?i)(?:v|version\s*)(\d+(?:\.\d+)*)")


def _first_part(licence: str) -> str:
    return licence.partition("-")[0]


def _words(text: str) -> list[str]:
    """The words of *text* in lower case, each spelling of "licence" one."""
    found = (word.casefold() for word in _WORD.findall(text))
    return ["license" if word in _LICENCE_WORDS else word for word in found]


def plain_words(words: Iterable[str]) -> list[str]:
    """The words and brackets of a text's *words* in lower case, with no
    bracket round the whole."""
    found = _WORD_OR_BRACKET.findall(" ".join(words).casefold())
    while found[:1] == ["("] and found[-1] == ")":
        depths = accumulate({"(": 1, ")": -1}.get(word, 0) for word in found[:-1])
        if 0 in depths:
            break
        found = found[1:-1]
    return found


def _phrase(name: str) -> str | None:
    """The words of *name*, a licence's, before its version, when they end
    in "License": ``mozilla public license``."""
    kept: list[str] = []
    for word in _words(name):
        if not _VERSION.sub("", word) or word == "v":
            break
        kept.append(word)
    return " ".join(kept) if len(kept) > 1 and kept[-1] == "license" else None


class _Names(NamedTuple):
    """What names a licence, each with the first parts of the ids it may be:
    *words* in any case, *capitals* as written, *phrases*; *listed*, the
    name of each id."""

    words: dict[str, set[str]]
    capitals: dict[str, set[str]]
    phrases: dict[str, set[str]]
    listed: dict[str, str]

    def told_in(self, text: str) -> list[set[str]]:
        """The licences *text* names: for each, the first parts of the ids
        it may be."""
        found: list[set[str]] = []
        for word in _WORD.findall(text):
            for one in dict.fromkeys((word, _VERSION.sub("", word))):
                parts = self.words.get(one.casefold()) or self.capitals.get(one)
                if parts:
                    found.append(parts)
        whole = f" {' '.join(_words(text))} "
        found += [ids for name, ids in self.phrases.items() if f" {name} " in whole]
        return found


#: The rows :func:`_names` read last, and what it made of them.
_last_names: list[tuple[object, _Names]] = []


def _names(detector: LicenseDetector) -> _Names:
    """The :class:`_Names` of the SPDX licence list, asked for each time: a
    database gone since is told, and one rebuilt gives new rows."""
    rows = detector.db.get_all_names_and_ids()
    for known, names in tuple(_last_names):
        if known is rows:
            return names
    names = _names_in({row["license_id"]: row["name"] for row in rows})
    _last_names[:] = [(rows, names)]
    return names


def _names_in(listed: dict[str, str]) -> _Names:
    """The :class:`_Names` of *listed*, the name of each id. An id that starts
    in lower case starts with a word (``any-OSI``), and so may one no other id
    shares its first part with (``Community-Spec-1.0``)."""
    found = _Names({}, {}, {}, listed)
    for part, number in Counter(map(_first_part, listed)).items():
        if number > 1 and part[0].isupper():
            found.words[part.casefold()] = {part.casefold()}
        elif part.isupper() and len(part) >= _CAPITALS:
            found.capitals[part] = {part.casefold()}
    for licence, name in listed.items():
        phrase = _phrase(name)
        if phrase is not None:
            found.phrases.setdefault(phrase, set()).add(_first_part(licence).casefold())
    return found


def _held_by(statement: LicenseStatement, names: _Names) -> set[str]:
    """The first parts of the ids *statement*, a licence declared, may be,
    and the words of their names (``Python`` of ``PSF-2.0``)."""
    if statement.expression is None:
        written = statement.written or ""
        return set(_words(written)).union(*names.told_in(written))
    held: set[str] = set()
    for licence in re.split(r"[\s()]+", statement.expression):
        held.add(_first_part(licence).casefold())
        held.update(_words(names.listed.get(licence, "")))
    return held


def respelled(statement: LicenseStatement) -> LicenseStatement | None:
    """*statement*, a value read as no licence, as LicenseID reads it once
    its GNU names are abbreviations (``GNU Lesser GPL v3`` is ``LGPL v3``);
    ``None`` when that names no licence either."""
    text = statement.written or ""
    for pattern, name in _GNU_SPELLINGS:
        text = pattern.sub(name, text)
    if text == statement.written:
        return None
    found = read_statement(text.strip(), StatementSource(statement.label))
    return None if found is None or found.expression is None else found


def _own_words(text: str, names: _Names) -> list[set[str]]:
    """The licences *text* names, those of a holder's name after a copyright
    sign (``MIT (c) 2015 Intel``) and of ``GPL compatible`` left out."""
    text = _COMPATIBLE.sub(" ", text)
    return names.told_in(_COPYRIGHT.split(text)[0]) or names.told_in(text)


def _less_old_name(told: list[set[str]]) -> list[set[str]]:
    """*told* without the X11 of ``MIT/X11``, the old name of one licence."""
    return [t for t in told if t != {"x11"}] if {"mit"} in told else told


def _parts_of(text: str) -> list[str]:
    """The licences that *text* lists, when several (``MIT`` and ``Zlib`` of
    ``MIT, Zlib``); not the X11 of ``MIT, X11``."""
    parts = [one.strip() for one in _PART.split(_ADDRESS.sub(" ", text))]
    if len(parts) < 2:
        return []
    if "mit" in (one.casefold() for one in parts):
        parts = [one for one in parts if one.casefold() != "x11"]
    return parts


def _told_by(text: str, names: _Names) -> set[str]:
    """The first parts of the ids of the licences *text* names."""
    return set().union(*_less_old_name(_own_words(text, names)))


def names_a_licence(text: str, *, quiet: bool = False) -> bool:
    """Whether *text*, a file's, names a licence of the SPDX list: by its name
    (``MIT license``) or its id (``Apache-2.0``), not by one word that is also
    another's name (``Python``). ``False`` with no LicenseID database, which
    is said unless *quiet*."""
    names = ask_detector(_names, declared=True, quiet=quiet)
    if names is None:
        return False
    whole = f" {' '.join(_words(text))} "
    if any(f" {name} " in whole for name in names.phrases):
        return True
    ids = {one for one in names.listed if one.isupper() or "-" in one}
    return not ids.isdisjoint(one.strip(".,;:()'\"") for one in text.split())


def tells_another_licence(
    statement: LicenseStatement, declared: Iterable[LicenseStatement]
) -> bool:
    """:meth:`DeclaredLicences.tells_another` of those *declared*."""
    return DeclaredLicences(declared).tells_another(statement)


def tells_a_licence(statement: LicenseStatement) -> bool:
    """Whether the words of *statement* name any licence (``GPL``, not
    ``Dual``); ``False`` with no LicenseID database."""
    if statement.expression is not None or respelled(statement) is not None:
        return True
    names = ask_detector(_names, declared=True)
    text = statement.written or ""
    return names is not None and bool(_own_words(text, names))


def value_states_a_licence(value: str) -> bool:
    """Whether *value*, declared as a licence, names one or a family of them,
    even one that cannot be read (``MIT OR Foo``); not ``Dual``."""
    read = read_statement(value, StatementSource("license"))
    return read is not None and (tells_a_licence(read) or not names_no_licence(read))


def joins_licences(
    statement: LicenseStatement, listed: Iterable[LicenseStatement]
) -> bool:
    """Whether *statement*, a value read as no licence, says how several
    licences combine (``BSD or Apache License, Version 2.0``), all those
    *listed* among them (with no LicenseID database, by
    :func:`names_licence_of`)."""
    names = ask_detector(_names, declared=True)
    text = _ADDRESS.sub(" ", statement.written or "")
    if _JOINED.search(text) is None:
        return False
    if names is None:
        texts = operands_of(text)
        return all(any(names_licence_of(t, one) for t in texts) for one in listed)
    told = _less_old_name(_own_words(text, names))
    if len({frozenset(parts) for parts in told}) < 2:
        return False
    parts = set().union(*told)
    return all(_held_by(one, names) & parts for one in listed)


def operands_of(text: str) -> list[str]:
    """What *text*, a broken expression, joins, its brackets left out: an
    empty one where a licence is missing (``MIT OR``)."""
    parts = _JOINER.split(f" {_BETWEEN.sub(' ', f' {text} ')} ")
    return [one.strip() for one in parts if not _LATER.match(one)]


def _told_words(text: str) -> set[str]:
    """The words of *text* that may name a licence, with no database."""
    own = {one for one in _words(text) if not one.isdigit()} - _COMMON_WORDS
    return own - _JOINING_WORDS - ({"x11"} if "mit" in own else set())


def _written_words(statement: LicenseStatement) -> set[str]:
    """The words of *statement* as written, and each without its version."""
    written = set(_words(statement.written or ""))
    return written | {_VERSION.sub("", word) for word in written}


def names_licence_of(text: str, statement: LicenseStatement) -> bool:
    """Whether the words of *text* name the licence *statement* does, its
    version aside; with no LicenseID database, whether each is a word of
    *statement* as written, or one before its version (``GPL`` of
    ``GPLv3``), the X11 of ``MIT/X11`` and :data:`_JOINING_WORDS` aside."""
    names = ask_detector(_names, declared=True)
    if names is None:
        own = _told_words(text)
        return bool(own) and own <= _written_words(statement)
    return bool(_told_by(text, names) & _held_by(statement, names))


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


class DeclaredLicences:
    """The licences *declared*, for each value that is compared with them:
    what is made of them all is made once."""

    def __init__(
        self, declared: Iterable[LicenseStatement], *, singly: bool = False
    ) -> None:
        self.statements: Final = tuple(declared)
        #: Whether an answer that a value names another holds of each alone.
        self._singly: Final = singly
        self._held: tuple[_Names | None, dict[str, list[set[str]]]] | None = None
        self._named: dict[str, bool] = {}
        self._each: dict[re.Pattern[str], bool] = {}

    @functools.cached_property
    def _expressions(self) -> str:
        return " ".join(one.expression or "" for one in self.statements)

    @functools.cached_property
    def _versions(self) -> set[str]:
        found = _ID_VERSION.findall(self._expressions)
        return {version.removesuffix(".0") for version in found}

    def _by_word(self, names: _Names | None) -> dict[str, list[set[str]]]:
        """The words that may name each, by every one of them: those of
        *names*, else, with no LicenseID database, those as written."""
        if self._held is None or self._held[0] is not names:
            found: dict[str, list[set[str]]] = {}
            for one in self.statements:
                words = _written_words(one) if names is None else _held_by(one, names)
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

    def _each_has(self, pattern: re.Pattern[str]) -> bool:
        """Whether the expression of each has *pattern*, when each is to be
        told of alone."""
        if self._singly and pattern not in self._each:
            found = (pattern.search(one.expression or "") for one in self.statements)
            self._each[pattern] = all(found)
        return not self._singly or self._each[pattern]

    def _states_more(self, text: str) -> bool:
        """Whether *text* states an exception, or a version, that no
        expression of these has."""
        if not self._expressions.strip():
            return False
        if (
            _EXCEPTION.search(text)
            and " WITH " not in self._expressions
            and self._each_has(_ANY_TEXT)
        ):
            return True
        stated = {v.removesuffix(".0") for v in _STATED_VERSION.findall(text)}
        return (
            bool(self._versions)
            and not stated <= self._versions
            and self._each_has(_ID_VERSION)
        )

    def tells_another(self, statement: LicenseStatement) -> bool:
        """Whether the words of *statement* name a licence that is none of
        these. ``MIT/X11``, the old name of one licence, is ``MIT``.
        ``False`` when nothing is declared, and with no LicenseID database,
        which holds the list."""
        names = ask_detector(_names, declared=True) if self.statements else None
        if names is None:
            return False
        text = statement.written or ""
        told, known = _less_old_name(_own_words(text, names)), self._by_word(names)
        if any(not any(one in known for one in parts) for parts in told):
            return True
        read = (read_statement(p, StatementSource("license")) for p in _parts_of(text))
        if any(
            self._others.all_differ_from(one)
            for one in read
            if one is not None and one.expression is not None
        ):
            return True
        return bool(told) and self._states_more(text)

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
            self._named[said] = not self._expressed.all_differ_from(again) or any(
                _may_be(one, again) for one in self.statements if one.expression is None
            )
        return not self._named[said]

    def are_named_by(self, text: str) -> bool:
        """Whether *text* is the name of one of these (:func:`is_name_of`)."""
        if not self.statements:
            return False
        names = ask_detector(_names, declared=True)
        held = self._by_word(names)
        if names is None:
            own = _told_words(text)
            return bool(own) and _is_in_one(own, own, held)
        own = set(_words(text)) - _COMMON_WORDS
        own -= {"x11"} if "mit" in own else set()
        return _is_in_one(own, _told_by(text, names), held)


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
