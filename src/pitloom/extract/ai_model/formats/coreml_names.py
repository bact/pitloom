# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The names and map entries of an ML Program, read within its bounds.

See also: :mod:`pitloom.extract.ai_model.formats.coreml_program` (the walk
built on it, and the bounds' rules).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, NamedTuple

from . import coreml_tables as t
from ._errors import LimitExceeded
from .protobuf_wire import LENGTH_DELIMITED, Field, Message

if TYPE_CHECKING:
    from collections.abc import Iterator

    from .coreml_features import Reader

__all__ = ["EMPTY", "Entry", "ProgramFields"]

_NAME_BOUND: Final = "max_coreml_name_bytes"
_TOTAL_BOUND: Final = "max_coreml_total_string_bytes"
#: An empty message: a map entry with no value holds the type's default.
EMPTY: Final[Message] = ()


class Entry(NamedTuple):
    """A map entry: its key and its value (``None``: absent)."""

    key: Field | None
    value: Message | None


class ProgramFields:
    """The fields of an ML Program's messages, each name read charged to
    the *reader*'s string budget."""

    def __init__(self, reader: Reader) -> None:
        self.reader = reader
        self.limits = reader.limits

    def fields(self, message: Message) -> Iterator[Field]:
        """The length-delimited fields of *message*."""
        for field in self.reader.fields(message):
            if field.wire_type == LENGTH_DELIMITED:
                yield field

    def charge(self, size: int) -> None:
        """Charge *size* bytes read to the read's string budget."""
        self.reader.string_bytes += size
        if self.reader.string_bytes > self.limits.max_coreml_total_string_bytes:
            raise LimitExceeded(
                f"more than {self.limits.max_coreml_total_string_bytes} bytes"
                " of strings",
                _TOTAL_BOUND,
            )

    def name(self, field: Field | None) -> bytes:
        """A name's bytes (``b""`` when absent, proto3's default), within
        :attr:`Limits.max_coreml_name_bytes`."""
        if field is None or field.wire_type != LENGTH_DELIMITED:
            return b""
        most = self.limits.max_coreml_name_bytes
        if field.value > most:
            raise LimitExceeded(f"a name of over {most} bytes", _NAME_BOUND)
        self.charge(field.value)
        return self.reader.source.read(field.start, field.end)

    def starts(self, field: Field | None, expected: bytes, *, whole: bool) -> bool:
        """Whether string *field* is *expected* (*whole*) or starts with it:
        its length compared first, at most ``len(expected)`` bytes read. An
        absent string is ``""`` (proto3)."""
        if field is None or field.wire_type != LENGTH_DELIMITED:
            return whole and not expected
        size = len(expected)
        if field.value < size or (whole and field.value != size):
            return False
        self.charge(size)
        return self.reader.source.read(field.start, field.start + size) == expected

    def entry(self, entry: Field) -> Entry | None:
        """The key (the last met) and the merged message value of map
        entry *entry*, ``None`` for an absent value; ``None`` for an entry
        whose key or value is of another wire type, which protobuf keeps
        as an unknown field, not as an entry of the map."""
        key: Field | None = None
        value = self.reader.parts()
        for field in self.reader.fields(entry.message):
            if field.number not in (t.MAP_KEY, t.MAP_VALUE):
                continue
            if field.wire_type != LENGTH_DELIMITED:
                return None
            if field.number == t.MAP_KEY:
                key = field
            else:
                value.add(field)
        return Entry(key, value.message)

    def keep(self, kept: dict[bytes, Message], entry: Field) -> None:
        """Keep the map entry *entry* in *kept* by its key (an absent value
        an empty message, which replaces an earlier one of its key), within
        :attr:`Limits.max_coreml_functions`."""
        found = self.entry(entry)
        if found is None:
            return
        kept[self.name(found.key)] = found.value or EMPTY
        if len(kept) > self.limits.max_coreml_functions:
            raise LimitExceeded(
                f"more than {self.limits.max_coreml_functions} functions or"
                " block specializations of one",
                "max_coreml_functions",
            )

    def check_depth(self, depth: int) -> None:
        """Stop the walk at a block or value nested too deep."""
        if depth > self.limits.max_coreml_nesting:
            raise LimitExceeded(
                f"nested over {self.limits.max_coreml_nesting} levels",
                "max_coreml_nesting",
            )
