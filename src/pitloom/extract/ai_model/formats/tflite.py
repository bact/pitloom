# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a TensorFlow Lite model says about itself, nothing else.

A TensorFlow Lite file is one FlatBuffer (file identifier ``TFL3`` at byte
4), root table ``Model``, of the schema ``tensorflow/compiler/mlir/lite/
schema/schema.fbs`` (tensorflow/tensorflow commit
:data:`~pitloom.extract.ai_model.formats.tflite_tables.SCHEMA_COMMIT`).
Field ids are the schema's declaration order (it gives no ``id``
attribute; a union takes two). :func:`read_tflite` walks, through
:mod:`.flatbuffers`, the fields Pitloom records:

- ``Model``: ``version`` (the schema version: only 3 is read, as the
  runtime refuses any other), ``description``, ``operator_codes``,
  ``subgraphs``, ``buffers``, ``metadata`` and ``signature_defs``;
- each subgraph's ``name``, ``inputs`` and ``outputs`` (tensor indices,
  resolved), its tensor and operator counts, and of every tensor its
  ``shape``, ``type``, ``buffer`` and ``external_buffer``; of an input
  or output tensor also its ``name`` and ``shape_signature``;
- each operator code's ``deprecated_builtin_code``, ``builtin_code``,
  ``custom_code`` and ``version``;
- each metadata entry's ``name``; the value of ``min_runtime_version`` (a
  NUL-padded string in a buffer); and the TFLite Model Metadata FlatBuffer
  (identifier ``M001``, schema ``tensorflow_lite_support/metadata/
  metadata_schema.fbs`` of tensorflow/tflite-support commit ``5b56ec4``)
  in the buffer of the entry ``TFLITE_METADATA``: its ``name``,
  ``description``, ``version``, ``author``, ``license`` and
  ``min_parser_version``. The associated files a ZIP after the FlatBuffer
  holds are not read;
- each signature's ``signature_key``, ``subgraph_index`` and the names of
  its inputs and outputs.

Operators, quantisation parameters, sparsity, operator options and every
byte of tensor data are never read.

**Weights.** A tensor's data is in ``buffers[buffer]`` when that buffer
holds data: a non-empty ``data`` vector, or, in a model of over 2 GB,
``offset`` (from the start of the file, valid above 1) and a non-zero
``size``, which must lie inside the file. Buffer 0 is the empty sentinel
and never holds a weight. One buffer may be shared by many tensors, in any
subgraph (a LiteRT LLM shares one among up to 64), so each buffer is one
:class:`TfliteWeight`, the element count of the shape of the first tensor
that uses it in (subgraph, tensor) order (only the count is kept, not the
shape). A tensor whose data is in a file outside the model
(``external_buffer``, schema version 3d) is one weight per external buffer,
the same way. A sparse tensor counts by its dense ``shape``. At most
:attr:`Limits.max_tflite_weights` weights are recorded: past that bound the
walk goes on and :attr:`TfliteModel.weights` is ``None`` (the weights are
not all known), the rest of the model read as usual.

**Metadata buffers.** A ``metadata`` entry naming buffer 0 (the empty
sentinel) has no value, for ``min_runtime_version`` and
``TFLITE_METADATA`` alike, even in a model with no buffers.

See also: :mod:`pitloom.extract.ai_model.tflite` (Pitloom's adapter) and
:mod:`pitloom.extract.ai_model.formats.tflite_model` (what it returns).
"""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

from ._errors import LimitExceeded, Malformed, UnsupportedVersion
from ._limits import Limits
from .flatbuffers import I8, I32, U32, U64, Budget, FlatBuffer, Table, Vector
from .tflite_model import (
    BufferBeyondFile,
    TfliteModel,
    TfliteModelMetadata,
    TfliteOperatorCode,
    TfliteSignature,
    TfliteSubgraph,
    TfliteTensor,
    TfliteWeight,
)

if TYPE_CHECKING:
    from .flatbuffers import Buffer

__all__ = [
    "CUSTOM",
    "IDENTIFIER",
    "METADATA_IDENTIFIER",
    "MIN_RUNTIME_VERSION",
    "MODEL_METADATA",
    "SCHEMA_VERSION",
    "BufferBeyondFile",
    "TfliteModel",
    "TfliteModelMetadata",
    "TfliteOperatorCode",
    "TfliteSignature",
    "TfliteSubgraph",
    "TfliteTensor",
    "TfliteWeight",
    "read_tflite",
]

#: The file identifier of a TensorFlow Lite model, at byte offset 4.
IDENTIFIER = b"TFL3"
#: The file identifier of a TFLite Model Metadata FlatBuffer.
METADATA_IDENTIFIER = b"M001"
#: The schema version this reader knows (``TFLITE_SCHEMA_VERSION``).
SCHEMA_VERSION = 3
#: The metadata entry whose buffer holds the minimum runtime version.
MIN_RUNTIME_VERSION = "min_runtime_version"
#: The metadata entry whose buffer holds the TFLite Model Metadata.
MODEL_METADATA = "TFLITE_METADATA"
#: ``BuiltinOperator.CUSTOM``: an operator named by its ``custom_code``.
CUSTOM = 32

# Field ids, from the schema's declaration order.
_MODEL_VERSION, _MODEL_OPCODES, _MODEL_SUBGRAPHS, _MODEL_DESCRIPTION = 0, 1, 2, 3
_MODEL_BUFFERS, _MODEL_METADATA, _MODEL_SIGNATURES = 4, 6, 7
_SG_TENSORS, _SG_INPUTS, _SG_OUTPUTS, _SG_OPERATORS, _SG_NAME = 0, 1, 2, 3, 4
_TENSOR_SHAPE, _TENSOR_TYPE, _TENSOR_BUFFER, _TENSOR_NAME = 0, 1, 2, 3
_TENSOR_SHAPE_SIGNATURE, _TENSOR_EXTERNAL_BUFFER = 7, 10
_BUFFER_DATA, _BUFFER_OFFSET, _BUFFER_SIZE = 0, 1, 2
_OPCODE_DEPRECATED, _OPCODE_CUSTOM, _OPCODE_VERSION, _OPCODE_BUILTIN = 0, 1, 2, 3
_METADATA_NAME, _METADATA_BUFFER = 0, 1
_SIG_INPUTS, _SIG_OUTPUTS, _SIG_KEY, _SIG_SUBGRAPH = 0, 1, 2, 4
_MAP_NAME = 0
#: ``ModelMetadata`` (metadata_schema.fbs) fields read, by name: id.
_MODEL_METADATA_FIELDS = (
    ("name", 0),
    ("description", 1),
    ("version", 2),
    ("author", 4),
    ("license", 5),
    ("min_parser_version", 7),
)
#: ``Buffer.offset`` is "only valid if > 1".
_LEAST_OFFSET = 2
_OFFSET = 4  # bytes of a uoffset, a vector of tables' element


class _Reader:
    """One read: the view, the bounds, the buffers vector and what the
    tensor walk has found."""

    def __init__(self, fb: FlatBuffer, limits: Limits, buffers: Vector) -> None:
        self.fb = fb
        self.limits = limits
        self.buffers = buffers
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
        return _data_place(self.buffer(index), index, self.fb.hi)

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
            held = _data_place(self.buffer(index), index, self.fb.hi) is not None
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
        self.weights[key] = _elements(shape)


def _elements(shape: tuple[int, ...]) -> int:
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


def _data_place(buffer: Table, index: int, end: int) -> tuple[int, int] | None:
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


def read_tflite(data: Buffer, limits: Limits) -> TfliteModel:
    """Read the TensorFlow Lite model in *data* (the whole file: a memory
    map, or bytes).

    Raises:
        Malformed: Not a TensorFlow Lite FlatBuffer, or one with an offset,
            a length or an index that leads outside the file or its vector
            (:class:`~.flatbuffers.DeclaredBeyondFile` for a vector count,
            :class:`BufferBeyondFile` for a buffer's ``offset`` and
            ``size``), a string that is not UTF-8.
        UnsupportedVersion: A schema version other than 3.
        LimitExceeded: A count, a string or a shape over its
            :class:`Limits` bound, or more than
            :attr:`Limits.max_tflite_read_bytes` read (not
            :attr:`Limits.max_tflite_weights`: see :attr:`TfliteModel.weights`).
    """
    budget = Budget(limits.max_tflite_read_bytes, "max_tflite_read_bytes")
    fb = FlatBuffer(data, budget)
    model = fb.root(IDENTIFIER)
    version = model.scalar(_MODEL_VERSION, U32)
    if version != SCHEMA_VERSION:
        raise UnsupportedVersion(f"schema version {version} is not 3")
    buffers = model.vector(
        _MODEL_BUFFERS, _OFFSET, limits.max_tflite_buffers, "max_tflite_buffers"
    )
    reader = _Reader(fb, limits, Vector(0, 0) if buffers is None else buffers)
    subgraphs = _read_subgraphs(reader, model)
    names, runtime, metadata = _read_metadata(reader, model)
    return TfliteModel(
        version=version,
        description=reader.string(model, _MODEL_DESCRIPTION),
        subgraphs=subgraphs,
        operator_codes=_read_operator_codes(reader, model),
        buffer_count=reader.buffers.length,
        tensor_count=sum(s.tensor_count for s in subgraphs),
        tensor_types=tuple(sorted(reader.types.items())),
        weights=None
        if reader.weights_over
        else tuple(
            TfliteWeight(index, elements, external)
            for (external, index), elements in reader.weights.items()
        ),
        metadata_names=names,
        min_runtime_version=runtime,
        signatures=_read_signatures(reader, model),
        model_metadata=metadata,
        read_bytes=budget.spent,
    )


def _read_subgraphs(reader: _Reader, model: Table) -> tuple[TfliteSubgraph, ...]:
    """Every subgraph, its tensors walked for the weights."""
    vector = reader.vector(model, _MODEL_SUBGRAPHS, _OFFSET, "max_tflite_subgraphs")
    return tuple(
        _read_subgraph(reader, reader.fb.table_in(vector, i))
        for i in range(vector.length)
    )


def _read_subgraph(reader: _Reader, subgraph: Table) -> TfliteSubgraph:
    """One subgraph: every tensor walked, its inputs and outputs read."""
    tensors = reader.vector(subgraph, _SG_TENSORS, _OFFSET, "max_tflite_tensors")
    for index in range(tensors.length):
        _walk_tensor(reader, reader.fb.table_in(tensors, index))
    # Counted, never walked: no count bound but the file's size.
    end = reader.fb.hi
    operators = subgraph.vector(_SG_OPERATORS, _OFFSET, end, "max_tflite_read_bytes")
    return TfliteSubgraph(
        name=reader.string(subgraph, _SG_NAME),
        tensor_count=tensors.length,
        operator_count=0 if operators is None else operators.length,
        inputs=_io_tensors(reader, subgraph, _SG_INPUTS, tensors),
        outputs=_io_tensors(reader, subgraph, _SG_OUTPUTS, tensors),
    )


def _shape(reader: _Reader, tensor: Table, field: int) -> tuple[int, ...] | None:
    """A tensor's ``shape`` or ``shape_signature``, bounded in rank."""
    return reader.ints(tensor, field, "max_tflite_shape_rank")


def _walk_tensor(reader: _Reader, tensor: Table) -> None:
    """Count one tensor's type and, the first time its buffer is met
    holding data, record that buffer's weight by its shape's element
    count."""
    reader.types[tensor.scalar(_TENSOR_TYPE, I8)] += 1
    buffer = tensor.scalar(_TENSOR_BUFFER, U32)
    if reader.holds_data(buffer):
        key = (False, buffer)
    else:
        external = tensor.scalar(_TENSOR_EXTERNAL_BUFFER, U32)
        if not external:
            return
        key = (True, external)
    if key not in reader.weights and not reader.weights_over:
        reader.record_weight(key, _shape(reader, tensor, _TENSOR_SHAPE) or ())


def _io_tensors(
    reader: _Reader, subgraph: Table, field: int, tensors: Vector
) -> tuple[TfliteTensor, ...]:
    """The tensors a subgraph's ``inputs`` or ``outputs`` list.

    Raises:
        Malformed: An index that names no tensor.
    """
    indices = reader.ints(subgraph, field, "max_tflite_tensors") or ()
    found = []
    for index in indices:
        if not 0 <= index < tensors.length:
            raise Malformed(f"tensor {index} of {tensors.length}")
        tensor = reader.fb.table_in(tensors, index)
        found.append(
            TfliteTensor(
                tensor_index=index,
                name=reader.string(tensor, _TENSOR_NAME),
                dtype=tensor.scalar(_TENSOR_TYPE, I8),
                shape=_shape(reader, tensor, _TENSOR_SHAPE) or (),
                shape_signature=_shape(reader, tensor, _TENSOR_SHAPE_SIGNATURE),
            )
        )
    return tuple(found)


def _read_operator_codes(
    reader: _Reader, model: Table
) -> tuple[TfliteOperatorCode, ...]:
    """Every operator code, its fields as stored."""
    vector = reader.vector(model, _MODEL_OPCODES, _OFFSET, "max_tflite_operator_codes")
    codes = []
    for index in range(vector.length):
        code = reader.fb.table_in(vector, index)
        codes.append(
            TfliteOperatorCode(
                deprecated_builtin_code=code.scalar(_OPCODE_DEPRECATED, I8),
                builtin_code=code.scalar(_OPCODE_BUILTIN, I32),
                custom_code=reader.string(code, _OPCODE_CUSTOM),
                version=code.scalar(_OPCODE_VERSION, I32, 1),
            )
        )
    return tuple(codes)


def _read_metadata(
    reader: _Reader, model: Table
) -> tuple[tuple[str | None, ...], str | None, TfliteModelMetadata | None]:
    """The metadata entries' names, the minimum runtime version and the
    TFLite Model Metadata (each from the first entry of its name)."""
    vector = reader.vector(model, _MODEL_METADATA, _OFFSET, "max_tflite_metadata")
    names: list[str | None] = []
    seen: set[str | None] = set()
    runtime: str | None = None
    metadata: TfliteModelMetadata | None = None
    for index in range(vector.length):
        entry = reader.fb.table_in(vector, index)
        name = reader.string(entry, _METADATA_NAME)
        first = name not in seen
        seen.add(name)
        names.append(name)
        if first and name == MIN_RUNTIME_VERSION:
            runtime = _runtime_version(reader, entry)
        elif first and name == MODEL_METADATA:
            metadata = _model_metadata(reader, entry)
    return tuple(names), runtime, metadata


def _runtime_version(reader: _Reader, entry: Table) -> str | None:
    """The minimum runtime version in *entry*'s buffer: its text before the
    first NUL.

    Raises:
        Malformed: It is not UTF-8.
    """
    raw = reader.entry_bytes(entry, reader.limits.max_tflite_string_bytes)
    if raw is None:
        return None
    try:
        return raw.split(b"\0", 1)[0].decode("utf-8")
    except UnicodeDecodeError:
        raise Malformed("min_runtime_version is not UTF-8") from None


def _model_metadata(reader: _Reader, entry: Table) -> TfliteModelMetadata | None:
    """The TFLite Model Metadata in *entry*'s buffer, ``None`` when the
    buffer holds none (:meth:`_Reader.entry_place`) or no ``M001``
    FlatBuffer."""
    place = reader.entry_place(entry)
    if place is None:
        return None
    start, size = place
    nested = FlatBuffer(reader.fb.data, reader.fb.budget, start, start + size)
    if (
        size < 2 * _OFFSET
        or nested.raw(start + _OFFSET, _OFFSET) != METADATA_IDENTIFIER
    ):
        return None
    root = nested.root(METADATA_IDENTIFIER)
    sub = _Reader(nested, reader.limits, Vector(0, 0))
    return TfliteModelMetadata(
        *(sub.string(root, field) for _name, field in _MODEL_METADATA_FIELDS)
    )


def _read_signatures(reader: _Reader, model: Table) -> tuple[TfliteSignature, ...]:
    """Every signature definition."""
    vector = reader.vector(model, _MODEL_SIGNATURES, _OFFSET, "max_tflite_signatures")
    found = []
    for index in range(vector.length):
        signature = reader.fb.table_in(vector, index)
        found.append(
            TfliteSignature(
                key=reader.string(signature, _SIG_KEY),
                subgraph_index=signature.scalar(_SIG_SUBGRAPH, U32),
                inputs=_map_names(reader, signature, _SIG_INPUTS),
                outputs=_map_names(reader, signature, _SIG_OUTPUTS),
            )
        )
    return tuple(found)


def _map_names(reader: _Reader, signature: Table, field: int) -> tuple[str | None, ...]:
    """The names of a signature's ``inputs`` or ``outputs`` tensor maps."""
    vector = reader.vector(signature, field, _OFFSET, "max_tflite_tensors")
    return tuple(
        reader.string(reader.fb.table_in(vector, i), _MAP_NAME)
        for i in range(vector.length)
    )
