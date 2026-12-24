# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The element count and data type of a Core ML ``ValueType``'s tensor.

A ``TensorType`` lists its dimensions, each a constant size or unknown, and
may state its ``rank``; an unknown dimension, or a rank other than the
dimensions listed, is a tensor of no known size. At most
:attr:`Limits.max_coreml_shape_rank` dimensions are read.

See also: :mod:`pitloom.extract.ai_model.formats.coreml_program` (the
caller).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from . import coreml_tables as t
from ._errors import LimitExceeded
from .protobuf_wire import LENGTH_DELIMITED, VARINT, as_signed

if TYPE_CHECKING:
    from collections.abc import Iterator

    from .coreml_features import Reader
    from .protobuf_wire import Field, Message

__all__ = ["Tensor", "tensor_of"]


class Tensor(NamedTuple):
    """A tensor type.

    Attributes:
        elements: Its element count; ``None`` for no known size.
        data_type: Its MIL ``DataType``; 0 (``UNUSED_TYPE``) for none.
    """

    elements: int | None
    data_type: int


def _delimited(reader: Reader, message: Message) -> Iterator[Field]:
    """The length-delimited fields of *message*."""
    for field in reader.fields(message):
        if field.wire_type == LENGTH_DELIMITED:
            yield field


def _product(dims: list[int | None]) -> int | None:
    """The element count of a tensor of *dims*; ``None`` when a dimension
    is unknown."""
    total = 1
    for dim in dims:
        if dim is None:
            return None
        total *= dim
    return total


def tensor_of(reader: Reader, message: Message) -> Tensor | None:
    """The tensor type the ``ValueType`` *message* holds; ``None`` for
    another type or none."""
    member = reader.oneof()
    for field in _delimited(reader, message):
        if field.number in t.VALUE_TYPE_MEMBERS:
            member.add(field)
    if member.number != t.VALUE_TYPE_TENSOR or member.message is None:
        return None
    dims: list[int | None] = []
    rank = data_type = 0
    for field in reader.fields(member.message):
        if field.number == t.TENSOR_RANK and field.wire_type == VARINT:
            rank = as_signed(field.value, 64)
        elif field.number == t.TENSOR_DATA_TYPE and field.wire_type == VARINT:
            data_type = field.value
        elif (
            field.number == t.TENSOR_DIMENSIONS and field.wire_type == LENGTH_DELIMITED
        ):
            if len(dims) >= reader.limits.max_coreml_shape_rank:
                raise LimitExceeded(
                    f"a tensor of over {reader.limits.max_coreml_shape_rank}"
                    " dimensions",
                    "max_coreml_shape_rank",
                )
            dims.append(_dimension(reader, field.message))
    if rank and rank != len(dims):
        return Tensor(None, data_type)
    return Tensor(_product(dims), data_type)


def _dimension(reader: Reader, message: Message) -> int | None:
    """A ``Dimension``'s constant size; ``None`` when unknown."""
    member = reader.oneof()
    for field in _delimited(reader, message):
        if field.number in (t.DIMENSION_CONSTANT, t.DIMENSION_UNKNOWN):
            member.add(field)
    if member.number != t.DIMENSION_CONSTANT or member.message is None:
        return None
    size = 0
    for field in reader.fields(member.message):
        if field.number == t.CONSTANT_DIMENSION_SIZE and field.wire_type == VARINT:
            size = field.value
    return size
