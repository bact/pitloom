# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A GNU licence stated by a name that LicenseID does not read, and whether a value
allows the later versions of its licence: the text of the licence does not say.

See also: :mod:`pitloom.extract._license_words` (any other name).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Final

from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)

__all__ = ["is_variant_unread", "names_gnu_licence", "respelled", "says_later"]

#: The GNU names LicenseID does not read, and what may stand after or round one, in
#: the order to replace them.
_GNU_SPELLINGS: Final = (
    (re.compile(r"(?i)\bgeneral\s+public\s+licen[cs]e\b"), "GPL"),
    # "General" left out
    (
        re.compile(r"(?i)\bgnu\s+(?:(lesser|library|affero)\s+)?public\s+licen[cs]e\b"),
        r"\1 GPL",
    ),
    (re.compile(r"(?i)\bfree\s+documentation\s+licen[cs]e\b"), "FDL"),
    (re.compile(r"(?i)\b(?:gnu\s+)?fdl\b"), "GFDL"),
    (re.compile(r"(?i)\b(?:gnu\s+)?(?:lesser|library)\s+gpl"), "LGPL"),
    (re.compile(r"(?i)\b(?:gnu\s+)?affero\s+gpl"), "AGPL"),
    (re.compile(r"(?i)\bgnu(?:\s+|\s?/\s?)(?=(?:[al]?gpl|gfdl))"), ""),
    # the abbreviation beside the name: GPL (GPL) v3
    (re.compile(r"(?i)\b([al]?gpl|gfdl)\s*\(\1\)"), r"\1"),
    (re.compile(r"(?i)(?<=gpl|fdl) ?\(((?:v|version |>=|\u2265)[^()]*)\)"), r" \1"),
    # and with its version: v3 (GPLv3), (GPLv3+)
    (
        re.compile(
            r"(?i)\b([al]?gpl|gfdl)(?:[ ,]*v?(\d(?:\.\d)?))? ?"
            r"\(\1[ -]?v?(?(2)\2|(\d(?:\.\d)?))(\+?)\)"
        ),
        r"\1 v\2\3\4",
    ),
    (re.compile(r"(?i)(?<=gpl|fdl)[ ,]+(?:version|v(?:er)?\.) ?(?=\d)"), " v"),
    # the ways to say "or later": (>= 3), v3 +, v3 or above, v3 or a later version
    (
        re.compile(
            r"(?i)(?<=gpl|fdl)[ ,]*(?:v(?:ersion)?\b\.?)? ?(?:>=|\u2265) ?"
            r"(?:v(?:ersion ?)?)?(?=\d)(\d+(?:\.\d+)*)"
        ),
        r" v\1 or later",
    ),
    (
        re.compile(
            r"(?i)(?<=gpl|fdl)([ ,-]*v?\.? ?\d+(?:\.\d+)*)(?: \+| ?\(\+\)|[ -]?plus\b)"
        ),
        r"\1+",
    ),
    (re.compile(r"(?i)(?<=gpl|fdl)([ ,v.\d-]*\d)orlater\b"), r"\1 or later"),
    (
        re.compile(
            r"(?i)(?<=gpl|fdl)([ ,v.\d]*)\b(?:or|and) (?:any |a )?"
            r"(?:above|greater|higher|later|newer|posterior)\b(?: versions?\b)?"
        ),
        r"\1or later",
    ),
    # what may stand round the name: ``Licensed under the``, ``(see COPYING)``
    (
        re.compile(
            r"(?i)^\s*(?:(?:licen[cs]ed|released|distributed)\s+under\s+)?"
            r"(?:the\s+)?(?:terms\s+of\s+(?:the\s+)?)?(?=(?:[al]?gpl|gfdl))"
        ),
        "",
    ),
    # that file only: one of another name may hold an exception or more terms
    (
        re.compile(
            r"(?i)^((?:[al]?gpl|gfdl)[^()]*?)(?<![\s,;.])[\s,;.]*\(?"
            r"\bsee (?:the )?(?:file )?(?:copying|licen[cs]e)"
            r"(?:\.(?:md|rst|txt))?(?:\s+file)?(?:\s+for\s+(?:more\s+)?details)?"
            r"\)?\.?\s*$"
        ),
        r"\1",
    ),
    (re.compile(r"(?i)^((?:[al]?gpl|gfdl)[^()]*?\S)(?<! the) licen[cs]e\s*$"), r"\1"),
)
#: What says that a later version may be used; the ``+`` is that of ``v3 +``.
_LATER: Final = re.compile(
    r"\b(?:later|newer|higher|subsequent|(?:more|most) recent|thereafter"
    r"|successors?|plus|posterior|minimum|at least|future versions?|versions? after)\b"
    r"|\b(?:from|starting (?:at|from|with)) (?:v|version )?\d"
    r"|(?:\b(?:or|and)|&)[ -](?:any |a )?"
    r"(?:above|beyond|following|future|greater|more|over|superior|up)\b"
    # not a year of copyright: 2020 onwards
    r"|(?<!\d{4} )\b(?:up|on)wards?\b"
    r"|\d ?\(?\+|> ?=? ?(?:v|version )?\d|\u2265",
    re.IGNORECASE,
)
#: What says that none may; not ``not only v3 but later versions``.
_NOT_LATER: Final = re.compile(
    r"\b(?:no|not|nor|never|without)\b(?! (?:just|only)\b)(?: \w+){0,3}"
    r" (?:later|newer|higher)\b",
    re.IGNORECASE,
)
#: What says that a GNU licence is not the one: ``not GPL v3``; not ``not
#: only GPL v3 but later versions``.
_NOT_GNU: Final = re.compile(
    r"\b(?:no|not|never|without)\b(?! (?:just|only)\b)"
    r"(?: (?!later\b|newer\b|higher\b)\w+){0,2}"
    r" (?:gnu\b|[al]?gpl|gfdl)",
    re.IGNORECASE,
)
_ONLY: Final = re.compile(r"\bonly\b", re.IGNORECASE)
#: An abbreviation of a GNU licence, its version glued to it or not (``GPLv3``).
_GNU: Final = re.compile(r"(?:gpl|gfdl)(?=v[ .]?\d|version|[^a-z]|$)", re.IGNORECASE)


def _abbreviated(text: str) -> str:
    """*text* with its GNU names as :data:`_GNU_SPELLINGS` has them, and each run
    of white space one space."""
    text = " ".join(text.split())
    for pattern, name in _GNU_SPELLINGS:
        text = pattern.sub(name, text)
    return text.strip()


def respelled(statement: LicenseStatement) -> LicenseStatement | None:
    """*statement*, a value read as no licence, as LicenseID reads it once
    its GNU names are abbreviations with nothing round them (``GNU Lesser GPL v3``
    is ``LGPL v3``); ``None`` when that names no licence either."""
    written = statement.written or ""
    text = _abbreviated(written)
    if text == written:
        return None
    found = read_statement(text, StatementSource(statement.label))
    return None if found is None or found.expression is None else found


def says_later(text: str) -> bool:
    """Whether *text*, a value, allows the later versions of a licence (``v3+``,
    ``version 3 or later``, ``>= 3``); not ``no later version``."""
    return bool(_LATER.search(_NOT_LATER.sub(" ", " ".join(text.split()))))


def names_gnu_licence(text: str) -> bool:
    """Whether *text*, a value, names a GNU licence, in full or not."""
    return _GNU.search(_abbreviated(text)) is not None


def _is_of_the_other_variant(text: str, licence: str) -> bool:
    """Whether *text* allows the later versions and *licence*, an expression, has
    one version *only*; or *text* allows none and *licence* does; or *text* denies
    a licence, with its later versions or before it names another."""
    text = " ".join(text.split())
    denied = _NOT_GNU.search(text)
    # a licence named before the "not" is not the one denied: GPL v3, not LGPL
    if denied and (_LATER.search(text) or not _GNU.search(text[: denied.start()])):
        return True
    if says_later(text):
        return "-only" in licence
    allows_none = _NOT_LATER.search(text) or _ONLY.search(text)
    return allows_none is not None and "-or-later" in licence


def is_variant_unread(statements: Iterable[LicenseStatement], licence: str) -> bool:
    """Whether one of *statements*, values read as no licence, names a GNU licence
    and, in words that :func:`respelled` does not read (``any later version of the
    GPL v3``), the other variant than that of *licence*, an expression that would
    be concluded."""
    return any(
        _is_of_the_other_variant(written, licence)
        and names_gnu_licence(written)
        and respelled(one) is None
        for one in statements
        if (written := one.written)
    )
