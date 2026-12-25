# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The parts of the table of licence lists: a row, the specification it is
from, and what reading a list by it gives.

See also: :mod:`pitloom.core.licence_list` (the public names).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from typing import Final, Literal

#: How the licences of one list relate: all apply (``AND``); one may be
#: chosen (``OR``); each is a statement of its own (``separate``); the
#: format does not say (``unstated``, read as ``separate``); only the first
#: counts, of files the first LicenseID identifies (``first``); the field
#: holds one value, no list (``one``).
Reading = Literal["AND", "OR", "separate", "unstated", "first", "one"]
#: Whether Pitloom reads the field.
Status = Literal["read", "not read", "planned"]

AND: Final = "AND"
OR: Final = "OR"
SEPARATE: Final = "separate"
UNSTATED: Final = "unstated"
FIRST: Final = "first"
ONE: Final = "one"
READ: Final = "read"
NOT_READ: Final = "not read"
PLANNED: Final = "planned"

#: An expression an ``AND`` or ``OR`` beside it could split.
_COMPOUND: Final = re.compile(r"\s(?:AND|OR)\s", re.IGNORECASE)


@dataclass(frozen=True)
class Spec:
    """A format's own specification, and the words of it a row rests on."""

    title: str
    #: ``None``: the format has no official specification.
    url: str | None
    #: The day the words were read, ``YYYY-MM-DD``.
    read: str
    #: A verbatim quotation; without a *url*, the sentence that says there
    #: is no specification; empty when the specification says nothing.
    words: str = ""
    version: str | None = None


@dataclass(frozen=True)
class ListedLicences:
    """The licences one list states, by its *row*."""

    row: ListReading
    #: Each licence, in the source's order, a repeat left out.
    statements: tuple[str, ...]
    #: The one expression of the list: the statement of a list of one, or
    #: the ``AND`` or ``OR`` of several; ``None`` when they are not joined.
    joined: str | None

    @property
    def text(self) -> str:
        """The list as one text, for a value that holds one: the expression,
        or the licences as they are named: a place holder, and what a
        conflict or a message shows of the list."""
        return ", ".join(self.statements) if self.joined is None else self.joined

    @property
    def assumed(self) -> bool:
        """Whether :attr:`joined` rests on Pitloom's choice, not on the
        format's words."""
        several = len(self.statements) > 1 and self.joined is not None
        return several and not self.row.by_specification


@dataclass(frozen=True)
# pylint: disable-next=too-many-instance-attributes
class ListReading:
    """How the licences one field of one format lists are read."""

    #: The stable key a reader passes.
    kind: str
    #: The format and the field, as the user's page names them.
    source: str
    field: str
    #: What the format says.
    reading: Reading
    spec: Spec
    #: What Pitloom does; another value than *reading* needs a *ruling*;
    #: ``None`` when it does not read the field.
    applied: Reading | None = None
    #: The dotted path of the function that reads the field; ``None`` when
    #: the field is not read.
    reader: str | None = None
    status: Status = READ
    #: For the user's page: when the field is read, and what of it is not.
    note: str = ""
    #: Who decided, and when, that *applied* is not *reading*.
    ruling: str | None = None
    #: Whether one item may be an SPDX expression.
    item_expression: bool = False
    #: What a separator inside one value means, where the format says so.
    separators: Mapping[str, Reading] = dataclass_field(default_factory=dict)

    @property
    def by_specification(self) -> bool:
        """Whether Pitloom does what the format says."""
        return self.applied == self.reading

    def _joined(self, statements: tuple[str, ...]) -> str | None:
        """The one expression of *statements*, or ``None``."""
        if len(statements) == 1:
            return statements[0]
        if self.applied not in (AND, OR) or not statements:
            return None
        if self.item_expression:
            statements = tuple(
                f"({s})" if _COMPOUND.search(s) else s for s in statements
            )
        return f" {self.applied} ".join(statements)

    def read(self, items: Iterable[str]) -> ListedLicences:
        """What *items*, in the order of the source, state: each once, and
        their ``AND`` or ``OR`` where Pitloom reads the list so. Two
        spellings of one licence are two items here."""
        statements = tuple(dict.fromkeys(items))
        if self.applied == FIRST:
            statements = statements[:1]
        return ListedLicences(self, statements, self._joined(statements))
