# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a stated value that LicenseID reads as no licence still names
one: ``GPL`` and ``MIT, Apache-2.0`` do, ``Proprietary`` does not.

The words are those that start two or more ids of the SPDX licence list as a
name (``GPL-2.0-only``, ``GPL-3.0-only``); Pitloom keeps no list of its own.

See also: :mod:`pitloom.extract._license_relation` (two licences that are
read) and :mod:`pitloom.extract._license_family` (``BSD License``).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Final

from pitloom.extract._license_relation import names_no_licence
from pitloom.extract._license_statement import LicenseStatement
from pitloom.extract._license_text_match import ask_detector

if TYPE_CHECKING:
    from licenseid import LicenseDetector

__all__ = ["names_another_licence"]

_WORD: Final = re.compile(r"[A-Za-z0-9]+")


def _words(text: str) -> set[str]:
    return {word.casefold() for word in _WORD.findall(text)}


def _names_by_id(detector: LicenseDetector) -> dict[str, str]:
    """The name of each licence of the SPDX list, by its id."""
    return {
        row["license_id"]: row["name"] for row in detector.db.get_all_names_and_ids()
    }


def _licence_words(names: Mapping[str, str]) -> set[str]:
    """The words that name licences, of the ids of *names*. An id that
    starts in lower case starts with a word (``any-OSI``)."""
    first = Counter(licence.partition("-")[0] for licence in names)
    return {w.casefold() for w, n in first.items() if n > 1 and w[:1].isupper()}


def names_another_licence(
    statement: LicenseStatement, declared: Iterable[LicenseStatement]
) -> bool:
    """Whether *statement*, a value read as no licence and no family, has a
    word that names a licence (``GPL``) and is in none of those *declared*:
    not in their expressions or families, nor in the names of the licences
    in them (``Python`` beside ``PSF-2.0``). ``False`` when nothing is
    declared, and with no LicenseID database, which holds the list."""
    held = [s.expression or s.written or "" for s in declared]
    if not held or not names_no_licence(statement):
        return False
    said = _words(statement.written or "")
    for one in held:
        said -= _words(one)
    names = ask_detector(_names_by_id, declared=True) if said else None
    if not names:
        return False
    for one in held:
        for licence in re.split(r"[\s()]+", one):
            said -= _words(names.get(licence, ""))
    return bool(said & _licence_words(names))
