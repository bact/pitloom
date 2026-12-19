# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A small, bounded reader of the protobuf wire format, with no schema.

:func:`fields` walks the fields of one message and yields each as a
:class:`Field`: its number, its wire type and its value (a varint or a
fixed-size number) or, for a length-delimited field, its length and payload
span. A payload is never read by the walk: the caller decides which spans
to enter (a 482 MB neural-network member costs a step over, not a read).

A message is a :data:`Message`, the tuple of the regions that hold it: one
region, or several when a singular message field occurs more than once and
protobuf merges the occurrences (:class:`Parts`). Rules, as the protobuf
encoding defines them:

- A key is a varint ``(number << 3) | wire_type``. Field number 0, or one
  above ``2**29 - 1``, is :class:`Malformed`.
- Wire types 0 (varint), 1 (fixed 64 bits), 2 (length-delimited) and 5
  (fixed 32 bits) are read. Groups (3 and 4, proto2 only) and the undefined
  types 6 and 7 are :class:`Malformed`.
- A varint is at most 10 bytes, and its tenth byte at most 1 (64 bits).
  Longer, or cut short by its region, is :class:`Malformed`.
- Every length and fixed-size value is checked against its enclosing
  region, so a nested length that lies is caught at its own level.
- A singular field met more than once: a scalar or string keeps its last
  value; a message is the merge of every occurrence, in order (its own
  fields by the same rule; its repeated fields concatenated).
  :class:`Parts` holds the occurrences as regions, at most a bound of
  them; reading them as one message is that merge.
- A oneof keeps its last member; the same member met again merges into it,
  another member replaces it (:class:`Oneof`).
- A map entry is a message of key (field 1) and value (field 2); its
  missing key or value is the type's default. An entry of a key met again
  replaces the earlier one (the caller keeps the last).
- A known field number with an unexpected wire type is an unknown field,
  as protobuf parsers keep it, so a caller skips it.

Every field and every packed element read is charged to a :class:`Budget`
(:class:`LimitExceeded` past it), so the work of a walk is bounded by the
caller, whatever the nesting or repetition in the file.

See also: :mod:`pitloom.extract.ai_model.formats.coreml` (the schema read
through it).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, NamedTuple

from ._errors import LimitExceeded, Malformed

if TYPE_CHECKING:
    import mmap
    from collections.abc import Iterator

    Buffer = bytes | bytearray | memoryview | mmap.mmap

__all__ = [
    "FIXED32",
    "FIXED64",
    "LENGTH_DELIMITED",
    "VARINT",
    "Budget",
    "Field",
    "Message",
    "Oneof",
    "Parts",
    "WireSource",
    "as_signed",
    "fields",
    "packed_varints",
    "varint",
    "whole",
]

VARINT: Final = 0
FIXED64: Final = 1
LENGTH_DELIMITED: Final = 2
FIXED32: Final = 5
#: Largest field number protobuf allows.
LARGEST_FIELD_NUMBER: Final = (1 << 29) - 1
_VARINT_BYTES: Final = 10
_FIXED_SIZES: Final = {FIXED64: 8, FIXED32: 4}

#: A message: the regions ``(start, end)`` that hold it, in file order.
Message = tuple[tuple[int, int], ...]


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

    @property
    def message(self) -> Message:
        """The payload of this length-delimited field as a message of one
        region."""
        return ((self.start, self.end),)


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
    """Random access to the bytes of a protobuf file, a bytes-like buffer
    (``bytes``, ``bytearray``, ``memoryview``, a memory map), never copied
    whole.

    Attributes:
        size: The number of bytes.
    """

    def __init__(self, data: Buffer) -> None:
        self._data = data
        self.size = len(data)

    def read(self, start: int, end: int) -> bytes:
        """The bytes ``[start, end)``, which the caller has checked lie
        within :attr:`size`."""
        return bytes(self._data[start:end])


def whole(source: WireSource) -> Message:
    """The message that is the whole of *source*."""
    return ((0, source.size),)


class Parts:
    """The occurrences of one singular message field, merged in file
    order, at most *most* of them.

    Attributes:
        regions: The payload of each occurrence kept.
    """

    def __init__(self, most: int, bound: str) -> None:
        self._most = most
        self._bound = bound
        self.regions: list[tuple[int, int]] = []

    def add(self, field: Field) -> None:
        """Merge length-delimited *field* in.

        Raises:
            LimitExceeded: More than *most* occurrences (carrying *bound*).
        """
        if len(self.regions) >= self._most:
            raise LimitExceeded(
                f"a message given in more than {self._most} parts", self._bound
            )
        self.regions.append((field.start, field.end))

    @property
    def message(self) -> Message | None:
        """The merged message; ``None`` when the field never occurred."""
        return tuple(self.regions) or None


class Oneof:
    """The member of a oneof whose members are messages: the last one met,
    each occurrence of it since another member was last met merged in
    (:class:`Parts`).

    Attributes:
        number: The member's field number; ``None`` before any.
    """

    def __init__(self, most: int, bound: str) -> None:
        self._most = most
        self._bound = bound
        self.number: int | None = None
        self._parts = Parts(most, bound)

    def add(self, field: Field) -> None:
        """Note member *field* (length-delimited).

        Raises:
            LimitExceeded: As :meth:`Parts.add`.
        """
        if field.number != self.number:
            self.number = field.number
            self._parts = Parts(self._most, self._bound)
        self._parts.add(field)

    @property
    def message(self) -> Message | None:
        """The member's merged message; ``None`` when none was met."""
        return self._parts.message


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


def fields(source: WireSource, message: Message, budget: Budget) -> Iterator[Field]:
    """The fields of *message*, region after region, in file order, each
    charged one unit of *budget*. Payloads are not read.

    Raises:
        Malformed: A field as the module docstring lists, or a region
            outside the source.
        LimitExceeded: *budget* is spent.
    """
    for start, end in message:
        if not 0 <= start <= end <= source.size:
            raise Malformed(f"message region {start}-{end} is outside the file")
        pos = start
        while pos < end:
            budget.spend()
            field = _field_at(source, pos, end)
            yield field
            pos = field.end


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


def as_signed(value: int, bits: int) -> int:
    """*value*, a varint, as the two's complement ``int32`` or ``int64``
    (*bits*) protobuf reads it: truncated to *bits*, then signed."""
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value
