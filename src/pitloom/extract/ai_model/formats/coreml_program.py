# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The constant tensors of a Core ML ML Program (``Model.mlProgram``), for
a parameter count, without reading its weight file.

An ML Program keeps its weights in ``weights/weight.bin`` beside the
``model.mlmodel`` of its ``.mlpackage``; each weight is a ``const``
operation whose ``val`` attribute is a ``Value`` with a ``TensorType``
(the shape) and either a ``blobFileValue`` (a file name and an offset into
that file) or an ``immediateValue`` (the tensor stored in the model file
itself). :func:`read_ml_program` walks ``Program.functions`` ->
``Function.block_specializations`` -> ``Block.operations`` ->
``Operation.attributes`` (three map levels, ``MIL.proto``) and returns the
shape of each constant tensor: each blob once, by ``(fileName, offset)``,
and each immediate value as stored.

Rules:

- A function's active block is the specialization its ``opset`` names, as
  ``MIL.proto`` says; when ``opset`` names none (the schema says it must),
  every specialization is walked, the blobs still counted once.
- Blocks nested in an operation (control flow) are walked where the file
  gives them, to :attr:`Limits.max_coreml_nesting` levels.
- Only a ``const`` operation's ``val`` is counted; a value whose type is no
  tensor (a list, a tuple, a dictionary, a state) or that holds no value
  is not counted. A dimension that is ``unknown``, or a ``rank`` that
  differs from the dimensions listed, gives ``None`` in the shape.
- Compressed weights are not counted, and nor is anything else then: an
  operation whose type starts with ``constexpr_`` (coremltools' palettised,
  quantised and sparse weights, whose parameters are the operation's
  attributes up to iOS 17 and inline ``inputs`` bindings from iOS 18), or a
  ``blobFileValue`` anywhere but in a ``const`` operation's ``val`` (an
  attribute of an operation, a block, a function or the program, a value
  bound to an operation's input, or a ``const``'s ``val`` that is no
  tensor, nested values included), stops the walk with
  :attr:`MlProgramCount.weights_outside_const` set: the stored tensors'
  dimensions are not the parameters' there, and counting only the
  ``const`` ones would give a far smaller number with nothing to say so.
- Memory: a value is looked into as the walk meets it and nothing of it is
  kept. What the walk holds is the shapes it returns (an operation each,
  within ``max_coreml_operations``), one type and one ``val`` per operation
  being read, and a program's functions and a function's block
  specializations, :attr:`Limits.max_coreml_functions` of each (which one
  is walked is known only once all are seen).
- Names are compared by their length first: an operation type or an
  attribute key is read only when it is as long as ``const``, ``val`` or
  the ``constexpr_`` prefix; a function name, an ``opset`` (and a block
  key as long as it) and a blob file name are read whole within
  :attr:`Limits.max_coreml_name_bytes`. Every byte read is charged to
  :attr:`Limits.max_coreml_total_string_bytes`.
- A bound reached (:attr:`Limits.max_coreml_work`,
  ``max_coreml_operations``, ``max_coreml_functions``,
  ``max_coreml_nesting``, ``max_coreml_shape_rank``, ``max_coreml_name_bytes``,
  ``max_coreml_total_string_bytes``) stops the walk: no shape is returned,
  and :attr:`MlProgramCount.unread` names the bound.

See also: :mod:`pitloom.extract.ai_model.formats.coreml` (the caller).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from . import coreml_tables as t
from ._errors import LimitExceeded, Malformed
from .coreml_features import Reader
from .protobuf_wire import (
    LENGTH_DELIMITED,
    VARINT,
    Field,
    as_signed,
    fields,
    map_entry,
    payload,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    #: A tensor's dimensions, ``None`` for one the file does not fix.
    Shape = tuple[int | None, ...]

_NAME_BOUND = "max_coreml_name_bytes"
_TOTAL_BOUND = "max_coreml_total_string_bytes"


class _WeightsOutsideConst(Exception):
    """The walk met weights it does not count (module docstring)."""


class MlProgramCount(NamedTuple):
    """The constant tensors of an ML Program.

    Attributes:
        blob_shapes: The shape of each tensor stored in a blob file, one per
            distinct ``(fileName, offset)``, in walk order.
        immediate_shapes: The shape of each tensor stored in the model file.
        blob_files: The distinct blob file names, sorted.
        blob_references: The ``const`` values that name a blob, before the
            blobs are counted once.
        unread: The :class:`Limits` field of the bound that stopped the
            walk; ``None`` for a full walk. With one, both shape tuples are
            empty.
        weights_outside_const: Whether the walk stopped at weights it does
            not count (a ``constexpr_`` operation, a blob reference outside
            a ``const`` operation's ``val``); then both shape tuples are
            empty too.
    """

    blob_shapes: tuple[Shape, ...]
    immediate_shapes: tuple[Shape, ...]
    blob_files: tuple[str, ...]
    blob_references: int
    unread: str | None = None
    weights_outside_const: bool = False


def read_ml_program(reader: Reader, region: Field) -> MlProgramCount:
    """The constant tensors of the ``Program`` message *region* (the
    ``mlProgram`` member), each field charged to *reader*'s budget and each
    name read to its string budget.

    Raises:
        Malformed: A field that is not well-formed, or a blob file name
            that is no UTF-8.
    """
    walk = _Walk(reader)
    try:
        walk.program(region)
    except LimitExceeded as exc:
        return MlProgramCount((), (), (), walk.references, exc.bound)
    except _WeightsOutsideConst:
        return MlProgramCount((), (), (), walk.references, None, True)
    names = sorted({name for name, _offset in walk.blobs})
    try:
        files = tuple(name.decode("utf-8") for name in names)
    except UnicodeDecodeError as exc:
        raise Malformed("a blob file name is not UTF-8") from exc
    return MlProgramCount(
        tuple(walk.blobs.values()),
        tuple(walk.immediates),
        files,
        walk.references,
    )


class _Walk:
    """The walk's state: the shapes found and the counts bounded."""

    def __init__(self, reader: Reader) -> None:
        self.reader = reader
        self.source = reader.source
        self.budget = reader.budget
        self.limits = reader.limits
        self.blobs: dict[tuple[bytes, int], Shape] = {}
        self.immediates: list[Shape] = []
        self.references = 0
        self.operations = 0

    def fields(self, region: Field) -> Iterator[Field]:
        """The fields of the message *region*."""
        return fields(self.source, region.start, region.end, self.budget)

    def _charge(self, size: int) -> None:
        """Charge *size* bytes read to the read's string budget."""
        self.reader.string_bytes += size
        if self.reader.string_bytes > self.limits.max_coreml_total_string_bytes:
            raise LimitExceeded(
                f"more than {self.limits.max_coreml_total_string_bytes} bytes"
                " of strings",
                _TOTAL_BOUND,
            )

    def name(self, field: Field | None) -> bytes:
        """A name's bytes (``b""`` when absent), within
        :attr:`Limits.max_coreml_name_bytes`."""
        if field is None or field.wire_type != LENGTH_DELIMITED:
            return b""
        data = payload(
            self.source, field, self.limits.max_coreml_name_bytes, _NAME_BOUND
        )
        self._charge(len(data))
        return data

    def _prefix_is(self, field: Field | None, expected: bytes, *, whole: bool) -> bool:
        """Whether string *field* is *expected* (*whole*) or starts with it:
        its length compared first, at most ``len(expected)`` bytes read. An
        absent string is ``""`` (proto3)."""
        if field is None or field.wire_type != LENGTH_DELIMITED:
            return whole and not expected
        size = len(expected)
        if field.value < size or (whole and field.value != size):
            return False
        self._charge(size)
        return self.source.read(field.start, field.start + size) == expected

    def is_name(self, field: Field | None, expected: bytes) -> bool:
        """Whether string *field* is *expected*."""
        return self._prefix_is(field, expected, whole=True)

    def map_value(self, entry: Field) -> Field | None:
        """The message value of map entry *entry*, ``None`` when absent."""
        _key, value = map_entry(self.source, entry, self.budget)
        if value is None or value.wire_type != LENGTH_DELIMITED:
            return None
        return value

    def attribute(self, entry: Field) -> None:
        """Look into the value of attributes map entry *entry* for a weight
        file reference. A repeated key's earlier value is looked into too:
        it can only take a count away."""
        value = self.map_value(entry)
        if value is not None:
            self.no_blob_in(value)

    def _check_kept(self, kept: int) -> None:
        """Stop the walk at more functions, or more block specializations
        of one function, than it keeps."""
        if kept > self.limits.max_coreml_functions:
            raise LimitExceeded(
                f"more than {self.limits.max_coreml_functions} functions or"
                " block specializations of one",
                "max_coreml_functions",
            )

    def program(self, region: Field) -> None:
        """Every function of *region*, the last value of a repeated name
        (an absent value is skipped: an empty message holds nothing to
        count)."""
        functions: dict[bytes, Field] = {}
        for field in self.fields(region):
            if field.wire_type != LENGTH_DELIMITED:
                continue
            if field.number == t.PROGRAM_ATTRIBUTES:
                self.attribute(field)
            elif field.number == t.PROGRAM_FUNCTIONS:
                key, value = map_entry(self.source, field, self.budget)
                if value is not None and value.wire_type == LENGTH_DELIMITED:
                    functions[self.name(key)] = value
                    self._check_kept(len(functions))
        for function in functions.values():
            self.function(function)

    def function(self, region: Field) -> None:
        opset: Field | None = None
        blocks: list[tuple[Field | None, Field]] = []
        for field in self.fields(region):
            if field.wire_type != LENGTH_DELIMITED:
                continue
            if field.number == t.FUNCTION_OPSET:
                opset = field
            elif field.number == t.FUNCTION_BLOCK_SPECIALIZATIONS:
                key, value = map_entry(self.source, field, self.budget)
                if value is not None and value.wire_type == LENGTH_DELIMITED:
                    blocks.append((key, value))
                    self._check_kept(len(blocks))
            elif field.number == t.FUNCTION_ATTRIBUTES:
                self.attribute(field)
        for block in self.active(opset, blocks):
            self.block(block, 1)

    def active(
        self, opset: Field | None, blocks: list[tuple[Field | None, Field]]
    ) -> list[Field]:
        """The block the function's *opset* names (the last of that key),
        else every block, a repeated key's last."""
        wanted = self.name(opset) if opset is not None else None
        if wanted is not None:
            named = [block for key, block in blocks if self.is_name(key, wanted)]
            if named:
                return named[-1:]
        found: dict[bytes, Field] = {}
        for key, block in blocks:
            found[self.name(key)] = block
        return list(found.values())

    def block(self, region: Field, depth: int) -> None:
        """The ``Block`` *region*, level *depth*: each operation, and each
        block nested in one, as the file gives them."""
        self.check_depth(depth)
        for field in self.fields(region):
            if field.wire_type != LENGTH_DELIMITED:
                continue
            if field.number == t.BLOCK_OPERATIONS:
                self.operation(field, depth)
            elif field.number == t.BLOCK_ATTRIBUTES:
                self.attribute(field)

    def check_depth(self, depth: int) -> None:
        """Stop the walk at a block or value nested too deep."""
        if depth > self.limits.max_coreml_nesting:
            raise LimitExceeded(
                f"nested over {self.limits.max_coreml_nesting} levels",
                "max_coreml_nesting",
            )

    def operation(self, region: Field, depth: int) -> None:
        """Count the ``Operation`` *region*'s constant, if it is one, look
        into its other values for weights it does not count, and walk its
        blocks. Each value is looked into as it is met; only the type (the
        last given) and the ``val`` attribute (the last) are held to the
        operation's end, where the type says what ``val`` is."""
        self.operations += 1
        if self.operations > self.limits.max_coreml_operations:
            raise LimitExceeded(
                f"more than {self.limits.max_coreml_operations} operations",
                "max_coreml_operations",
            )
        op_type: Field | None = None
        value: Field | None = None
        for field in self.fields(region):
            if field.wire_type != LENGTH_DELIMITED:
                continue
            if field.number == t.OPERATION_TYPE:
                op_type = field
            elif field.number == t.OPERATION_BLOCKS:
                self.block(field, depth + 1)
            elif field.number == t.OPERATION_INPUTS:
                self.bound_values(field)
            elif field.number == t.OPERATION_ATTRIBUTES:
                value = self._val_or_checked(field) or value  # the last ``val``
        if self._prefix_is(op_type, t.COMPRESSED_OPERATION_PREFIX, whole=False):
            raise _WeightsOutsideConst
        if value is None:
            return
        if self.is_name(op_type, t.CONST_OPERATION):
            self.value(value)
        else:
            self.no_blob_in(value)

    def _val_or_checked(self, entry: Field) -> Field | None:
        """The value of ``Operation.attributes`` map entry *entry* when its
        key is ``val``; any other value is looked into, and ``None``
        returned."""
        key, value = map_entry(self.source, entry, self.budget)
        if value is None or value.wire_type != LENGTH_DELIMITED:
            return None
        if self.is_name(key, t.CONST_VALUE_ATTRIBUTE):
            return value
        self.no_blob_in(value)
        return None

    def bound_values(self, entry: Field) -> None:
        """Look into the values bound to the input of ``Operation.inputs``
        map entry *entry* (``Argument.arguments`` -> ``Binding.value``)."""
        argument = self.map_value(entry)
        if argument is None:
            return
        for binding in self.fields(argument):
            if (
                binding.number != t.ARGUMENT_ARGUMENTS
                or binding.wire_type != LENGTH_DELIMITED
            ):
                continue
            for field in self.fields(binding):
                if (
                    field.number == t.BINDING_VALUE
                    and field.wire_type == LENGTH_DELIMITED
                ):
                    self.no_blob_in(field)

    def no_blob_in(self, region: Field, depth: int = 1) -> None:
        """Stop the walk when the ``Value`` *region*, or a value nested in
        it (a tuple, list or dictionary), names a blob."""
        self.check_depth(depth)
        for field in self.fields(region):
            if field.wire_type != LENGTH_DELIMITED:
                continue
            if field.number == t.VALUE_BLOB_FILE:
                raise _WeightsOutsideConst
            if field.number == t.VALUE_IMMEDIATE:
                for nested in self.nested(field):
                    self.no_blob_in(nested, depth + 1)

    def nested(self, immediate: Field) -> Iterator[Field]:
        """The values an ``ImmediateValue`` holds: a tuple's or a list's
        values, a dictionary's keys and values."""
        for member in self.fields(immediate):
            if (
                member.wire_type != LENGTH_DELIMITED
                or member.number not in t.IMMEDIATE_CONTAINERS
            ):
                continue
            for item in self.fields(member):
                if (
                    item.number != t.CONTAINER_VALUES
                    or item.wire_type != LENGTH_DELIMITED
                ):
                    continue
                if member.number == t.IMMEDIATE_DICTIONARY:
                    yield from self._pair_values(item)
                else:
                    yield item

    def _pair_values(self, pair: Field) -> Iterator[Field]:
        """The key and the value of a dictionary's ``KeyValuePair``."""
        for field in self.fields(pair):
            if (
                field.wire_type == LENGTH_DELIMITED
                and field.number in t.DICTIONARY_PAIR_VALUES
            ):
                yield field

    def value(self, region: Field) -> None:
        """Record the tensor of ``Value`` *region*, a ``const``'s ``val``,
        when it holds one; stop the walk when it holds no tensor yet names a
        blob."""
        value_type: Field | None = None
        stored: Field | None = None  # the ``value`` oneof's member
        for field in self.fields(region):
            if field.wire_type != LENGTH_DELIMITED:
                continue
            if field.number == t.VALUE_TYPE:
                value_type = field
            elif field.number in (t.VALUE_IMMEDIATE, t.VALUE_BLOB_FILE):
                stored = field
        shape = None
        if stored is not None and value_type is not None:
            shape = self.tensor_shape(value_type)
        if stored is None or shape is None:
            # No tensor to count: a list, tuple or dictionary of values that
            # name a blob, or a blob of no tensor type, is weights all the same.
            self.no_blob_in(region)
            return
        if stored.number == t.VALUE_IMMEDIATE:
            self.immediates.append(shape)
            return
        self.references += 1
        self.blobs.setdefault(self.blob_key(stored), shape)

    def tensor_shape(self, region: Field) -> Shape | None:
        """The shape of ``ValueType`` *region*, ``None`` when no tensor."""
        tensor: Field | None = None
        for field in self.fields(region):
            if field.wire_type != LENGTH_DELIMITED:
                continue
            if field.number == t.VALUE_TYPE_TENSOR:
                tensor = field
            elif field.number in t.VALUE_TYPE_OTHERS:
                tensor = None  # a later member of the oneof replaces it
        if tensor is None:
            return None
        dims: list[int | None] = []
        rank: int | None = None
        for field in self.fields(tensor):
            if field.number == t.TENSOR_RANK and field.wire_type == VARINT:
                rank = as_signed(field.value, 64)
            elif (
                field.number == t.TENSOR_DIMENSIONS
                and field.wire_type == LENGTH_DELIMITED
            ):
                if len(dims) >= self.limits.max_coreml_shape_rank:
                    raise LimitExceeded(
                        f"a tensor of over {self.limits.max_coreml_shape_rank}"
                        " dimensions",
                        "max_coreml_shape_rank",
                    )
                dims.append(self.dimension(field))
        if rank and rank != len(dims):
            return (None,)
        return tuple(dims)

    def dimension(self, region: Field) -> int | None:
        """A ``Dimension``'s constant size; ``None`` when unknown."""
        member: Field | None = None
        for field in self.fields(region):
            if field.wire_type == LENGTH_DELIMITED and field.number in (
                t.DIMENSION_CONSTANT,
                t.DIMENSION_UNKNOWN,
            ):
                member = field
        if member is None or member.number == t.DIMENSION_UNKNOWN:
            return None
        size = 0
        for field in self.fields(member):
            if field.number == t.CONSTANT_DIMENSION_SIZE and field.wire_type == VARINT:
                size = field.value
        return size

    def blob_key(self, region: Field) -> tuple[bytes, int]:
        """A ``BlobFileValue``'s ``(fileName, offset)``."""
        name = b""
        offset = 0
        for field in self.fields(region):
            if field.number == t.BLOB_FILE_NAME:
                name = self.name(field)
            elif field.number == t.BLOB_OFFSET and field.wire_type == VARINT:
                offset = field.value
        return name, offset
