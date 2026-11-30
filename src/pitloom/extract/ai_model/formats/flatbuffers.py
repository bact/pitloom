# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A bounded, read-only view of a FlatBuffer: tables, their fields by id,
scalars, strings and vectors, nothing else.

A FlatBuffer (``flatbuffers.dev``, "Internals") is little-endian. Its root
is a ``uoffset`` (u32) at the start of the buffer, its optional file
identifier the 4 bytes after it. A table opens with an ``soffset`` (i32)
to its vtable, at ``table - soffset``, before or after the table. A vtable
is a u16 size in bytes (these 4 included), a u16 table size, and one u16
per field id: the field's offset in the table, or 0 for a field the writer
left out; a field id past the vtable's end is left out too. A field left
out has the schema's default. A field holding a table, a vector or a string
is a ``uoffset`` from the field's own position, forward. A vector is a u32
count then its elements, a vector of tables one ``uoffset`` per element,
from that element's position. A string is a u32 byte count, its UTF-8
bytes and a NUL that the count leaves out.

Every position and length is checked against the view's end before it is
read; scalars are read with :mod:`struct` at any alignment (writers do not
always honour ``force_align``); and every byte read is charged to a
:class:`Budget`, so that a file whose offsets all lead to one large table
costs bounded work (one table may be reached from any number of offsets).
Nothing recurses: a caller walks the tables it knows, by their schema.

A string that is not UTF-8 or has no NUL, an offset to itself or past the
end, a vtable whose size is odd or under 4, and anything that runs past the
end raise :class:`~pitloom.extract.ai_model.formats.Malformed`; a count that
cannot fit in the view raises :class:`DeclaredBeyondFile`, one that fits
but is over its bound, or a spent budget,
:class:`~pitloom.extract.ai_model.formats.LimitExceeded`.

See also: :mod:`pitloom.extract.ai_model.formats.tflite` (the one schema
read through it).
"""

from __future__ import annotations

import struct
from typing import TYPE_CHECKING, NamedTuple

from ._errors import LimitExceeded, Malformed

if TYPE_CHECKING:
    import mmap

    Buffer = bytes | bytearray | memoryview | mmap.mmap

U8 = struct.Struct("<B")
I8 = struct.Struct("<b")
U16 = struct.Struct("<H")
I32 = struct.Struct("<i")
U32 = struct.Struct("<I")
U64 = struct.Struct("<Q")

#: Bytes of a ``uoffset``, a vector count, a string length.
_WORD = 4
#: Bytes of a vtable's own two u16 (its size and the table's).
_VTABLE_HEAD = 4
#: The field ids whose slots a table read takes from its vtable: a reader
#: asks for no field id past these (the TensorFlow Lite reader's highest is
#: 10). A longer vtable is checked to lie in the view, never read whole.
KNOWN_FIELDS = 16
#: What opening a table costs beyond the bytes it reads, so that a walk of
#: many empty tables is bounded by their number too (the FlatBuffers
#: verifier bounds its table count for the same reason).
TABLE_COST = 16
_SLOTS = tuple(struct.Struct(f"<{n}H") for n in range(KNOWN_FIELDS + 1))


class DeclaredBeyondFile(Malformed):
    """A vector declares more elements than the view can hold.

    Attributes:
        count: The declared element count.
    """

    def __init__(self, count: int) -> None:
        super().__init__(f"vector of {count} elements runs past the end")
        self.count = count


# pylint: disable-next=too-few-public-methods
class Budget:
    """The bytes one read may look at, all together.

    Attributes:
        limit: The most bytes.
        bound: The :class:`~pitloom.extract.ai_model.formats.Limits` field
            the limit comes from, named by the error.
        spent: The bytes looked at so far.
    """

    __slots__ = ("bound", "limit", "spent")

    def __init__(self, limit: int, bound: str) -> None:
        self.limit = limit
        self.bound = bound
        self.spent = 0

    def charge(self, size: int) -> None:
        """Count *size* bytes looked at.

        Raises:
            LimitExceeded: The budget is spent.
        """
        self.spent += size
        if self.spent > self.limit:
            raise LimitExceeded(f"read more than {self.limit} bytes", self.bound)


class Vector(NamedTuple):
    """A vector found in the buffer: its first element's position and its
    element count."""

    start: int
    length: int


class FlatBuffer:
    """The FlatBuffer in ``data[lo:hi]``, read under *budget*.

    Positions are absolute in *data*: a FlatBuffer is position-independent,
    so a FlatBuffer nested in a byte vector of another is viewed in the same
    data with its own ``lo`` and ``hi``.
    """

    __slots__ = ("budget", "data", "hi", "lo")

    def __init__(
        self, data: Buffer, budget: Budget, lo: int = 0, hi: int | None = None
    ) -> None:
        self.data = data
        self.budget = budget
        self.lo = lo
        self.hi = len(data) if hi is None else hi

    def need(self, pos: int, size: int) -> None:
        """Refuse *size* bytes at *pos* unless they lie inside the view.

        Raises:
            Malformed: They do not.
        """
        if pos < self.lo or size < 0 or pos > self.hi - size:
            raise Malformed(f"{size} bytes at offset {pos} run past the end")

    def read(self, kind: struct.Struct, pos: int) -> int:
        """The scalar of *kind* at *pos*, charged. The one hot path: the
        bound check and the charge are written out, not called."""
        size = kind.size
        if pos < self.lo or pos > self.hi - size:
            raise Malformed(f"{size} bytes at offset {pos} run past the end")
        budget = self.budget
        budget.spent += size
        if budget.spent > budget.limit:
            budget.charge(0)  # raises
        value: int = kind.unpack_from(self.data, pos)[0]
        return value

    def raw(self, pos: int, size: int) -> bytes:
        """The *size* bytes at *pos*, charged."""
        self.need(pos, size)
        self.budget.charge(size)
        return bytes(self.data[pos : pos + size])

    def follow(self, pos: int) -> int:
        """Where the ``uoffset`` at *pos* leads.

        Raises:
            Malformed: To itself (an offset of 0), or past the end.
        """
        target = pos + self.read(U32, pos)
        if target == pos:
            raise Malformed(f"offset at {pos} leads to itself")
        if target >= self.hi:
            raise Malformed(f"offset at {pos} leads past the end")
        return target

    def root(self, identifier: bytes) -> Table:
        """The root table, the file identifier checked.

        Raises:
            Malformed: The buffer is too short for a root and an identifier,
                or its identifier is not *identifier*.
        """
        self.need(self.lo, 2 * _WORD)
        if self.raw(self.lo + _WORD, _WORD) != identifier:
            raise Malformed(f"file identifier is not {identifier.decode('ascii')}")
        return self.table(self.follow(self.lo))

    def table(self, pos: int) -> Table:
        """The table at *pos*, its vtable checked whole; the slots of the
        first :data:`KNOWN_FIELDS` field ids read at once.

        Raises:
            Malformed: Its vtable lies outside the view, or its size is odd
                or under 4.
        """
        vtable = pos - self.read(I32, pos)
        size = self.read(U16, vtable)
        if size < _VTABLE_HEAD or size % 2:
            raise Malformed(f"vtable of the table at {pos} has size {size}")
        self.need(vtable, size)
        count = min((size - _VTABLE_HEAD) // 2, KNOWN_FIELDS)
        self.budget.charge(TABLE_COST + 2 * count)
        return Table(self, pos, _SLOTS[count].unpack_from(self.data, vtable + 4))

    def vector_at(self, pos: int, item: int, most: int, bound: str) -> Vector:
        """The vector at *pos*, of elements of *item* bytes, at most *most*.

        Raises:
            DeclaredBeyondFile: Its elements cannot fit in the view.
            LimitExceeded: More than *most* (the bound *bound*).
        """
        length = self.read(U32, pos)
        start = pos + _WORD
        if length * item > self.hi - start:
            raise DeclaredBeyondFile(length)
        if length > most:
            raise LimitExceeded(f"vector of {length} elements, over {most}", bound)
        return Vector(start, length)

    def string_at(self, pos: int, most: int, bound: str) -> str:
        """The string at *pos*, of at most *most* UTF-8 bytes.

        Raises:
            Malformed: It runs past the end, has no NUL or is not UTF-8.
            LimitExceeded: Longer than *most* bytes (the bound *bound*).
        """
        length = self.read(U32, pos)
        start = pos + _WORD
        if length >= self.hi - start:  # its bytes and the NUL
            raise Malformed(f"string at {pos} runs past the end")
        if length > most:
            raise LimitExceeded(f"string of {length} bytes, over {most}", bound)
        data = self.raw(start, length + 1)
        if data[-1]:
            raise Malformed(f"string at {pos} is not NUL-terminated")
        try:
            return data[:-1].decode("utf-8")
        except UnicodeDecodeError:
            raise Malformed(f"string at {pos} is not UTF-8") from None

    def scalars(self, vector: Vector, kind: struct.Struct) -> tuple[int, ...]:
        """Every element of *vector*, a vector of scalars of *kind*."""
        size = kind.size * vector.length
        self.need(vector.start, size)
        self.budget.charge(size)
        return struct.unpack_from(
            f"<{vector.length}{kind.format[-1]}", self.data, vector.start
        )

    def table_in(self, vector: Vector, index: int) -> Table:
        """The table element *index* of *vector*, a vector of tables."""
        return self.table(self.follow(vector.start + _WORD * index))


class Table:
    """A table of a :class:`FlatBuffer`: its position and the offsets its
    vtable gives the first :data:`KNOWN_FIELDS` field ids."""

    __slots__ = ("fb", "pos", "slots")

    def __init__(self, fb: FlatBuffer, pos: int, slots: tuple[int, ...]) -> None:
        self.fb = fb
        self.pos = pos
        self.slots = slots

    def slot(self, field: int) -> int | None:
        """The position of field id *field* (under :data:`KNOWN_FIELDS`),
        ``None`` when it is left out."""
        slots = self.slots
        offset = slots[field] if field < len(slots) else 0
        return self.pos + offset if offset else None

    def scalar(self, field: int, kind: struct.Struct, default: int = 0) -> int:
        """Scalar field *field* of *kind*, or *default* when left out."""
        pos = self.slot(field)
        return default if pos is None else self.fb.read(kind, pos)

    def string(self, field: int, most: int, bound: str) -> str | None:
        """String field *field* (see :meth:`FlatBuffer.string_at`), or
        ``None`` when left out."""
        pos = self.slot(field)
        if pos is None:
            return None
        return self.fb.string_at(self.fb.follow(pos), most, bound)

    def vector(self, field: int, item: int, most: int, bound: str) -> Vector | None:
        """Vector field *field* (see :meth:`FlatBuffer.vector_at`), or
        ``None`` when left out."""
        pos = self.slot(field)
        if pos is None:
            return None
        return self.fb.vector_at(self.fb.follow(pos), item, most, bound)

    def table(self, field: int) -> Table | None:
        """Table field *field*, or ``None`` when left out."""
        pos = self.slot(field)
        return None if pos is None else self.fb.table(self.fb.follow(pos))
