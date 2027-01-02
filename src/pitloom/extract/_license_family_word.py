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

from collections.abc import Sequence
from dataclasses import replace

from pitloom.extract._license_family_name import FAMILIES, family_in, is_family_name
from pitloom.extract._license_own_name import ids_of
from pitloom.extract._license_relation import (
    DIFFERS,
    relate,
    statement_family,
    states_proprietary,
)
from pitloom.extract._license_root_read import RootRead
from pitloom.extract._license_statement import NO_MATCH, NOT_READ, LicenseStatement
from pitloom.extract._license_value_beside import names_another_licence

__all__ = ["as_named", "is_named_alone"]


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
    names = [family_in(one.written or "") for one in beside]
    names += [{one} for one in _families_of(declared)]
    return [
        read if family_in(read.text) in names else _as_value(read, declared)
        for read in reads
    ]


def _families_of(declared: Sequence[LicenseStatement]) -> set[str]:
    """The families that the licences *declared* are of, by their ids."""
    ids = ids_of([one.expression or "" for one in declared])
    return {one.partition("-")[0].casefold() for one in ids} & FAMILIES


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
