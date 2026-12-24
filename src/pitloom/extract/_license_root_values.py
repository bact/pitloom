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
from pitloom.extract._license_root_read import DECLARED_KEY
from pitloom.extract._license_statement import StatementSource, read_statement

__all__ = [
    "is_recorded",
    "keeps_one_of",
    "kept_by",
    "licence_of",
    "licences_recorded",
    "values_of",
]


def licence_of(value: str) -> str:
    """The licence *value* reads as, else *value*: two spellings of one
    licence are one side of a conflict."""
    read = read_statement(value, StatementSource(DECLARED_KEY))
    return value.strip() if read is None or read.expression is None else read.expression


def keeps_one_of(conflict: FieldConflict, licences: set[str]) -> bool:
    """Whether the licence *conflict* keeps, its first candidate as it is
    written, is one of *licences*."""
    kept = kept_by([conflict])
    return kept is not None and licence_of(kept) in licences


def values_of(conflicts: Iterable[FieldConflict]) -> list[str]:
    """Each value *conflicts* list, as written, the one kept first."""
    return [str(one["value"]) for one in conflict_candidates(conflicts)]


def licences_recorded(conflicts: Iterable[FieldConflict]) -> set[str]:
    """The licences *conflicts*, between two sources of the project's
    metadata, list."""
    return {licence_of(value) for value in values_of(conflicts)}


def is_recorded(value: str, recorded: Iterable[str]) -> bool:
    """Whether *value* is one *recorded*, the values of a conflict, or one of
    the names, some with a comma, that such a value joins."""
    licence, name = licence_of(value), f", {value}, "
    return any(licence == licence_of(one) or name in f", {one}, " for one in recorded)


def kept_by(conflicts: Iterable[FieldConflict]) -> str | None:
    """The value the first of *conflicts* keeps; ``None`` with none."""
    return next(iter(values_of(conflicts)), None)
