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

__all__ = ["is_later_unread", "respelled", "says_later"]

#: The GNU names LicenseID does not read, and what may stand after or round one, in
#: the order to replace them.
_GNU_SPELLINGS: Final = (
    (re.compile(r"(?i)\bgeneral\s+public\s+licen[cs]e\b"), "GPL"),
    (re.compile(r"(?i)\bfree\s+documentation\s+licen[cs]e\b"), "FDL"),
    (re.compile(r"(?i)\b(?:gnu\s+)?fdl\b"), "GFDL"),
    (re.compile(r"(?i)\b(?:gnu\s+)?(?:lesser|library)\s+gpl"), "LGPL"),
    (re.compile(r"(?i)\b(?:gnu\s+)?affero\s+gpl"), "AGPL"),
    (re.compile(r"(?i)\bgnu\s+(?=(?:[al]?gpl|gfdl))"), ""),
    # the abbreviation beside the name: GPL (GPL) v3
    (re.compile(r"(?i)\b([al]?gpl|gfdl)\s*\(\1\)"), r"\1"),
    (re.compile(r"(?i)(?<=gpl|fdl) ?\(((?:v|version |>=|\u2265)[^()]*)\)"), r" \1"),
    (re.compile(r"(?i)(?<=gpl|fdl)[ ,]+version (?=\d)"), " v"),
    # the ways to say "or later": (>= 3), v3 +, v3 or above, v3 or a later version
    (
        re.compile(
            r"(?i)(?<=gpl|fdl)[ ,]*(?:v(?:ersion)?\b\.?)? ?(?:>=|\u2265) ?"
            r"(?:v(?:ersion ?)?)?(?=\d)(\d+(?:\.\d+)*)"
        ),
        r" v\1 or later",
    ),
    (re.compile(r"(?i)(?<=gpl|fdl)([ ,]*v?\.? ?\d+(?:\.\d+)*) \+"), r"\1+"),
    (
        re.compile(
            r"(?i)(?<=gpl|fdl)([ ,v.\d]*)\b(?:or|and) (?:any |a )?"
            r"(?:above|greater|higher|later|newer)\b(?: versions?\b)?"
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
)
#: What says that a later version may be used; the ``+`` is that of ``v3 +``.
_LATER: Final = re.compile(
    r"\b(?:later|newer|higher)\b|\bor (?:any )?(?:above|greater)\b|\d ?\+|>=|\u2265",
    re.IGNORECASE,
)
#: What says that none may.
_NOT_LATER: Final = re.compile(
    r"\b(?:no|not|nor)\b(?: \w+){0,3} (?:later|newer|higher)\b", re.IGNORECASE
)
_GNU: Final = re.compile(r"(?:gpl|gfdl)(?![a-z])", re.IGNORECASE)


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


def is_later_unread(statements: Iterable[LicenseStatement]) -> bool:
    """Whether one of *statements*, values read as no licence, names a GNU licence
    and allows its later versions in words that :func:`respelled` does not read
    (``any later version of the GPL v3``): its licence is not one version only."""
    return any(
        says_later(written)
        and _GNU.search(_abbreviated(written)) is not None
        and respelled(one) is None
        for one in statements
        if (written := one.written)
    )
