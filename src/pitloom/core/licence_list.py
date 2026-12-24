# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a list of several licences is read, by the format that holds it.

One row (:class:`ListReading`) per licence field of a format, with the
format's own words and what Pitloom does; one function,
:func:`read_list`, that applies the row. A reader passes the items as its
source wrote them and its *kind*, and never joins licences itself (so far
the readers of classifiers, ``CITATION.cff``, model cards and dataset lists;
for any other field the row says what its reader does)
(``tests/test_licence_list_lint.py`` looks for one that does).

See also: :mod:`pitloom.core._licence_list_rows` and
:mod:`pitloom.core._licence_list_models` (the rows).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Final

from pitloom.core._licence_list_rows import ROWS
from pitloom.core._licence_list_types import (
    AND,
    FIRST,
    NOT_READ,
    ONE,
    OR,
    PLANNED,
    READ,
    SEPARATE,
    UNSTATED,
    ListedLicences,
    ListReading,
    Reading,
    Spec,
    Status,
)

__all__ = [
    "AND",
    "FIRST",
    "LIST_READINGS",
    "NOT_READ",
    "ONE",
    "OR",
    "PLANNED",
    "READ",
    "SEPARATE",
    "UNSTATED",
    "ListReading",
    "ListedLicences",
    "Reading",
    "Spec",
    "Status",
    "read_list",
]

#: The table: a row's *kind* -> the row, in the order of the user's page.
LIST_READINGS: Final[Mapping[str, ListReading]] = MappingProxyType(
    {row.kind: row for row in ROWS}
)


def read_list(kind: str, items: Iterable[str]) -> ListedLicences:
    """What *items*, the licences the field *kind* lists, in the order its
    source has them, say by the row of *kind* (:meth:`ListReading.read`).

    Raises:
        KeyError: no row has *kind*.
    """
    return LIST_READINGS[kind].read(items)
