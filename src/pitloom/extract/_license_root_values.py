# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The values of a licence conflict, and whether one of them is a licence.

See also: :mod:`pitloom.extract._license_root` (which declares and concludes
beside a conflict), :mod:`pitloom.extract._license_root_conflict` (which finds
one).
"""

from __future__ import annotations

from collections.abc import Iterable

from pitloom.core.field_conflict import FieldConflict, conflict_candidates
from pitloom.extract._license_root_read import DECLARED_KEY, RootLicence
from pitloom.extract._license_statement import StatementSource, read_statement

__all__ = ["keeps_one_of", "licence_of", "licences_recorded", "value_of"]


def value_of(licence: RootLicence | None) -> str | None:
    """The value of *licence*, if there is one."""
    return None if licence is None else licence.value


def licence_of(value: str) -> str:
    """The licence *value* reads as, else *value*: two spellings of one
    licence are one side of a conflict."""
    read = read_statement(value, StatementSource(DECLARED_KEY))
    return value.strip() if read is None or read.expression is None else read.expression


def keeps_one_of(conflict: FieldConflict, licences: set[str]) -> bool:
    """Whether the licence *conflict* keeps, its first candidate as it is
    written, or a name of the classifiers it joins, is one of *licences*."""
    first = next(iter(conflict_candidates([conflict])), None)
    if first is None:
        return False
    kept = str(first["value"])
    names = f", {kept}, "
    return licence_of(kept) in licences or any(
        f", {one}, " in names for one in licences
    )


def licences_recorded(conflicts: Iterable[FieldConflict]) -> set[str]:
    """The licences *conflicts*, between two sources of the project's
    metadata, list, also as written: the classifiers of a list, joined, are
    no one licence, whatever LicenseID reads."""
    written = {str(c["value"]) for c in conflict_candidates(conflicts)}
    return written | set(map(licence_of, written))
