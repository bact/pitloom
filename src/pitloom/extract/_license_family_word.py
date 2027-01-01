# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file that holds the name of a licence and no more (``GPL``, ``BSD
License``), without the version that would make it one licence.

Beside a licence of another name it is another licence, as such a value of the
metadata is: both are declared. A file of one other word (``Dual``, ``Commercial``)
names none, and is one in words of its own.

See also: :mod:`pitloom.extract._license_own_words` (files in words of their own)
and :mod:`pitloom.extract._license_value_beside` (values).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace
from typing import Final

from pitloom.extract._license_relation import (
    DIFFERS,
    relate,
    statement_family,
    states_proprietary,
)
from pitloom.extract._license_root_read import RootRead
from pitloom.extract._license_statement import NO_MATCH, NOT_READ, LicenseStatement
from pitloom.extract._license_value_beside import names_another_licence
from pitloom.extract._license_words import named_firmly

__all__ = ["as_named", "is_family_name", "is_named_alone"]

#: The names of licences that are in use without a version, each the first part of its
#: ids. Not one that is also the name of a holder or a program (``Intel``, ``Python``).
_FAMILIES: Final = frozenset(
    "afl agpl apache artistic bsd cddl cecill epl eupl gfdl gpl lgpl lppl mpl ofl osl"
    " psf".split()
)
#: The longest name, in characters.
_LONGEST: Final = 100


def _family_in(text: str) -> set[str]:
    """Those of :data:`_FAMILIES` that *text* is the name of: one line, and no more than
    its short name, with ``GNU`` or ``License`` or not, or the whole name that the SPDX
    licence list has, without the version. Empty when it is none."""
    line = text.strip().rstrip(".")
    if len(line) > _LONGEST or not re.fullmatch(r"[A-Za-z]+(?: [A-Za-z]+)*", line):
        return set()
    words = re.sub("licences?$", "license", line.casefold()).removeprefix("the ")
    short = words.removeprefix("gnu ").removesuffix(" license")
    if short in _FAMILIES:
        return {short}
    parts = named_firmly(line).get(words, set())
    return parts if parts <= _FAMILIES else set()


def is_family_name(text: str) -> bool:
    """Whether *text*, all that a file holds, is the name of a licence and no more."""
    return bool(_family_in(text))


def as_named(
    reads: Sequence[RootRead], beside: Sequence[LicenseStatement]
) -> list[RootRead]:
    """*reads*, the licence files, each that is the name of a licence alone
    (:func:`is_family_name`) read as a value is, when it names none of those stated
    *beside* it or by another file."""
    stated = [*beside, *(read.statement for read in reads)]
    declared = [
        one
        for one in stated
        if one.expression is not None
        or states_proprietary(one)
        or statement_family(one) is not None
    ]
    if not declared:
        return list(reads)
    names = [_family_in(one.written or "") for one in beside]
    return [
        read if _family_in(read.text) in names else _as_value(read, declared)
        for read in reads
    ]


def is_named_alone(read: RootRead) -> bool:
    """Whether *read* is one that :func:`as_named` made a value of."""
    return read.statement.outcome == NO_MATCH and is_family_name(read.text)


def _as_value(read: RootRead, declared: Sequence[LicenseStatement]) -> RootRead:
    if read.statement.outcome != NOT_READ or not is_family_name(read.text):
        return read
    value = replace(read.statement, outcome=NO_MATCH, path=None)
    if statement_family(value) is not None:
        is_another = all(relate(value, one).kind == DIFFERS for one in declared)
    else:
        is_another = names_another_licence(value, declared)
    return replace(read, statement=value) if is_another else read
