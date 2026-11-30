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
- Blocks nested in an operation (control flow) are walked, with an
  explicit stack, to :attr:`Limits.max_coreml_nesting` levels.
- Only a ``const`` operation's ``val`` is counted; a value whose type is no
  tensor (a list, a tuple, a dictionary, a state) or that holds no value
  is not counted. A dimension that is ``unknown``, or a ``rank`` that
  differs from the dimensions listed, gives ``None`` in the shape.
- Compressed weights are not counted, and nor is anything else then: an
  operation whose type starts with ``constexpr_`` (coremltools' palettised,
  quantised and sparse weights, whose parameters are the operation's
  attributes up to iOS 17 and inline ``inputs`` bindings from iOS 18), or a
  ``blobFileValue`` anywhere but in a ``const`` operation's ``val`` (an
  attribute of an operation, a block, a function or the program, or a
  value bound to an operation's input, nested values included), stops the
  walk with :attr:`MlProgramCount.weights_outside_const` set: the stored
  tensors' dimensions are not the parameters' there, and counting only the
  ``const`` ones would give a far smaller number with nothing to say so.
- Names are compared by their length first: an operation type or an
  attribute key is read only when it is as long as ``const``, ``val`` or
  the ``constexpr_`` prefix; a function name, an ``opset`` (and a block
  key as long as it) and a blob file name are read whole within
  :attr:`Limits.max_coreml_name_bytes`. Every byte read is charged to
  :attr:`Limits.max_coreml_total_string_bytes`.
- A bound reached (:attr:`Limits.max_coreml_work`,
  ``max_coreml_operations``, ``max_coreml_nesting``,
  ``max_coreml_shape_rank``, ``max_coreml_name_bytes``,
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

    def entries(self, region: Field, number: int) -> dict[bytes, Field]:
        """The map field *number* of *region* whose keys are names: key ->
        message value, the last value of a repeated key kept (an absent
        value is skipped: an empty message holds nothing to count)."""
        found: dict[bytes, Field] = {}
        for field in self.fields(region):
            if field.number == number and field.wire_type == LENGTH_DELIMITED:
                key, value = map_entry(self.source, field, self.budget)
                if value is not None and value.wire_type == LENGTH_DELIMITED:
                    found[self.name(key)] = value
        return found

    def map_value(self, entry: Field) -> Field | None:
        """The message value of map entry *entry*, ``None`` when absent.
        A repeated key's earlier value is looked into for a weight file
        reference too: it can only take a count away."""
        _key, value = map_entry(self.source, entry, self.budget)
        if value is None or value.wire_type != LENGTH_DELIMITED:
            return None
        return value

    def attribute_values(self, region: Field, number: int) -> list[Field]:
        """The values of the attributes map, field *number*, of *region*."""
        found: list[Field] = []
        for field in self.fields(region):
            if field.number == number and field.wire_type == LENGTH_DELIMITED:
                value = self.map_value(field)
                if value is not None:
                    found.append(value)
        return found

    def program(self, region: Field) -> None:
        self.no_blob_in(self.attribute_values(region, t.PROGRAM_ATTRIBUTES))
        for function in self.entries(region, t.PROGRAM_FUNCTIONS).values():
            self.function(function)

    def function(self, region: Field) -> None:
        opset: Field | None = None
        blocks: list[tuple[Field | None, Field]] = []
        attributes: list[Field] = []
        for field in self.fields(region):
            if field.wire_type != LENGTH_DELIMITED:
                continue
            if field.number == t.FUNCTION_OPSET:
                opset = field
            elif field.number == t.FUNCTION_BLOCK_SPECIALIZATIONS:
                key, value = map_entry(self.source, field, self.budget)
                if value is not None and value.wire_type == LENGTH_DELIMITED:
                    blocks.append((key, value))
            elif field.number == t.FUNCTION_ATTRIBUTES:
                value = self.map_value(field)
                if value is not None:
                    attributes.append(value)
        self.no_blob_in(attributes)
        for block in self.active(opset, blocks):
            self.blocks(block)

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

    def blocks(self, region: Field) -> None:
        """*region* and every block nested in its operations."""
        stack = [(region, 1)]
        while stack:
            block, depth = stack.pop()
            self.check_depth(depth)
            attributes: list[Field] = []
            for field in self.fields(block):
                if field.wire_type != LENGTH_DELIMITED:
                    continue
                if field.number == t.BLOCK_OPERATIONS:
                    stack.extend(
                        (nested, depth + 1) for nested in self.operation(field)
                    )
                elif field.number == t.BLOCK_ATTRIBUTES:
                    value = self.map_value(field)
                    if value is not None:
                        attributes.append(value)
            self.no_blob_in(attributes)

    def check_depth(self, depth: int) -> None:
        """Stop the walk at a block or value nested too deep."""
        if depth > self.limits.max_coreml_nesting:
            raise LimitExceeded(
                f"nested over {self.limits.max_coreml_nesting} levels",
                "max_coreml_nesting",
            )

    def operation(self, region: Field) -> list[Field]:
        """Count *region*'s constant, if it is one, and look into its other
        values for weights it does not count; return its blocks."""
        self.operations += 1
        if self.operations > self.limits.max_coreml_operations:
            raise LimitExceeded(
                f"more than {self.limits.max_coreml_operations} operations",
                "max_coreml_operations",
            )
        op_type, value, others, nested = self.parts(region)
        if self._prefix_is(op_type, t.COMPRESSED_OPERATION_PREFIX, whole=False):
            raise _WeightsOutsideConst
        if self.is_name(op_type, t.CONST_OPERATION):
            if value is not None:
                self.value(value)
        elif value is not None:
            others.append(value)
        self.no_blob_in(others)
        return nested

    def parts(
        self, region: Field
    ) -> tuple[Field | None, Field | None, list[Field], list[Field]]:
        """The ``Operation`` *region*'s type (the last given), its ``val``
        attribute (the last), its other values (attributes and values bound
        to its inputs) and its blocks."""
        op_type: Field | None = None
        value: Field | None = None
        others: list[Field] = []
        nested: list[Field] = []
        for field in self.fields(region):
            if field.wire_type != LENGTH_DELIMITED:
                continue
            if field.number == t.OPERATION_TYPE:
                op_type = field
            elif field.number == t.OPERATION_BLOCKS:
                nested.append(field)
            elif field.number == t.OPERATION_INPUTS:
                others.extend(self.bound_values(field))
            elif field.number == t.OPERATION_ATTRIBUTES:
                key, entry = map_entry(self.source, field, self.budget)
                if entry is None or entry.wire_type != LENGTH_DELIMITED:
                    continue
                if self.is_name(key, t.CONST_VALUE_ATTRIBUTE):
                    value = entry  # an earlier ``val`` is replaced
                else:
                    others.append(entry)
        return op_type, value, others, nested

    def bound_values(self, entry: Field) -> list[Field]:
        """The values bound to the input of ``Operation.inputs`` map entry
        *entry* (``Argument.arguments`` -> ``Binding.value``)."""
        argument = self.map_value(entry)
        if argument is None:
            return []
        found: list[Field] = []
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
                    found.append(field)
        return found

    def no_blob_in(self, values: list[Field]) -> None:
        """Stop the walk when one of the ``Value`` messages *values*, or a
        value nested in it (a tuple, list or dictionary), names a blob."""
        stack = [(value, 1) for value in values]
        while stack:
            region, depth = stack.pop()
            self.check_depth(depth)
            for field in self.fields(region):
                if field.wire_type != LENGTH_DELIMITED:
                    continue
                if field.number == t.VALUE_BLOB_FILE:
                    raise _WeightsOutsideConst
                if field.number == t.VALUE_IMMEDIATE:
                    stack.extend((nested, depth + 1) for nested in self.nested(field))

    def nested(self, immediate: Field) -> list[Field]:
        """The values an ``ImmediateValue`` holds: a tuple's or a list's
        values, a dictionary's keys and values."""
        found: list[Field] = []
        for member in self.fields(immediate):
            if member.wire_type != LENGTH_DELIMITED:
                continue
            if member.number not in t.IMMEDIATE_CONTAINERS:
                continue
            for item in self.fields(member):
                if item.number != t.CONTAINER_VALUES:
                    continue
                if item.wire_type != LENGTH_DELIMITED:
                    continue
                if member.number != t.IMMEDIATE_DICTIONARY:
                    found.append(item)
                    continue
                found.extend(
                    pair
                    for pair in self.fields(item)
                    if pair.wire_type == LENGTH_DELIMITED
                    and pair.number in t.DICTIONARY_PAIR_VALUES
                )
        return found

    def value(self, region: Field) -> None:
        """Record the tensor of ``Value`` *region*, when it holds one."""
        value_type: Field | None = None
        stored: Field | None = None  # the ``value`` oneof's member
        for field in self.fields(region):
            if field.wire_type != LENGTH_DELIMITED:
                continue
            if field.number == t.VALUE_TYPE:
                value_type = field
            elif field.number in (t.VALUE_IMMEDIATE, t.VALUE_BLOB_FILE):
                stored = field
        if stored is None or value_type is None:
            return
        shape = self.tensor_shape(value_type)
        if shape is None:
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
