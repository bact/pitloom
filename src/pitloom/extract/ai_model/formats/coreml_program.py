# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The constant tensors of a Core ML ML Program, for its parameter count.

An ML Program keeps its weights in ``weights/weight.bin`` beside the
``model.mlmodel`` of its ``.mlpackage``; each weight is a ``const``
operation whose ``val`` attribute is a ``Value`` holding a tensor type
(the shape) and either a ``blobFileValue`` (a file name and an offset into
it) or an ``immediateValue`` (the data inline). The walk records the
element count of each constant tensor that is a parameter (not text, a truth
value or a setting such as a stride:
:mod:`pitloom.extract.ai_model.formats.coreml_constants`) from the shape the
model file states; the weight file is never opened.

- ``Program.functions`` -> each function's active block (the
  specialization its ``opset`` names; every one when it names none) ->
  ``Block.operations`` -> ``Operation.attributes["val"]``, and the blocks
  nested in operations (control flow), to
  :attr:`Limits.max_coreml_nesting` levels.
- A blob is counted once, by ``(fileName, offset)`` (shared weights of a
  multi-function model). One blob stated by two shapes of one element count
  (a second layout of the same data) is counted once; by two element
  counts, the file contradicts itself and no count is made
  (:attr:`MlProgramCount.ambiguous`).
- A compressed weight stops the count (:attr:`MlProgramCount.compressed`):
  an operation whose type starts with ``constexpr_`` (palettised, quantised
  or sparse data turned into a weight at load time), or a
  ``blobFileValue`` anywhere but in a ``const`` operation's tensor ``val``
  (an attribute of a program, a function, a block or an operation, a value
  bound to an operation's input, a value nested in a tuple, list or
  dictionary).
- An ``unknown`` dimension, or a ``rank`` other than the dimensions
  listed, is a weight of no known size: its count is ``None``.

The file is a tree, so the walk is linear in its bytes: every message is
read once (and an inline value once more, where another function holds one
of its size), an operation's ``val`` after the operation's type, a value's
contents after the value's own fields. It is not recursive: a stack of
generators, each a message being read, at most a few frames per level of
:attr:`Limits.max_coreml_nesting` deep. Memory is bounded by what it
keeps: each blob's element count (:attr:`Limits.max_coreml_weights`), the
functions of a program and the block specializations of one function
(:attr:`Limits.max_coreml_functions`: which one is walked is known only
once all are read), the parts of a message given more than once
(:attr:`Limits.max_coreml_message_parts`), and, within
:attr:`Limits.max_coreml_work`, each inline constant and integer constant's
name, and where the names one operation uses and a block returns are.

Names: an operation type and an attribute key are compared by their
length before any byte is read (``const``, ``val``, the ``constexpr_``
prefix); a function name, a block specialization's key, the ``opset`` and
a blob file name are read whole within :attr:`Limits.max_coreml_name_bytes`,
and so is an integer constant's name (a longer one is not followed). The
name an operation uses is read only when it is as long as one of those, and
with it the operation's type and input keys, none longer than
:data:`~pitloom.extract.ai_model.formats.coreml_settings.LONGEST_NAME`.
Every byte read counts towards :attr:`Limits.max_coreml_total_string_bytes`.

See also: :mod:`pitloom.extract.ai_model.formats.coreml` (the caller),
:mod:`pitloom.extract.ai_model.formats.coreml_tensor` (a tensor's size).
"""

from __future__ import annotations

from array import array
from typing import TYPE_CHECKING, NamedTuple

from . import coreml_tables as t
from ._errors import LimitExceeded
from .coreml_constants import Constant, FunctionConstants, stored_elements
from .coreml_names import EMPTY, ProgramFields
from .coreml_settings import INTEGER_TYPES, LONGEST_NAME, NO_WEIGHT_TYPES
from .coreml_tensor import tensor_of
from .protobuf_wire import LENGTH_DELIMITED, VARINT, Field, Message

if TYPE_CHECKING:
    from collections.abc import Generator, Iterator
    from typing import Any

    from .coreml_features import Reader

    #: A message being read, which yields the messages (frames themselves)
    #: to read within it.
    Frame = Iterator[Iterator[Any]]

__all__ = ["MlProgramCount", "read_ml_program"]

#: The uses of names an operation makes: per input, its key and the span of
#: each name in the file, a start then an end.
_Uses = list[tuple["Field | None", "array[int]"]]


class MlProgramCount(NamedTuple):
    """What an ML Program's constants hold, for its parameter count.

    Attributes:
        shapes: The shapes to sum: one element count per blob (``None``
            for a weight of no known size), then the elements of the
            constants stored in the model file, summed into one, and a
            ``(None,)`` when one of them is of no known size.
        blobs: The distinct blobs counted.
        unread: The :class:`Limits` field of the bound that stopped the
            walk; ``None`` for a full walk. With one, :attr:`shapes` is
            empty.
        compressed: Whether the walk stopped at compressed weights; then
            :attr:`shapes` is empty too.
        ambiguous: Whether a blob is stated by two element counts; then
            :attr:`shapes` is empty too.
    """

    shapes: tuple[tuple[int | None], ...] = ()
    blobs: int = 0
    unread: str | None = None
    compressed: bool = False
    ambiguous: bool = False


class _Compressed(Exception):
    """The walk met a compressed weight."""


def read_ml_program(reader: Reader, message: Message) -> MlProgramCount:
    """The constant tensors of the ``Program`` *message* (the ``mlProgram``
    member), each field charged to *reader*'s budget and each name read to
    its string budget.

    Raises:
        Malformed: A field that is not well-formed.
    """
    walk = _Walk(reader)
    try:
        walk.run(walk.program(message))
        stored = stored_elements(reader.source, walk.stored, reader.budget)
    except LimitExceeded as exc:
        return MlProgramCount(unread=exc.bound)
    except _Compressed:
        return MlProgramCount(compressed=True)
    if walk.ambiguous:
        return MlProgramCount(ambiguous=True)
    shapes: list[tuple[int | None]] = [(n,) for n in walk.blobs.values()]
    if stored:
        shapes.append((sum(count for count in stored if count is not None),))
    if None in stored:
        shapes.append((None,))
    return MlProgramCount(tuple(shapes), len(walk.blobs))


class _Walk(ProgramFields):
    """The walk's state: the element counts found and the counts bounded.

    Attributes:
        blobs: The element count of each blob counted.
        stored: Per walked block of a function that has any, the constants
            counted that the model file stores.
        constants: The constants of the block being walked.
    """

    def __init__(self, reader: Reader) -> None:
        super().__init__(reader)
        self.blobs: dict[tuple[bytes, int], int | None] = {}
        self.stored: list[list[Constant]] = []
        self.constants = FunctionConstants()
        self.ambiguous = False
        self.operations = 0

    @staticmethod
    def run(root: Frame) -> None:
        """Read *root* and every message it yields, depth first."""
        stack: list[Frame] = [root]
        while stack:
            child = next(stack[-1], None)
            if child is None:
                stack.pop()
            else:
                stack.append(child)

    def program(self, message: Message) -> Frame:
        """Each function of the ``Program`` *message*, a name met again its
        last; its attributes looked into for weights."""
        functions: dict[bytes, Message] = {}
        for field in self.fields(message):
            if field.number == t.PROGRAM_ATTRIBUTES:
                yield from self._attribute(field)
            elif field.number == t.PROGRAM_FUNCTIONS:
                self.keep(functions, field)
        for function in functions.values():
            yield self.function(function)

    def _attribute(self, entry: Field) -> Iterator[Frame]:
        """The value of attributes map entry *entry*, to look into."""
        found = self.entry(entry)
        if found is not None and found.value is not None:
            yield self.check(found.value, 1)

    def function(self, message: Message) -> Frame:
        """The active block of the ``Function`` *message*: the one its
        ``opset`` names, else every one."""
        opset: Field | None = None
        blocks: dict[bytes, Message] = {}
        for field in self.fields(message):
            if field.number == t.FUNCTION_OPSET:
                opset = field
            elif field.number == t.FUNCTION_BLOCK_SPECIALIZATIONS:
                self.keep(blocks, field)
            elif field.number == t.FUNCTION_ATTRIBUTES:
                yield from self._attribute(field)
        wanted = self.name(opset)
        active = [blocks[wanted]] if wanted in blocks else list(blocks.values())
        for block in active:
            self.constants = FunctionConstants()
            yield self.block(block, 1)
            self._count_constants()

    def _count_constants(self) -> None:
        """Record the constants that count of the block just walked."""
        stored: list[Constant] = []
        for constant in self.constants.counted():
            if constant.blob is None:
                stored.append(constant)
            else:
                self.blob(constant.blob, constant.elements)
        if stored:
            self.stored.append(stored)

    def block(self, message: Message, depth: int) -> Frame:
        """The ``Block`` *message*, level *depth*: each operation, and each
        block nested in one, as the file gives them; then the names it
        returns, which protobuf writes first."""
        self.check_depth(depth)
        outputs = array("Q")
        for field in self.fields(message):
            if field.number == t.BLOCK_OPERATIONS:
                yield self.operation(field.message, depth)
            elif field.number == t.BLOCK_ATTRIBUTES:
                yield from self._attribute(field)
            elif field.number == t.BLOCK_OUTPUTS:
                outputs.extend((field.start, field.end))
        for name in self._held_names(outputs):
            self.constants.used(name)

    def _count_operation(self) -> None:
        """Count one more operation, within
        :attr:`Limits.max_coreml_operations`."""
        self.operations += 1
        if self.operations > self.limits.max_coreml_operations:
            raise LimitExceeded(
                f"more than {self.limits.max_coreml_operations} operations",
                "max_coreml_operations",
            )

    def operation(self, message: Message, depth: int) -> Frame:
        """Note the ``Operation`` *message*'s constant, if it is one, and
        the names it uses, look into its other values for weights it does
        not count, and walk its blocks. Each value is looked into as it is
        met; the type (the last given), the ``val`` attribute (the last
        entry of that key), the outputs and the names used are held to the
        operation's end, where the type says what each is. An entry of
        another key replaced by a later one is looked into all the same: it
        can only take the count away."""
        self._count_operation()
        op_type: Field | None = None
        val: Message | None = None
        output: Field | None = None
        several = False
        uses: _Uses = []
        for field in self.fields(message):
            if field.number == t.OPERATION_TYPE:
                op_type = field
            elif field.number == t.OPERATION_ATTRIBUTES:
                val = yield from self._operation_attribute(field, val)
            elif field.number == t.OPERATION_OUTPUTS:
                several = output is not None
                output = field
            else:
                yield from self._operation_part(field, depth, uses)
        if self.starts(op_type, t.COMPRESSED_OPERATION_PREFIX, whole=False):
            raise _Compressed
        self._note_uses(op_type, uses)
        if val is None:
            return
        if self.starts(op_type, t.CONST_OPERATION, whole=True):
            yield self.constant(val, None if several else output)
        else:
            yield self.check(val, 1)

    def _operation_attribute(
        self, field: Field, val: Message | None
    ) -> Generator[Frame, None, Message | None]:
        """The ``val`` attribute held so far, *val*, after the attribute
        entry *field*: its value when the entry's key is ``val``; any other
        key's value looked into."""
        found = self.entry(field)
        if found is None:
            return val
        if self.starts(found.key, t.CONST_VALUE_ATTRIBUTE, whole=True):
            return found.value or EMPTY
        if found.value is not None:
            yield self.check(found.value, 1)
        return val

    def _held_names(self, spans: array[int]) -> Iterator[bytes]:
        """The names at *spans* (a start then an end each) that are as long
        as a held constant's; no other is read."""
        for start, end in zip(spans[::2], spans[1::2], strict=True):
            if self.constants.may_hold(end - start):
                self.charge(end - start)
                yield self.reader.source.read(start, end)

    def _note_uses(self, op_type: Field | None, uses: _Uses) -> None:
        """Note the names an operation of *op_type* uses. Of two inputs of
        one key, protobuf keeps the last: the names of the others are taken
        as used as data."""
        keys: list[bytes] = []
        operation = b""
        for index, (_key, spans) in enumerate(uses):
            for name in self._held_names(spans):
                if not keys:
                    keys = [self._setting(key) for key, _spans in uses]
                    operation = self._setting(op_type)
                last = keys[index] not in keys[index + 1 :]
                self.constants.used(name, operation, keys[index] if last else b"")

    def _setting(self, field: Field | None) -> bytes:
        """The name of an operation type or an input, ``b""`` for one longer
        than any that takes a setting."""
        if field is None or field.value > LONGEST_NAME:
            return b""
        return self.name(field)

    def _operation_part(self, field: Field, depth: int, uses: _Uses) -> Frame:
        """Walk an operation's nested block (*field* at *depth*), or look
        into the values bound to one of its inputs and add the names bound
        to *uses*."""
        if field.number == t.OPERATION_BLOCKS:
            yield self.block(field.message, depth + 1)
        elif field.number == t.OPERATION_INPUTS:
            found = self.entry(field)
            if found is not None and found.value is not None:
                yield self.argument(found.value, found.key, uses)

    def argument(self, message: Message, key: Field | None, uses: _Uses) -> Frame:
        """What is bound to an operation's input *key*: the ``Argument``
        *message*'s bindings, each a ``value``, looked into, or a ``name``
        (the last given), the names added to *uses*."""
        names = array("Q")
        for field in self.fields(message):
            if field.number != t.ARGUMENT_ARGUMENTS:
                continue
            binding = self.reader.oneof()
            for member in self.fields(field.message):
                if member.number in (t.BINDING_NAME, t.BINDING_VALUE):
                    binding.add(member)
            if binding.message is None:
                continue
            if binding.number == t.BINDING_VALUE:
                yield self.check(binding.message, 1)
            else:
                names.extend(binding.message[-1])
        uses.append((key, names))

    def _stored(
        self, message: Message, value_type: list[Message]
    ) -> tuple[int | None, Message]:
        """The ``value`` member of the ``Value`` *message* (its number,
        ``None`` for none, and its merged message); its ``type`` parts
        appended to *value_type*."""
        member = self.reader.oneof()
        kind = self.reader.parts()
        for field in self.fields(message):
            if field.number in (t.VALUE_IMMEDIATE, t.VALUE_BLOB_FILE):
                member.add(field)
            elif field.number == t.VALUE_TYPE:
                kind.add(field)
        if kind.message is not None:
            value_type.append(kind.message)
        return member.number, member.message or EMPTY

    def check(self, message: Message, depth: int) -> Frame:
        """Stop the walk when the ``Value`` *message*, or a value nested in
        it (a tuple, list or dictionary), names a blob."""
        self.check_depth(depth)
        number, stored = self._stored(message, [])
        if number == t.VALUE_BLOB_FILE:
            raise _Compressed
        if number == t.VALUE_IMMEDIATE:
            yield self.immediate(stored, depth)

    def immediate(self, message: Message, depth: int) -> Frame:
        """The values the ``ImmediateValue`` *message* holds: a tuple's or a
        list's values, a dictionary's keys and values, each looked into."""
        member = self.reader.oneof()
        for field in self.fields(message):
            if field.number in t.IMMEDIATE_MEMBERS:
                member.add(field)
        held = member.message
        if held is None or member.number not in (
            t.IMMEDIATE_TUPLE,
            t.IMMEDIATE_LIST,
            t.IMMEDIATE_DICTIONARY,
        ):
            return
        for item in self.fields(held):
            if item.number != t.CONTAINER_VALUES:
                continue
            if member.number != t.IMMEDIATE_DICTIONARY:
                yield self.check(item.message, depth + 1)
            else:
                yield from self._pair(item.message, depth + 1)

    def _pair(self, message: Message, depth: int) -> Frame:
        """Look into a dictionary's ``KeyValuePair`` *message*: its key and
        its value, each merged from its parts."""
        pair = {t.PAIR_KEY: self.reader.parts(), t.PAIR_VALUE: self.reader.parts()}
        for part in self.fields(message):
            if part.number in pair:
                pair[part.number].add(part)
        for side in pair.values():
            if side.message is not None:
                yield self.check(side.message, depth)

    def constant(self, message: Message, output: Field | None) -> Frame:
        """Note the tensor of ``Value`` *message*, a ``const``'s ``val``,
        when it holds one, an integer one by the name of its one *output*
        (``None``: none, or several); look into it for a blob when it holds
        no tensor. A value with no ``value`` holds nothing."""
        value_type: list[Message] = []
        number, stored = self._stored(message, value_type)
        if number is None:
            return
        tensor = tensor_of(self.reader, value_type[0]) if value_type else None
        if tensor is None:
            if number == t.VALUE_BLOB_FILE:
                raise _Compressed
            yield self.immediate(stored, 1)
            return
        if tensor.data_type in NO_WEIGHT_TYPES:
            return
        blob = self.blob_key(stored) if number == t.VALUE_BLOB_FILE else None
        value = tuple(part for part in message if part[0] < part[1])
        constant = Constant(tensor.elements, value, blob)
        integer = tensor.data_type in INTEGER_TYPES
        self.constants.add(constant, self._output_name(output) if integer else None)

    def _output_name(self, output: Field | None) -> bytes | None:
        """The name of an operation's *output*; ``None`` for no output, or
        a name that is absent or over the bound."""
        if output is None:
            return None
        name: Field | None = None
        for field in self.fields(output.message):
            if field.number == t.NAMED_VALUE_NAME:
                name = field
        if name is None or name.value > self.limits.max_coreml_name_bytes:
            return None
        return self.name(name) or None

    def blob(self, key: tuple[bytes, int], count: int | None) -> None:
        """Record the blob *key* of *count* elements, once; a second count
        for it makes the walk's count ambiguous."""
        if key in self.blobs:
            if self.blobs[key] != count:
                self.ambiguous = True
            return
        if len(self.blobs) >= self.limits.max_coreml_weights:
            raise LimitExceeded(
                f"more than {self.limits.max_coreml_weights} weights",
                "max_coreml_weights",
            )
        self.blobs[key] = count

    def blob_key(self, message: Message) -> tuple[bytes, int]:
        """A ``BlobFileValue``'s ``(fileName, offset)``, each the last met
        of its wire type (one of another is an unknown field)."""
        name: Field | None = None
        offset = 0
        for field in self.reader.fields(message):
            if field.number == t.BLOB_FILE_NAME and field.wire_type == LENGTH_DELIMITED:
                name = field
            elif field.number == t.BLOB_OFFSET and field.wire_type == VARINT:
                offset = field.value
        return self.name(name), offset
