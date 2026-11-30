# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Hand-encoded protobuf for the wire-format and Core ML reader tests: the
encoding written out from its rules, so a test states the bytes it means
(no protobuf runtime), and small Core ML messages built from them.

See also: :mod:`pitloom.extract.ai_model.formats.protobuf_wire`.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

#: Where the Core ML reader's fixtures are until the reader is registered
#: (they then move to ``coreml/``: ``details/coreml-reader.md``).
COREML_FIXTURES = (
    Path(__file__).parents[3]
    / "fixtures"
    / "aimodels"
    / "details"
    / "coreml-reader-files"
)


def varint(value: int) -> bytes:
    """*value* as a varint; a negative one as its 64-bit two's complement
    (ten bytes), as protobuf writes an ``int32``/``int64``."""
    value &= (1 << 64) - 1
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def key(number: int, wire_type: int) -> bytes:
    """A field key."""
    return varint(number << 3 | wire_type)


def vfield(number: int, value: int) -> bytes:
    """A varint field."""
    return key(number, 0) + varint(value)


def lfield(number: int, payload: bytes | str) -> bytes:
    """A length-delimited field."""
    data = payload.encode("utf-8") if isinstance(payload, str) else payload
    return key(number, 2) + varint(len(data)) + data


def fixed32(number: int, value: int) -> bytes:
    """A fixed 32-bit field."""
    return key(number, 5) + value.to_bytes(4, "little")


def fixed64(number: int, value: int) -> bytes:
    """A fixed 64-bit field."""
    return key(number, 1) + value.to_bytes(8, "little")


def packed(number: int, values: Iterable[int]) -> bytes:
    """A packed repeated varint field."""
    return lfield(number, b"".join(varint(v) for v in values))


def entry(number: int, map_key: bytes | str | None, value: bytes | str | None) -> bytes:
    """A map entry of field *number*: key 1, value 2, each left out when
    ``None``."""
    body = b""
    if map_key is not None:
        body += lfield(1, map_key)
    if value is not None:
        body += lfield(2, value)
    return lfield(number, body)


# Core ML (field numbers from coremltools 9.0, written out on purpose: a
# test of the tables must not take its numbers from them).


def multi_array(shape: Iterable[int], data_type: int = 65568) -> bytes:
    """A ``FeatureType`` holding an ``ArrayFeatureType``."""
    return lfield(5, packed(1, shape) + vfield(2, data_type))


def feature(name: str, feature_type: bytes, short_description: str = "") -> bytes:
    """A ``FeatureDescription``."""
    body = lfield(1, name)
    if short_description:
        body += lfield(2, short_description)
    return body + lfield(3, feature_type)


def model(*parts: bytes, spec: int | None = 6) -> bytes:
    """A ``Model``: ``specificationVersion`` *spec* then *parts*."""
    head = b"" if spec is None else vfield(1, spec)
    return head + b"".join(parts)


def description(*parts: bytes) -> bytes:
    """``Model.description`` (field 2) of *parts*."""
    return lfield(2, b"".join(parts))


def metadata(*parts: bytes) -> bytes:
    """``ModelDescription.metadata`` (field 100) of *parts*."""
    return lfield(100, b"".join(parts))


def tensor_type(*dims: int | None, data_type: int = 11) -> bytes:
    """A MIL ``ValueType`` holding a ``TensorType`` of *dims* (``None``: an
    unknown dimension)."""
    body = vfield(1, data_type)
    for dim in dims:
        if dim is None:
            body += lfield(3, lfield(2, b""))
        else:
            body += lfield(3, lfield(1, vfield(1, dim)))
    return lfield(1, body)


def const(value_type: bytes, *, blob: tuple[str | bytes, int] | None = None) -> bytes:
    """A ``const`` ``Operation`` whose ``val`` is *value_type* with a blob
    reference (*blob*: file name, offset) or an immediate value."""
    if blob is None:
        stored = lfield(3, lfield(1, b""))
    else:
        stored = lfield(5, lfield(1, blob[0]) + vfield(2, blob[1]))
    value = lfield(2, value_type) + stored
    return lfield(3, lfield(1, "const") + entry(5, "val", value))


def operation(op_type: str, *blocks: bytes) -> bytes:
    """A ``Block.operations`` entry of type *op_type* holding *blocks*."""
    return lfield(3, lfield(1, op_type) + b"".join(lfield(4, b) for b in blocks))


def function(blocks: dict[str, bytes], opset: str | None = "CoreML5") -> bytes:
    """A MIL ``Function``: ``opset`` (left out when ``None``) and a block
    specialization per entry of *blocks* (name -> the block's operations)."""
    body = b"" if opset is None else lfield(2, opset)
    return body + b"".join(entry(3, name, ops) for name, ops in blocks.items())


def program(functions: dict[str, bytes]) -> bytes:
    """``Model.mlProgram`` (field 502) of *functions* (name -> function)."""
    body = vfield(1, 1) + b"".join(entry(2, name, fn) for name, fn in functions.items())
    return lfield(502, body)


def ml_program(*operations: bytes) -> bytes:
    """An ML Program of one function, ``main``, whose ``CoreML5`` block holds
    *operations*."""
    return program({"main": function({"CoreML5": b"".join(operations)})})
