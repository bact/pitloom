# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How many objects a parse of an ONNX file makes, counted without one.

A protobuf parser makes an object of each message and of each string or byte
string. :func:`count_onnx` walks the wire format and counts both. It makes none
of a plain number, so numbers are passed over, a run of them at a time: a tree
ensemble holds millions.

See also: :mod:`pitloom.extract.ai_model.formats.protobuf_wire` (a reader of
the values of a small file; this one only counts, 0.17 s for 494,000 fields).
"""

from __future__ import annotations

import re
from functools import cache
from typing import TYPE_CHECKING, Final, NamedTuple

from ._errors import LimitExceeded, Malformed
from ._limits import Limits

if TYPE_CHECKING:
    import mmap

__all__ = ["MESSAGE_FIELDS", "OnnxCount", "count_onnx"]

_STRINGS: Final = "StringStringEntryProto"
#: The fields of ``onnx.proto`` that hold a message: message -> field number
#: -> the message it holds. One that holds none is left out.
MESSAGE_FIELDS: Final[dict[str, dict[int, str]]] = {
    "ModelProto": {
        7: "GraphProto",
        8: "OperatorSetIdProto",
        14: _STRINGS,
        20: "TrainingInfoProto",
        25: "FunctionProto",
        26: "DeviceConfigurationProto",
    },
    "GraphProto": {
        1: "NodeProto",
        5: "TensorProto",
        11: "ValueInfoProto",
        12: "ValueInfoProto",
        13: "ValueInfoProto",
        14: "TensorAnnotation",
        15: "SparseTensorProto",
        16: _STRINGS,
    },
    "NodeProto": {
        5: "AttributeProto",
        9: _STRINGS,
        10: "NodeDeviceConfigurationProto",
    },
    "AttributeProto": {
        5: "TensorProto",
        6: "GraphProto",
        10: "TensorProto",
        11: "GraphProto",
        14: "TypeProto",
        15: "TypeProto",
        22: "SparseTensorProto",
        23: "SparseTensorProto",
    },
    "TensorProto": {3: "TensorProto.Segment", 13: _STRINGS, 16: _STRINGS},
    "SparseTensorProto": {1: "TensorProto", 2: "TensorProto"},
    "TypeProto": {
        1: "TypeProto.Tensor",
        4: "TypeProto.Sequence",
        5: "TypeProto.Map",
        7: "TypeProto.Opaque",
        8: "TypeProto.SparseTensor",
        9: "TypeProto.Optional",
    },
    "TypeProto.Tensor": {2: "TensorShapeProto"},
    "TypeProto.SparseTensor": {2: "TensorShapeProto"},
    "TypeProto.Sequence": {1: "TypeProto"},
    "TypeProto.Map": {2: "TypeProto"},
    "TypeProto.Optional": {1: "TypeProto"},
    "TensorShapeProto": {1: "TensorShapeProto.Dimension"},
    "NodeDeviceConfigurationProto": {2: "ShardingSpecProto"},
    "ShardingSpecProto": {3: "IntIntListEntryProto", 4: "ShardedDimProto"},
    "ShardedDimProto": {2: "SimpleShardedDimProto"},
    "ValueInfoProto": {2: "TypeProto", 4: _STRINGS},
    "TensorAnnotation": {2: _STRINGS},
    "TrainingInfoProto": {
        1: "GraphProto",
        2: "GraphProto",
        3: _STRINGS,
        4: _STRINGS,
    },
    "FunctionProto": {
        7: "NodeProto",
        9: "OperatorSetIdProto",
        11: "AttributeProto",
        12: "ValueInfoProto",
        14: _STRINGS,
    },
}

_NUMBER: Final = rb"[\x80-\xff]{0,9}[\x00-\x7f]"  # a varint


def _keys(kind: int) -> bytes:
    """The key of a field of *kind*: one byte, or the first of several (a field
    number over 15, or a key written longer than it is) and the rest."""
    firsts = [bytes([first]) for first in range(kind, 0x100, 8)]
    short, long = map(b"".join, (firsts[1:16], firsts[16:]))
    more = rb"[\x80-\xff]{0,8}[\x00-\x7f]"  # ten bytes at most, as of any varint
    return rb"(?:[%b]|[%b]%b)" % (re.escape(short), re.escape(long), more)


_VARINTS: Final = _keys(0) + _NUMBER
_EIGHTS: Final = _keys(1) + b"." * 8
_FOURS: Final = _keys(5) + b"." * 4
#: A run of fields that hold a number, by the kind of the first: a varint, 8
#: bytes, 4 bytes; the others may follow. Eight varints at a time is the faster
#: way, and the count is bound because a match keeps a record of each turn.
_NUMBERS: Final = {
    kind: re.compile(pattern, re.DOTALL)
    for kind, pattern in {
        0: rb"(?:%b){1,200}|(?:%b|%b|%b){1,100}"
        % (_VARINTS * 8, _VARINTS, _EIGHTS, _FOURS),
        1: rb"(?:%b|%b|%b){1,1000}" % (_EIGHTS, _FOURS, _VARINTS),
        5: rb"(?:%b|%b|%b){1,1000}" % (_FOURS, _EIGHTS, _VARINTS),
    }.items()
}
#: What stands for the start of a group in place of a field's key or number.
_GROUP: Final = -1
#: The strings passed over in one step, and the longest of them.
_MANY: Final = 1000
_SHORT: Final = 16
_VARINT: Final = re.compile(rb"[\x80-\xff]{0,9}[\x00-\x7f]")


class OnnxCount(NamedTuple):
    """What a parse of the file makes: *messages*, the whole included, and each
    group, which a parser keeps as bytes and no ONNX message has; and
    *strings*, each field of a length that holds no message."""

    messages: int
    strings: int


@cache
def _many_strings(held: tuple[int, ...]) -> re.Pattern[bytes]:
    """:data:`_MANY` short strings in a row, in a message whose fields *held* are
    messages."""
    keys = b"".join(
        re.escape(bytes([n << 3 | 2])) for n in range(1, 16) if n not in held
    )
    texts = b"|".join(re.escape(bytes([n])) + b"." * n for n in range(_SHORT))
    return re.compile(rb"(?:[%b](?:%b)){%d}" % (keys, texts, _MANY), re.DOTALL)


def _long_varint(data: bytes | mmap.mmap, pos: int, end: int) -> tuple[int, int]:
    """The varint at *pos* within ``[pos, end)``, and the position after it."""
    found = _VARINT.match(data, pos, end)
    if found is None:
        raise Malformed(f"no varint at offset {pos}")
    value = 0
    for index, byte in enumerate(found[0]):
        value |= (byte & 0x7F) << (7 * index)
    return value, found.end()


def _length(data: bytes | mmap.mmap, pos: int, end: int) -> tuple[int, int]:
    """The length at *pos* of a field within ``[pos, end)``, and where the field
    starts."""
    if pos < end and data[pos] < 0x80:
        length, pos = data[pos], pos + 1
    else:
        length, pos = _long_varint(data, pos, end)
    if length > end - pos:
        raise Malformed(f"a field of {length} bytes runs past its message")
    return length, pos


def _past_number_or_group(
    data: bytes | mmap.mmap, pos: int, end: int, groups: int
) -> tuple[int, int, int]:
    """``(key, position, groups)`` past the numbers, or the start or end of a
    group, at *pos*; the key is 0 unless it is that of a field with a length, or
    :data:`_GROUP`."""
    numbers = _NUMBERS.get(data[pos] & 7)
    run = numbers.match(data, pos, end) if numbers else None
    if run is not None:
        return 0, run.end(), groups
    key, pos = _long_varint(data, pos, end)
    kind = key & 7
    if kind == 2:
        return key, pos, groups
    if kind in (3, 4):
        groups += 1 if kind == 3 else -1
        if groups < 0:
            raise Malformed(f"a group ends that none began, at offset {pos}")
        return _GROUP if kind == 3 else 0, pos, groups
    if kind == 0:
        pos = _long_varint(data, pos, end)[1]
    else:
        pos += {1: 8, 5: 4}.get(kind, end + 1)
        if pos > end:
            raise Malformed("a field runs past its message, or is of no kind")
    return 0, pos, groups


def _next_field(
    data: bytes | mmap.mmap, pos: int, end: int, groups: int
) -> tuple[int, int, int, int]:
    """``(number, start, end, groups)`` of the next field with a length in the
    message that *end* ends, *groups* of its groups open; number 0 for none, and
    :data:`_GROUP` for the start of a group."""
    while pos < end:
        key = data[pos]
        if key & 7 == 2 and key < 0x80:
            pos += 1
        else:
            key, pos, groups = _past_number_or_group(data, pos, end, groups)
            if not key:
                continue
            if key == _GROUP:
                return key, pos, pos, groups
        length, pos = _length(data, pos, end)
        return key >> 3, pos, pos + length, groups
    if groups:
        raise Malformed(f"a group is open at offset {pos}")
    return 0, pos, pos, 0


def _past_strings(
    data: bytes | mmap.mmap, pos: int, end: int, within: dict[int, str]
) -> tuple[int, int, int]:
    """The position past :data:`_MANY` strings at *pos*, their number, and how
    many more to walk before the next look; *pos* and 0 for fewer."""
    run = _many_strings(tuple(within)).match(data, pos, end)
    return (pos, 0, _MANY) if run is None else (run.end(), _MANY, 0)


def _one_more(messages: int, limits: Limits) -> int:
    """One more than *messages*, when *limits* allows it."""
    if messages >= limits.max_onnx_messages:
        raise LimitExceeded("too many messages", "max_onnx_messages")
    return messages + 1


def count_onnx(data: bytes | mmap.mmap, limits: Limits) -> OnnxCount:
    """Count what a parse of the ONNX file *data* makes, in file order, as a
    parser makes them.

    Raises:
        LimitExceeded: More than ``max_onnx_messages`` or ``max_onnx_strings``.
        Malformed: Not the wire format; a parser stops there too.
    """
    messages, strings, next_look = 1, 0, 0
    none: dict[int, str] = {}
    # The messages that the one being walked is in: where each ends, its fields.
    outer: list[tuple[int, dict[int, str]]] = []
    pos, end, within = 0, len(data), MESSAGE_FIELDS["ModelProto"]
    groups = 0  # open ones, in this message: a parser keeps them as bytes
    while True:
        number, start, pos, groups = _next_field(data, pos, end, groups)
        if number == 0 and not outer:
            return OnnxCount(messages, strings)
        if number == 0:
            end, within = outer.pop()
            continue
        held = None if groups else within.get(number)
        if held is None and number != _GROUP:
            strings += 1
            if strings >= next_look:
                # Not at each: a look that finds too few costs as much as they do.
                pos, found, wait = _past_strings(data, pos, end, within)
                strings += found
                next_look = strings + wait
            if strings > limits.max_onnx_strings:
                raise LimitExceeded("too many strings", "max_onnx_strings")
            continue
        messages = _one_more(messages, limits)
        if held is not None:
            outer.append((end, within))
            pos, end, within = start, pos, MESSAGE_FIELDS.get(held, none)
