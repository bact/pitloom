# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: CC0-1.0
"""Build Core ML ``.mlmodel`` files for the tests: the protobuf wire
encoding written out from its rules (no protobuf runtime, so a test states
the bytes it means), small Core ML messages built from it, and a model
with the fields the reader maps (:func:`rich`). No real Core ML file is
vendored for the reader: the tests build what they read.

Field numbers are those of coremltools 9.0, written out here on purpose:
a test of the reader's tables must not take its numbers from them. Run
from the repository root to write the fixture:

    python tests/fixtures/coreml_build.py tests/fixtures/aimodels/coreml --fixture

The fixture ``tests/fixtures/aimodels/coreml/rich.mlmodel`` is
:func:`rich`'s file.

See also: ``tests/fixtures/aimodels/details/coreml.md``.
"""

from __future__ import annotations

import sys
from collections.abc import Iterable
from pathlib import Path

#: The ``userDefined`` key coremltools writes its version under.
COREMLTOOLS_VERSION_KEY = "com.github.apple.coremltools.version"


def varint(value: int) -> bytes:
    """*value* as a varint; a negative one as its 64-bit two's complement
    (ten bytes), as protobuf writes an ``int32``/``int64``."""
    value &= (1 << 64) - 1
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if not value:
            out.append(byte)
            return bytes(out)
        out.append(byte | 0x80)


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


def multi_array(shape: Iterable[int], data_type: int = 65568) -> bytes:
    """A ``FeatureType`` holding an ``ArrayFeatureType`` (``FLOAT32``)."""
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


def blob_value(value_type: bytes, file_name: str | bytes, offset: int) -> bytes:
    """A MIL ``Value`` of *value_type* stored in a blob file."""
    return lfield(2, value_type) + lfield(5, lfield(1, file_name) + vfield(2, offset))


def immediate_value(value_type: bytes, data: bytes = b"") -> bytes:
    """A MIL ``Value`` of *value_type* stored in the model file, *data* its
    ``TensorValue`` (empty: the reader counts by the type)."""
    return lfield(2, value_type) + lfield(3, lfield(1, data))


def op(op_type: str, *parts: bytes) -> bytes:
    """A ``Block.operations`` entry: an ``Operation`` of *op_type* and
    *parts* (its other fields, written as given)."""
    return lfield(3, lfield(1, op_type) + b"".join(parts))


def attribute(name: str, value: bytes) -> bytes:
    """An ``Operation.attributes`` entry (field 5)."""
    return entry(5, name, value)


def const(
    value_type: bytes,
    *,
    blob: tuple[str | bytes, int] | None = None,
    name: str | None = None,
    data: bytes = b"",
) -> bytes:
    """A ``const`` operation whose ``val`` is *value_type*, stored in a
    blob (*blob*: file name, offset) or, as *data*, in the model file; its
    output named *name* (none when ``None``)."""
    if blob is None:
        value = immediate_value(value_type, data)
    else:
        value = blob_value(value_type, *blob)
    outputs = b"" if name is None else output(name, value_type)
    return op("const", outputs, attribute("val", value))


def output(name: str, value_type: bytes) -> bytes:
    """An ``Operation.outputs`` entry (field 3), a ``NamedValueType``."""
    return lfield(3, lfield(1, name) + lfield(2, value_type))


def named_input(parameter: str, *names: str) -> bytes:
    """An ``Operation.inputs`` entry (field 2): *parameter* bound to the
    values *names*."""
    return entry(2, parameter, b"".join(lfield(1, lfield(1, n)) for n in names))


def nested(op_type: str, *blocks: bytes) -> bytes:
    """An operation of *op_type* holding *blocks* (``Operation.blocks``)."""
    return op(op_type, *(lfield(4, block) for block in blocks))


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


def rich() -> bytes:
    """An ML Program with every field the reader maps: specification
    version 7, an input and an output, the four ``Metadata`` strings and
    two ``userDefined`` entries, and a linear layer of a weight in a blob
    (``[2, 4]``) and a bias in the model file (``[2]``): 10 parameters."""
    weights = "@model_path/weights/weight.bin"
    return model(
        description(
            lfield(1, feature("x", multi_array([1, 4]), "features")),
            lfield(10, feature("y", multi_array([1, 2]))),
            metadata(
                lfield(1, "A linear layer"),
                lfield(2, "1.0.0"),
                lfield(3, "Example Lab"),
                lfield(4, "Apache-2.0"),
                entry(100, COREMLTOOLS_VERSION_KEY, "9.0"),
                entry(100, "com.github.apple.coremltools.source", "torch==2.5.0"),
            ),
        ),
        ml_program(
            const(tensor_type(2, 4), blob=(weights, 64)),
            const(tensor_type(2)),
            op("linear"),
        ),
        spec=7,
    )


def main(argv: list[str]) -> int:
    """Write :func:`rich` as ``rich.mlmodel`` into the directory
    ``argv[0]`` (with ``--fixture``)."""
    if len(argv) != 2 or argv[1] != "--fixture":
        print("usage: coreml_build.py OUT_DIR --fixture", file=sys.stderr)
        return 2
    (Path(argv[0]) / "rich.mlmodel").write_bytes(rich())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
