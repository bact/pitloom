# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The name of a licence with no version (``GPL``), as all that a text holds.

See also: :mod:`pitloom.extract._license_family_word` (a licence file of it).
"""

from __future__ import annotations

import re
from typing import Final

from pitloom.extract._license_gnu_names import respelled
from pitloom.extract._license_statement import LicenseStatement
from pitloom.extract._license_words import named_firmly

__all__ = ["FAMILIES", "family_in", "is_family_name", "is_name_alone"]

#: The names of licences that are in use without a version, each the first part of its
#: ids. Not one that is also the name of a holder or a program (``Intel``, ``Python``).
FAMILIES: Final = frozenset(
    "afl agpl apache artistic bsd cddl cecill epl eupl gfdl gpl lgpl lppl mpl ofl osl"
    " psf".split()
)
#: The longest name, in characters.
_LONGEST: Final = 100


def family_in(text: str) -> set[str]:
    """Those of :data:`FAMILIES` that *text* is the name of: one line, and no more than
    its short name, with ``GNU`` or ``License`` or not, or the whole name that the SPDX
    licence list has, without the version. Empty when it is none."""
    line = text.strip().rstrip(".")
    if len(line) > _LONGEST or not re.fullmatch(r"[A-Za-z]+(?: [A-Za-z]+)*", line):
        return set()
    words = re.sub("licences?$", "license", line.casefold()).removeprefix("the ")
    short = words.removeprefix("gnu ").removesuffix(" license")
    if short in FAMILIES:
        return {short}
    parts = named_firmly(line).get(words, set())
    return parts if parts <= FAMILIES else set()


def is_family_name(text: str) -> bool:
    """Whether *text*, all that a file holds, is the name of a licence and no more."""
    return bool(family_in(text))


def is_name_alone(statement: LicenseStatement) -> bool:
    """Whether the text of *statement* is the name of a licence and no more, with its
    version or not (``GPL``, ``GNU AGPLv3``)."""
    return is_family_name(statement.written or "") or respelled(statement) is not None
