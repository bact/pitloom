# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A small, bounded reader of the protobuf wire format, with no schema.

:func:`fields` walks the fields of one message region ``[start, end)`` of a
:class:`WireSource` and yields each as a :class:`Field`: its number, its
wire type and its value (a varint or a fixed-size number) or, for a
length-delimited field, its length and payload span. A payload is never
read by the walk: the caller decides which spans to enter (a 482 MB
neural-network member costs a seek, not a read).

Rules, as the protobuf encoding defines them:

- A key is a varint ``(number << 3) | wire_type``. Field number 0, or one
  above ``2**29 - 1``, is :class:`Malformed`.
- Wire types 0 (varint), 1 (fixed 64 bits), 2 (length-delimited) and 5
  (fixed 32 bits) are read. Groups (3 and 4, proto2 only) and the undefined
  types 6 and 7 are :class:`Malformed`.
- A varint is at most 10 bytes, and its tenth byte at most 1 (64 bits).
  Longer, or cut short by its region, is :class:`Malformed`.
- Every length and fixed-size value is checked against its enclosing
  region, so a nested length that lies is caught at its own level.
- Merge rule (the caller's): a singular field that appears more than once
  takes its last value; protobuf merges a repeated singular *message*
  instead, which no writer relies on (none splits a message), so a reader
  of this module takes the last one too and says so. A map entry is a
  repeated message of key (field 1) and value (field 2); its missing key
  or value is the type's default; a repeated key keeps its last value. A
  oneof keeps its last member.
- A known field number with an unexpected wire type is an unknown field,
  as protobuf parsers keep it, so a caller skips it.

Every field and every packed element read is charged to a :class:`Budget`
(:class:`LimitExceeded` past it), so the work of a walk is bounded by the
caller, whatever the nesting or repetition in the file.

See also: :mod:`pitloom.extract.ai_model.formats.coreml` (the first schema
read through it).
"""

from __future__ import annotations

import mmap
import os
from typing import IO, TYPE_CHECKING, NamedTuple

from ._errors import LimitExceeded, Malformed

if TYPE_CHECKING:
    from collections.abc import Iterator

    Buffer = bytes | bytearray | memoryview | mmap.mmap

VARINT = 0
FIXED64 = 1
LENGTH_DELIMITED = 2
FIXED32 = 5
#: Largest field number protobuf allows.
LARGEST_FIELD_NUMBER = (1 << 29) - 1
_VARINT_BYTES = 10
_FIXED_SIZES = {FIXED64: 8, FIXED32: 4}
#: The field numbers of a map entry's key and value.
_MAP_KEY = 1
_MAP_VALUE = 2
#: Bytes a file-object source reads at a time.
DEFAULT_WINDOW = 1 << 16


class Field(NamedTuple):
    """One field of a message.

    Attributes:
        number: The field number.
        wire_type: :data:`VARINT`, :data:`FIXED64`,
            :data:`LENGTH_DELIMITED` or :data:`FIXED32`.
        value: The varint, or the fixed-size value as an unsigned
            little-endian number; for a length-delimited field, its length.
        start: Where the value (the payload, for a length-delimited field)
            starts.
        end: Where it ends (exclusive).
    """

    number: int
    wire_type: int
    value: int
    start: int
    end: int


# pylint: disable-next=too-few-public-methods
class Budget:
    """A count of work units a walk may spend, one per field or packed
    element read.

    Attributes:
        limit: The units allowed.
        bound: The name the :class:`LimitExceeded` it raises carries.
        spent: The units spent so far.
    """

    def __init__(self, limit: int, bound: str) -> None:
        self.limit = limit
        self.bound = bound
        self.spent = 0

    def spend(self, units: int = 1) -> None:
        """Charge *units*.

        Raises:
            LimitExceeded: Past :attr:`limit`.
        """
        self.spent += units
        if self.spent > self.limit:
            raise LimitExceeded(f"more than {self.limit} work units", self.bound)


# pylint: disable-next=too-few-public-methods
class WireSource:
    """Random access to the bytes of a protobuf file: a bytes-like buffer
    (``bytes``, ``bytearray``, ``memoryview``, a memory map) or a seekable
    binary file object, read through a window of *window* bytes. Nothing is
    read until a field asks for it.

    Attributes:
        size: The number of bytes.
        bytes_read: The bytes read from a file object so far (``0`` for a
            buffer, which is never copied whole).
    """

    def __init__(self, data: Buffer | IO[bytes], window: int = DEFAULT_WINDOW) -> None:
        self._window = window
        self._cache = b""
        self._cache_start = 0
        self.bytes_read = 0
        if isinstance(data, (bytes, bytearray, memoryview, mmap.mmap)):
            self._buffer: Buffer | None = data
            self._file: IO[bytes] | None = None
            self.size = len(data)
        else:
            self._buffer = None
            self._file = data
            self.size = data.seek(0, os.SEEK_END)

    def read(self, start: int, end: int) -> bytes:
        """The bytes ``[start, end)``, which the caller has checked lie
        within :attr:`size`.

        Raises:
            Malformed: A file object returned fewer bytes than its size
                promised (it changed while read).
        """
        if self._buffer is not None:
            return bytes(self._buffer[start:end])
        cached = start - self._cache_start
        if 0 <= cached and end - self._cache_start <= len(self._cache):
            return self._cache[cached : cached + end - start]
        if end - start >= self._window:
            return self._read_file(start, end)
        self._cache = self._read_file(start, min(self.size, start + self._window))
        self._cache_start = start
        return self._cache[: end - start]

    def _read_file(self, start: int, end: int) -> bytes:
        if self._file is None:  # pragma: no cover - read() checks first
            raise Malformed("no file to read")
        self._file.seek(start)
        data = self._file.read(end - start)
        self.bytes_read += len(data)
        if len(data) != end - start:
            raise Malformed(f"truncated at offset {start + len(data)}")
        return data


def varint(source: WireSource, pos: int, end: int) -> tuple[int, int]:
    """The varint at *pos* within ``[pos, end)``, and the position after it.

    Raises:
        Malformed: Longer than 10 bytes, over 64 bits, or cut short by
            *end*.
    """
    chunk = source.read(pos, min(end, pos + _VARINT_BYTES))
    result = 0
    for index, byte in enumerate(chunk):
        result |= (byte & 0x7F) << (7 * index)
        if byte < 0x80:
            if index == _VARINT_BYTES - 1 and byte > 1:
                raise Malformed(f"varint at offset {pos} overflows 64 bits")
            return result, pos + index + 1
    if len(chunk) == _VARINT_BYTES:
        raise Malformed(f"varint at offset {pos} is longer than 10 bytes")
    raise Malformed(f"varint at offset {pos} runs past its message")


def _field_at(source: WireSource, pos: int, end: int) -> Field:
    """The field whose key is at *pos*, within ``[pos, end)``."""
    key, pos = varint(source, pos, end)
    number, wire_type = key >> 3, key & 7
    if number == 0 or number > LARGEST_FIELD_NUMBER:
        raise Malformed(f"field number {number} is not a protobuf field number")
    if wire_type == VARINT:
        value, after = varint(source, pos, end)
        return Field(number, wire_type, value, pos, after)
    if wire_type == LENGTH_DELIMITED:
        length, start = varint(source, pos, end)
        if length > end - start:
            raise Malformed(
                f"field {number} declares {length} bytes, past the end of its message"
            )
        return Field(number, wire_type, length, start, start + length)
    size = _FIXED_SIZES.get(wire_type)
    if size is None:
        raise Malformed(f"field {number} has wire type {wire_type}, not read")
    if size > end - pos:
        raise Malformed(f"field {number} runs past the end of its message")
    value = int.from_bytes(source.read(pos, pos + size), "little")
    return Field(number, wire_type, value, pos, pos + size)


def fields(source: WireSource, start: int, end: int, budget: Budget) -> Iterator[Field]:
    """The fields of the message region ``[start, end)``, in file order,
    each charged one unit of *budget*. Payloads are not read.

    Raises:
        Malformed: A field as the module docstring lists, or a region
            outside the source.
        LimitExceeded: *budget* is spent.
    """
    if not 0 <= start <= end <= source.size:
        raise Malformed(f"message region {start}-{end} is outside the file")
    pos = start
    while pos < end:
        budget.spend()
        field = _field_at(source, pos, end)
        yield field
        pos = field.end


def payload(source: WireSource, field: Field, most: int, bound: str) -> bytes:
    """The payload of length-delimited *field*, at most *most* bytes.

    Raises:
        LimitExceeded: Longer than *most* (carrying *bound*).
    """
    if field.value > most:
        raise LimitExceeded(f"field {field.number} of {field.value} bytes", bound)
    return source.read(field.start, field.end)


def text(source: WireSource, field: Field, most: int, bound: str) -> str:
    """The UTF-8 string of length-delimited *field*, at most *most* bytes.

    Raises:
        LimitExceeded: Longer than *most* (carrying *bound*).
        Malformed: Not UTF-8, as protobuf requires of a ``string``.
    """
    data = payload(source, field, most, bound)
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Malformed(f"field {field.number} is not UTF-8") from exc


def packed_varints(
    source: WireSource, field: Field, budget: Budget, most: int, bound: str
) -> list[int]:
    """The elements of repeated varint *field*: packed (length-delimited),
    or one unpacked element (a varint field), which protobuf also accepts.
    Each element costs one unit of *budget*.

    Raises:
        LimitExceeded: More than *most* elements (carrying *bound*), or
            *budget* is spent.
        Malformed: An element as :func:`varint` refuses it.
    """
    if field.wire_type == VARINT:
        if most < 1:
            raise LimitExceeded(f"more than {most} elements", bound)
        return [field.value]
    values: list[int] = []
    pos = field.start
    while pos < field.end:
        if len(values) >= most:
            raise LimitExceeded(f"more than {most} elements", bound)
        budget.spend()
        value, pos = varint(source, pos, field.end)
        values.append(value)
    return values


def map_entry(
    source: WireSource, field: Field, budget: Budget
) -> tuple[Field | None, Field | None]:
    """The key (field 1) and value (field 2) of map entry *field*, each the
    last one seen, ``None`` when absent (the type's default)."""
    key: Field | None = None
    value: Field | None = None
    for inner in fields(source, field.start, field.end, budget):
        if inner.number == _MAP_KEY:
            key = inner
        elif inner.number == _MAP_VALUE:
            value = inner
    return key, value


def as_signed(value: int, bits: int) -> int:
    """*value*, a varint, as the two's complement ``int32`` or ``int64``
    (*bits*) protobuf reads it: truncated to *bits*, then signed."""
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


def zigzag(value: int) -> int:
    """*value*, a ``sint32``/``sint64`` varint, decoded from zig-zag."""
    return (value >> 1) ^ -(value & 1)
