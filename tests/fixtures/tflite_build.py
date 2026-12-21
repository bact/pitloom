# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: CC0-1.0
"""Build TensorFlow Lite files for the tests: a buffer shared by tensors of
two subgraphs, a buffer whose data lies outside the FlatBuffer
(``Buffer.offset``/``size``), a ``TFLITE_METADATA`` FlatBuffer with a name,
an author and a licence, a model with every field the reader reads
(:func:`rich`), and a file whose subgraph offsets all lead to one large
subgraph (the aliasing denial of service). No real TensorFlow Lite file is
vendored: the tests build what they read.

A small forward FlatBuffer writer, standard library only: tables are laid
out before what they point at, so every ``uoffset`` leads forward, and one
node reached from several offsets is written once. Field ids come from the
pinned schema (``pitloom.extract.ai_model.formats.tflite``). Tests import
the builders and write the files they need; run from the repository root
to write every case into a directory:

    python tests/fixtures/tflite_build.py OUT_DIR

The fixture ``tests/fixtures/aimodels/tflite/tiny.tflite`` is
:func:`rich`'s file, written by ``python tests/fixtures/tflite_build.py
tests/fixtures/aimodels/tflite --fixture``.

See also: ``tests/fixtures/aimodels/README.md``.
"""

from __future__ import annotations

import struct
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, cast


class Table:
    """A table: field id to a value (a scalar ``(format, value)``, a
    :class:`Table`, :class:`String`, :class:`Scalars`, :class:`Tables` or
    :class:`Bytes`)."""

    def __init__(self, fields: dict[int, object]) -> None:
        self.fields = fields


class String:
    """A string, its bytes written as given (so a test can write invalid
    UTF-8)."""

    def __init__(self, text: str | bytes) -> None:
        self.data = text.encode("utf-8") if isinstance(text, str) else text


class Scalars:
    """A vector of scalars of one :mod:`struct` format (``"i"``)."""

    def __init__(self, fmt: str, values: Sequence[int]) -> None:
        self.fmt = fmt
        self.values = tuple(values)


class Tables:
    """A vector of tables (the same table may be listed many times)."""

    def __init__(self, tables: Sequence[Table]) -> None:
        self.tables = tuple(tables)


class Bytes:
    """A ``[ubyte]`` vector."""

    def __init__(self, data: bytes) -> None:
        self.data = data


if TYPE_CHECKING:
    _Node = Table | String | Scalars | Tables | Bytes


class _Writer:
    """Lays nodes out in the order they are first met; patches offsets."""

    def __init__(self) -> None:
        self.out = bytearray()
        self.placed: dict[int, int] = {}
        self.queue: list[_Node] = []
        self.patches: list[tuple[int, _Node]] = []

    def align(self, size: int) -> None:
        self.out += bytes(-len(self.out) % size)

    def refer(self, at: int, node: _Node) -> None:
        if id(node) not in self.placed and all(n is not node for n in self.queue):
            self.queue.append(node)
        self.patches.append((at, node))

    def write(self, node: _Node) -> None:
        self.align(4)
        if isinstance(node, Table):
            self._table(node)
            return
        self.placed[id(node)] = len(self.out)
        if isinstance(node, String):
            self.out += struct.pack("<I", len(node.data)) + node.data + b"\0"
        elif isinstance(node, Bytes):
            self.out += struct.pack("<I", len(node.data)) + node.data
        elif isinstance(node, Scalars):
            self.out += struct.pack(
                f"<I{len(node.values)}{node.fmt}", len(node.values), *node.values
            )
        else:
            self.out += struct.pack("<I", len(node.tables))
            for table in node.tables:
                self.refer(len(self.out), table)
                self.out += bytes(4)

    def _table(self, table: Table) -> None:
        inline: list[tuple[int, bytes, _Node | None]] = []
        for field, value in sorted(table.fields.items()):
            if isinstance(value, tuple):
                fmt, number = value
                inline.append((field, struct.pack("<" + fmt, number), None))
            else:
                inline.append((field, bytes(4), cast("_Node", value)))
        top = max((f for f, _, _ in inline), default=-1)
        slots = [0] * (top + 1)
        body = bytearray()
        for field, data, _ in inline:
            body += bytes(-(4 + len(body)) % min(len(data), 4))
            slots[field] = 4 + len(body)
            body += data
        vtable_at = len(self.out)
        self.out += struct.pack(
            f"<HH{len(slots)}H", 4 + 2 * len(slots), 4 + len(body), *slots
        )
        self.align(4)
        pos = len(self.out)
        self.placed[id(table)] = pos
        self.out += struct.pack("<i", pos - vtable_at)  # vtable before table
        self.out += body
        for field, _, child in inline:
            if child is not None:
                self.refer(pos + slots[field], child)

    def finish(self, root: Table, identifier: bytes) -> bytes:
        self.out += bytes(4) + identifier
        self.refer(0, root)
        while self.queue:
            self.write(self.queue.pop(0))
        for at, node in self.patches:
            target = self.placed[id(node)]
            if target <= at:
                raise ValueError("a backward offset")
            struct.pack_into("<I", self.out, at, target - at)
        return bytes(self.out)


def flatbuffer(root: Table, identifier: bytes) -> bytes:
    """The FlatBuffer of *root*, with *identifier* at byte 4."""
    return _Writer().finish(root, identifier)


# TensorFlow Lite schema field ids (schema.fbs, declaration order).
def tensor(
    shape: Sequence[int],
    buffer: int = 0,
    name: str | None = None,
    dtype: int = 0,
    *,
    signature: Sequence[int] | None = None,
    external: int | None = None,
) -> Table:
    """A ``Tensor``: 0 shape, 1 type, 2 buffer, 3 name, 7 shape_signature,
    10 external_buffer."""
    fields: dict[int, object] = {
        0: Scalars("i", shape),
        1: ("b", dtype),
        2: ("I", buffer),
    }
    if name is not None:
        fields[3] = String(name)
    if signature is not None:
        fields[7] = Scalars("i", signature)
    if external is not None:
        fields[10] = ("I", external)
    return Table(fields)


def subgraph(
    tensors: Sequence[Table],
    inputs: Sequence[int] = (),
    outputs: Sequence[int] = (),
    name: str | None = None,
) -> Table:
    """A ``SubGraph``: 0 tensors, 1 inputs, 2 outputs, 3 operators, 4 name."""
    fields: dict[int, object] = {
        0: Tables(tensors),
        1: Scalars("i", inputs),
        2: Scalars("i", outputs),
        3: Tables([]),
    }
    if name is not None:
        fields[4] = String(name)
    return Table(fields)


def buffer(data: bytes = b"", offset: int | None = None, size: int = 0) -> Table:
    """A ``Buffer``: 0 data, 1 offset, 2 size."""
    fields: dict[int, object] = {}
    if data:
        fields[0] = Bytes(data)
    if offset is not None:
        fields[1] = ("Q", offset)
        fields[2] = ("Q", size)
    return Table(fields)


def opcode(
    deprecated: int,
    builtin: int = 0,
    custom: str | None = None,
    version: int | None = None,
) -> Table:
    """An ``OperatorCode``: 0 deprecated_builtin_code, 1 custom_code, 2
    version, 3 builtin_code."""
    fields: dict[int, object] = {0: ("b", deprecated), 3: ("i", builtin)}
    if custom is not None:
        fields[1] = String(custom)
    if version is not None:
        fields[2] = ("i", version)
    return Table(fields)


#: A signature definition to build: key, subgraph, input and output names.
Signature = tuple[str, int, Sequence[str], Sequence[str]]


def _tensor_maps(names: Sequence[str]) -> Tables:
    """``TensorMap`` tables (0 name, 1 tensor_index) of *names*."""
    return Tables([Table({0: String(n), 1: ("I", 0)}) for n in names])


def model(
    subgraphs: Sequence[Table],
    buffers: Sequence[Table] = (),
    *,
    opcodes: Sequence[Table] = (),
    metadata: Sequence[tuple[str, int]] | None = None,
    signatures: Sequence[Signature] | None = None,
    **scalars: str | int,
) -> Table:
    """A ``Model``: 0 version (*scalars* ``version``, default 3), 1
    operator_codes, 2 subgraphs, 3 description (*scalars*
    ``description``), 4 buffers (buffer 0, the sentinel, is added), 6
    metadata (``(name, buffer)`` pairs), 7 signature_defs."""
    fields: dict[int, object] = {
        0: ("I", scalars.get("version", 3)),
        1: Tables(opcodes),
        2: Tables(subgraphs),
        4: Tables([buffer(), *buffers]),
    }
    if "description" in scalars:
        fields[3] = String(str(scalars["description"]))
    if metadata is not None:
        fields[6] = Tables([Table({0: String(n), 1: ("I", b)}) for n, b in metadata])
    if signatures is not None:
        fields[7] = Tables(
            [
                Table(
                    {
                        0: _tensor_maps(ins),
                        1: _tensor_maps(outs),
                        2: String(key),
                        4: ("I", sub),
                    }
                )
                for key, sub, ins, outs in signatures
            ]
        )
    return Table(fields)


def tflite(root: Table) -> bytes:
    """The TensorFlow Lite file of the ``Model`` *root*."""
    return flatbuffer(root, b"TFL3")


def model_metadata(**fields: str) -> bytes:
    """A TFLite Model Metadata FlatBuffer (``M001``): ``ModelMetadata`` 0
    name, 1 description, 2 version, 4 author, 5 license, 7
    min_parser_version."""
    ids = {"name": 0, "description": 1, "version": 2, "author": 4}
    ids |= {"license": 5, "min_parser_version": 7}
    return flatbuffer(
        Table({ids[key]: String(value) for key, value in fields.items()}), b"M001"
    )


def shared_buffers() -> bytes:
    """Two subgraphs sharing buffer 1 (shapes ``[2, 3]``, ``[7]`` and
    ``[8]``: each later one of another element count, so the first is seen
    to win) and buffer 2 (``[4]``): 10 elements once per buffer by the first
    tensor's shape, 25 per tensor."""
    first = subgraph(
        [tensor([2, 3], 1, "w"), tensor([7], 1, "w_flat"), tensor([1, 2], 0, "x")],
        inputs=[2],
        outputs=[2],
        name="decode",
    )
    second = subgraph([tensor([8], 1, "w"), tensor([4], 2, "b")], name="prefill")
    return tflite(
        model(
            [first, second],
            [buffer(bytes(24)), buffer(bytes(16))],
            opcodes=[opcode(9, 9)],
            description="MLIR Converted.",
        )
    )


def offset_buffer(size: int = 32, past_end: int = 0) -> bytes:
    """A buffer whose 32 bytes of data follow the FlatBuffer
    (``Buffer.offset``/``size``, as a model of over 2 GB stores them);
    *past_end* bytes more declared than the file holds."""

    def build(at: int) -> bytes:
        return tflite(
            model(
                [subgraph([tensor([8], 1, "w")], name="main")],
                [buffer(offset=at, size=size + past_end)],
            )
        )

    head = build(1 << 20)  # an 8-byte value: its width is the same
    at = len(head) + (-len(head) % 16)
    data = build(at)
    return data + bytes(at - len(data)) + bytes(range(size))


def with_metadata(licence: str = "Apache License. Version 2.0") -> bytes:
    """A model whose ``TFLITE_METADATA`` buffer states a name, a
    description, a version, an author and *licence*, with a
    ``min_runtime_version`` entry."""
    meta = model_metadata(
        name="Tiny classifier",
        description="Sorts inputs into two classes.",
        version="v2",
        author="Example Team",
        license=licence,
        min_parser_version="1.0.0",
    )
    return tflite(
        model(
            [subgraph([tensor([1, 4], 0, "in"), tensor([4, 2], 1, "w")], [0], [0])],
            [buffer(bytes(32)), buffer(b"2.3.0\0\0\0"), buffer(meta)],
            metadata=[("min_runtime_version", 2), ("TFLITE_METADATA", 3)],
            description="MLIR Converted.",
        )
    )


def rich() -> bytes:
    """A model with every field the reader reads: two subgraphs (one
    named), inputs with a ``shape_signature``, a built-in operator stored
    in the deprecated field only, one in both, a custom one, two
    signatures, the converter's description, ``min_runtime_version`` and
    the Model Metadata (licence ``Apache-2.0``)."""
    meta = model_metadata(
        name="Keyword spotter",
        description="Spots two words in audio features.",
        version="1.2.0",
        author="Example Lab",
        license="Apache-2.0",
        min_parser_version="1.0.0",
    )
    first = subgraph(
        [
            tensor([1, 49, 40], 0, "features", 9, signature=[-1, 49, 40]),
            tensor([4, 1960], 1, "weights", 9),
            tensor([4], 2, "bias", 2),
            tensor([1, 4], 0, "scores", 9),
        ],
        inputs=[0],
        outputs=[3],
        name="main",
    )
    second = subgraph([tensor([4, 1960], 1, "weights_again", 9)], name="tail")
    return tflite(
        model(
            [first, second],
            [buffer(bytes(16)), buffer(bytes(16)), buffer(b"2.3.0"), buffer(meta)],
            opcodes=[
                opcode(9, version=4),
                opcode(25, 25),
                opcode(32, custom="AudioSpectrogram"),
            ],
            metadata=[("min_runtime_version", 3), ("TFLITE_METADATA", 4)],
            signatures=[
                ("serving_default", 0, ["features"], ["scores"]),
                ("tail", 1, ["weights_again"], []),
            ],
            description="MLIR Converted.",
        )
    )


def aliased(copies: int, tensors: int) -> bytes:
    """*copies* subgraph offsets all leading to one subgraph of *tensors*
    tensors sharing one buffer: a few bytes per offset and per tensor, the
    walk ``copies * tensors`` tensors."""
    shared = subgraph([tensor([1], 1) for _ in range(tensors)])
    return tflite(model([shared] * copies, [buffer(bytes(4))]))


def aliased_signatures(copies: int, names: int) -> bytes:
    """*copies* signature offsets all leading to one signature whose inputs
    and outputs are one vector of *names* offsets to one ``TensorMap``: a
    few bytes per offset, ``2 * copies * names`` names to build."""
    maps = Tables([Table({0: String("x"), 1: ("I", 0)})] * names)
    signature = Table({0: maps, 1: maps, 2: String("s"), 4: ("I", 0)})
    root = model([subgraph([tensor([1], name="x")])])
    root.fields[7] = Tables([signature] * copies)
    return tflite(root)


CASES = {
    "shared_buffers.tflite": shared_buffers,
    "offset_buffer.tflite": offset_buffer,
    "with_metadata.tflite": with_metadata,
    "rich.tflite": rich,
}


def main(argv: Sequence[str]) -> int:
    """Write every case into the directory *argv[0]*; with ``--fixture``,
    only :func:`rich`'s file, as ``tiny.tflite``."""
    if len(argv) not in (1, 2) or argv[1:] not in ([], ["--fixture"]):
        print(__doc__)
        return 2
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    if argv[1:]:
        (out / "tiny.tflite").write_bytes(rich())
        return 0
    for name, build in CASES.items():
        (out / name).write_bytes(build())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
