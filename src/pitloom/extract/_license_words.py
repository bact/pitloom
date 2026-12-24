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
from typing import TYPE_CHECKING, Final, NamedTuple

from pitloom.extract._license_relation import names_no_licence
from pitloom.extract._license_statement import LicenseStatement
from pitloom.extract._license_text_match import ask_detector

if TYPE_CHECKING:
    from licenseid import LicenseDetector

__all__ = ["names_another_licence"]

_WORD: Final = re.compile(r"[A-Za-z0-9]+")
#: The version a word ends with (``GPLv3``, ``Apache2``), or is.
_VERSION: Final = re.compile(r"(?i:v?\d+)$")
_LICENCE_WORDS: Final = frozenset({"licence", "licences", "licenses"})
#: The shortest abbreviation told by its capitals alone (``SSPL``).
_CAPITALS: Final = 3


def _first_part(licence: str) -> str:
    return licence.partition("-")[0]


def _words(text: str) -> list[str]:
    """The words of *text* in lower case, each spelling of "licence" one."""
    found = (word.casefold() for word in _WORD.findall(text))
    return ["license" if word in _LICENCE_WORDS else word for word in found]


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
            for one in {word, _VERSION.sub("", word)}:
                parts = self.words.get(one.casefold()) or self.capitals.get(one)
                if parts:
                    found.append(parts)
        whole = f" {' '.join(_words(text))} "
        found += [ids for name, ids in self.phrases.items() if f" {name} " in whole]
        return found


def _names(detector: LicenseDetector) -> _Names:
    """The :class:`_Names` of the SPDX licence list. An id that starts in
    lower case starts with a word (``any-OSI``), and so may one no other id
    shares its first part with (``Community-Spec-1.0``)."""
    rows = detector.db.get_all_names_and_ids()
    listed = {row["license_id"]: row["name"] for row in rows}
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


def names_another_licence(
    statement: LicenseStatement, declared: Iterable[LicenseStatement]
) -> bool:
    """Whether *statement*, a value read as no licence and no family, names
    a licence (``GPL``) that is none of those *declared*. ``MIT/X11``, the
    old name of one licence, is ``MIT``. ``False`` when nothing is
    declared, and with no LicenseID database, which holds the list."""
    held = list(declared)
    if not held or not names_no_licence(statement):
        return False
    names = ask_detector(_names, declared=True)
    if names is None:
        return False
    told = names.told_in(statement.written or "")
    known = set().union(*(_held_by(one, names) for one in held))
    if "mit" in known and {"mit"} in told:
        known.add("x11")
    return any(not parts & known for parts in told)
