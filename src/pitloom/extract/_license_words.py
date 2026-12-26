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

import re
from collections import Counter
from collections.abc import Iterable
from itertools import accumulate
from typing import TYPE_CHECKING, Final, NamedTuple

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


def _parts_tell_another(text: str, held: list[LicenseStatement]) -> bool:
    """Whether a part of *text* is itself a licence, and none of *held*
    (``Zlib`` of ``MIT, Zlib``)."""
    parts = [one.strip() for one in _PART.split(_ADDRESS.sub(" ", text))]
    if len(parts) < 2:
        return False
    if "mit" in (one.casefold() for one in parts):
        parts = [one for one in parts if one.casefold() != "x11"]
    read = (read_statement(one, StatementSource("license")) for one in parts)
    return any(
        one is not None
        and one.expression is not None
        and all(relate(one, other).kind == DIFFERS for other in held)
        for one in read
    )


def _states_more(text: str, declared: Iterable[LicenseStatement]) -> bool:
    """Whether *text* states an exception, or a version, that no expression
    of *declared* has."""
    held = " ".join(one.expression or "" for one in declared)
    if not held.strip():
        return False
    if _EXCEPTION.search(text) and " WITH " not in held:
        return True
    versions = {v.removesuffix(".0") for v in _ID_VERSION.findall(held)}
    stated = {v.removesuffix(".0") for v in _STATED_VERSION.findall(text)}
    return bool(versions) and not stated <= versions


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
    """Whether the words of *statement* name a licence that is none of those
    *declared*. ``MIT/X11``, the old name of one licence, is ``MIT``.
    ``False`` when nothing is declared, and with no LicenseID database,
    which holds the list."""
    held = list(declared)
    names = ask_detector(_names, declared=True) if held else None
    if names is None:
        return False
    text = statement.written or ""
    told = _less_old_name(_own_words(text, names))
    known = set().union(*(_held_by(one, names) for one in held))
    if any(not parts & known for parts in told) or _parts_tell_another(text, held):
        return True
    return bool(told) and _states_more(text, held)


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


def names_licence_of(text: str, statement: LicenseStatement) -> bool:
    """Whether the words of *text* name the licence *statement* does, its
    version aside; with no LicenseID database, whether each is a word of
    *statement* as written, or one before its version (``GPL`` of
    ``GPLv3``), the X11 of ``MIT/X11`` and :data:`_JOINING_WORDS` aside."""
    names = ask_detector(_names, declared=True)
    if names is None:
        own = {one for one in _words(text) if not one.isdigit()} - _COMMON_WORDS
        own -= _JOINING_WORDS | ({"x11"} if "mit" in own else set())
        written = set(_words(statement.written or ""))
        return bool(own) and own <= written | {_VERSION.sub("", w) for w in written}
    told: set[str] = set().union(*_less_old_name(_own_words(text, names)))
    return bool(told & _held_by(statement, names))


def is_name_of(text: str, statement: LicenseStatement) -> bool:
    """Whether *text* is the name of the licence *statement* states, less
    exact, and no more (``LGPL`` or ``GNU LGPL`` of ``LGPL-3.0-or-later``,
    ``BSD`` of ``BSD License``; not ``MIT, but not for evil``)."""
    if not names_licence_of(text, statement):
        return False
    names = ask_detector(_names, declared=True)
    if names is None:
        return True
    own = set(_words(text)) - _COMMON_WORDS
    return own - ({"x11"} if "mit" in own else set()) <= _held_by(statement, names)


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
    """Whether *statement*, a value read as no licence and no family, names
    a licence (``GPL``) that is none of those *declared*
    (:func:`tells_another_licence`)."""
    held = list(declared)
    if not held or not names_no_licence(statement):
        return False
    again = respelled(statement)
    if again is not None:
        return not any(_may_be(one, again) for one in held)
    return tells_another_licence(statement, held)
