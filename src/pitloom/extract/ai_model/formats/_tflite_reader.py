# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One read of a TensorFlow Lite model: the view, its bounds, the buffers
and what the tensor walk has found.

See also: :mod:`pitloom.extract.ai_model.formats.tflite` (the walk that
uses it).
"""

from __future__ import annotations

from collections import Counter

from ._errors import LimitExceeded, Malformed
from ._limits import Limits
from .flatbuffers import I32, U32, U64, FlatBuffer, Table, Vector
from .tflite_model import BufferBeyondFile

__all__ = ["Reader", "data_place", "elements"]

_BUFFER_DATA, _BUFFER_OFFSET, _BUFFER_SIZE = 0, 1, 2
_METADATA_BUFFER = 1
#: ``Buffer.offset`` is "only valid if > 1".
_LEAST_OFFSET = 2


class Reader:
    """One read: the view, the bounds, the buffers vector, the most
    entries of a list of tensors built (``listed``) and what the tensor
    walk has found."""

    def __init__(
        self, fb: FlatBuffer, limits: Limits, buffers: Vector, listed: int
    ) -> None:
        self.fb = fb
        self.limits = limits
        self.buffers = buffers
        self.listed = listed
        # Per buffer: 0 not looked at yet, else 1 + whether it holds data
        # (one byte each, whatever the count).
        self.holds = bytearray(buffers.length)
        self.weights: dict[tuple[bool, int], int] = {}
        self.weights_over = False
        self.types: Counter[int] = Counter()

    def vector(self, table: Table, field: int, item: int, bound: str) -> Vector:
        """Vector field *field* of *table*, empty when left out, bounded by
        the :class:`Limits` field *bound*."""
        found = table.vector(field, item, getattr(self.limits, bound), bound)
        return Vector(0, 0) if found is None else found

    def string(self, table: Table, field: int) -> str | None:
        """String field *field* of *table*, bounded."""
        limit = self.limits.max_tflite_string_bytes
        return table.string(field, limit, "max_tflite_string_bytes")

    def ints(self, table: Table, field: int, bound: str) -> tuple[int, ...] | None:
        """``[int]`` field *field* of *table*, ``None`` when left out."""
        found = table.vector(field, 4, getattr(self.limits, bound), bound)
        return None if found is None else self.fb.scalars(found, I32)

    def listed_ints(self, table: Table, field: int, bound: str) -> tuple[int, ...]:
        """The first :attr:`listed` elements of the ``[int]`` field *field*
        of *table*, empty when left out; the rest are never read, its
        whole length still bounded by the :class:`Limits` field *bound*."""
        found = table.vector(field, 4, getattr(self.limits, bound), bound)
        if found is None:
            return ()
        return self.fb.scalars(Vector(found.start, min(found.length, self.listed)), I32)

    def buffer(self, index: int) -> Table:
        """``buffers[index]``.

        Raises:
            Malformed: No such buffer.
        """
        if not 0 <= index < self.buffers.length:
            raise Malformed(f"buffer {index} of {self.buffers.length}")
        return self.fb.table_in(self.buffers, index)

    def entry_place(self, entry: Table) -> tuple[int, int] | None:
        """``(position, size)`` of the data of the buffer the metadata
        *entry* names, ``None`` when it names buffer 0 (no value, whatever
        the buffers: the sentinel) or one that holds none."""
        index = entry.scalar(_METADATA_BUFFER, U32)
        if index == 0:
            return None
        return data_place(self.buffer(index), index, self.fb.hi)

    def entry_bytes(self, entry: Table, most: int) -> bytes | None:
        """The data of the buffer the metadata *entry* names, ``None`` when
        it has none (:meth:`entry_place`).

        Raises:
            LimitExceeded: Over *most* bytes.
        """
        place = self.entry_place(entry)
        if place is None:
            return None
        start, size = place
        if size > most:
            raise LimitExceeded(
                f"buffer of {size} bytes, over {most}", "max_tflite_string_bytes"
            )
        return self.fb.raw(start, size)

    def holds_data(self, index: int) -> bool:
        """Whether ``buffers[index]`` holds data (never buffer 0).

        Raises:
            Malformed: No such buffer.
        """
        if index == 0:
            return False
        if index >= len(self.holds):
            self.buffer(index)  # raises: no such buffer
        known = self.holds[index]
        if not known:
            held = data_place(self.buffer(index), index, self.fb.hi) is not None
            known = 1 + held
            self.holds[index] = known
        return known == 2

    def record_weight(self, key: tuple[bool, int], shape: tuple[int, ...]) -> None:
        """Record the weight *key* (external, buffer), met for the first
        time and with the weights not over their bound, by the element count
        of *shape*; past :attr:`Limits.max_tflite_weights` weights, record
        none and mark the weights over that bound."""
        if len(self.weights) >= self.limits.max_tflite_weights:
            self.weights_over = True
            return
        self.weights[key] = elements(shape)


def elements(shape: tuple[int, ...]) -> int:
    """The element count of a tensor of *shape* (``()``: a scalar, 1); when
    a dimension is negative (no count), the first such dimension, for the
    caller to reject as it rejects a shape. At most 2**(31*rank) (I32
    dimensions, the rank bounded): never unbounded."""
    total = 1
    for dim in shape:
        if dim < 0:
            return dim
        total *= dim
    return total


def data_place(buffer: Table, index: int, end: int) -> tuple[int, int] | None:
    """``(position, size)`` of the data of the buffer table *buffer*
    (``buffers[index]``) in a file of *end* bytes, ``None`` when it holds
    none: a non-empty ``data`` vector, else a valid ``offset`` and a
    non-zero ``size``.

    Raises:
        BufferBeyondFile: Its ``offset`` and ``size`` lead past *end*.
    """
    # No count bound: the bytes are never read, only their place.
    data = buffer.vector(_BUFFER_DATA, 1, end, "max_tflite_read_bytes")
    if data is not None and data.length:
        return data.start, data.length
    offset = buffer.scalar(_BUFFER_OFFSET, U64)
    size = buffer.scalar(_BUFFER_SIZE, U64)
    if offset < _LEAST_OFFSET or not size:
        return None
    if offset > end or size > end - offset:
        raise BufferBeyondFile(index, size)
    return offset, size
