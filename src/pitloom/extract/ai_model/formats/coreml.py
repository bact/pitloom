# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a Core ML ``.mlmodel`` file says about itself, nothing else.

A ``.mlmodel`` is one protobuf ``CoreML.Specification.Model`` message
(proto3; field numbers in :mod:`.coreml_tables`, pinned to coremltools 9.0).
:func:`read_coreml` reads:

- ``Model``: ``specificationVersion`` (1), ``description`` (2),
  ``isUpdatable`` (10) and which member of the ``Type`` oneof is set: a
  field number the pinned ``Model.proto`` declares in it. A zero-length
  member is present (``identity {}``). The last member met is the one set;
  :attr:`CoremlModel.type_members` lists every declared member met. A
  length-delimited field numbered from 200 on that the schema does not
  declare is no member (a later schema may add any field there): it never
  hides a declared member, and is listed in
  :attr:`CoremlModel.undeclared_fields`; only when no declared member is
  set is the last one reported as the model type, by number. Both lists
  keep at most :attr:`Limits.max_coreml_type_members` numbers together.
- ``ModelDescription``: ``input``, ``output``, ``state`` and
  ``trainingInput`` (each feature's name, short description and type),
  ``predictedFeatureName``, ``predictedProbabilitiesName``, ``metadata``
  (``shortDescription``, ``versionString``, ``author``, ``license``,
  ``userDefined``) and, from specification 9, ``functions`` and
  ``defaultFunctionName``: a multi-function model leaves the top-level
  lists empty, so the default function's inputs, outputs and states are
  read in their place (``FunctionDescription`` has no ``trainingInput``).
- For an ML Program only, the shapes of its constant tensors
  (:mod:`.coreml_program`). Every other model type's weights live in
  nested layer messages, other models or the operating system: they are
  stepped over, never read.

Proto3 cannot tell an unset scalar from ``0`` or ``""``: such a value is
returned as ``None``. A message, even of zero length, is present. Field
numbers, wire types and the merge rule are those of :mod:`.protobuf_wire`
(a message given more than once is the merge of its parts; a scalar keeps
its last value); a known field of an unexpected wire type is skipped as
unknown. ``userDefined`` is returned sorted by key: writers emit map
entries in no stable order. A bound of :class:`Limits` reached leaves what
it bounds unread and names itself in :attr:`CoremlModel.unread`; only
:attr:`Limits.max_coreml_work` and
:attr:`Limits.max_coreml_message_parts` reached outside the ML Program walk
refuse the file.

See also: :mod:`pitloom.extract.ai_model.coreml` (Pitloom's adapter).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, NamedTuple

from . import coreml_tables as t
from ._limits import Limits
from .coreml_features import CoremlFeature, Reader, read_feature
from .coreml_program import MlProgramCount, read_ml_program
from .protobuf_wire import (
    LENGTH_DELIMITED,
    VARINT,
    Field,
    Message,
    Parts,
    WireSource,
    as_signed,
    whole,
)

if TYPE_CHECKING:
    import mmap

    Buffer = bytes | bytearray | memoryview | mmap.mmap

__all__ = ["CoremlFeature", "CoremlModel", "MlProgramCount", "read_coreml"]


class CoremlModel(NamedTuple):
    """What a ``.mlmodel`` file says. Every ``None`` is absent (or ``0``,
    ``""``, ``false``, which proto3 cannot tell from absent).

    Attributes:
        specification_version: ``specificationVersion`` (int32).
        is_updatable: ``True`` when ``isUpdatable`` is set.
        model_type: The name of the ``Type`` member set; ``None`` when the
            file sets none the schema declares.
        model_type_number: That member's field number; when the file sets
            no declared member, the number of its last undeclared field
            (:attr:`undeclared_fields`), whose name is unknown.
        type_members: The field number of every declared member met, in
            file order.
        undeclared_fields: The numbers of the length-delimited top-level
            fields numbered from 200 on that the schema does not declare,
            in file order.
        inputs: The inputs (the default function's for a multi-function
            model whose top-level lists are empty).
        outputs: The outputs, likewise.
        states: The state features (``state``), likewise.
        training_inputs: The training inputs (``trainingInput``), top
            level only.
        predicted_feature_name: ``predictedFeatureName``.
        predicted_probabilities_name: ``predictedProbabilitiesName``.
        short_description: ``metadata.shortDescription``.
        version_string: ``metadata.versionString``.
        author: ``metadata.author``.
        license: ``metadata.license``.
        user_defined: ``metadata.userDefined``, sorted by key; an entry's
            missing key or value is ``""``, a key met again keeps its last
            value.
        functions: The function names of a multi-function model, in file
            order.
        default_function_name: ``defaultFunctionName``.
        io_function: The index in ``description.functions`` of the
            function whose inputs and outputs these are, when they come
            from one.
        ml_program: The constant tensors of an ML Program; ``None`` for
            every other model type.
        unread: The :class:`Limits` fields whose bound left something
            unread, sorted.
    """

    specification_version: int | None
    is_updatable: bool | None
    model_type: str | None
    model_type_number: int | None
    type_members: tuple[int, ...]
    undeclared_fields: tuple[int, ...]
    inputs: tuple[CoremlFeature, ...]
    outputs: tuple[CoremlFeature, ...]
    states: tuple[CoremlFeature, ...]
    training_inputs: tuple[CoremlFeature, ...]
    predicted_feature_name: str | None
    predicted_probabilities_name: str | None
    short_description: str | None
    version_string: str | None
    author: str | None
    license: str | None
    user_defined: tuple[tuple[str, str], ...]
    functions: tuple[str, ...]
    default_function_name: str | None
    io_function: int | None
    ml_program: MlProgramCount | None
    unread: tuple[str, ...]


def read_coreml(source: Buffer, limits: Limits) -> CoremlModel:
    """Read a ``.mlmodel`` file's specification fields, nothing else.

    *source* is a bytes-like buffer (a memory map); it is read where a
    field is, never whole. Every field and packed element read costs a
    unit of :attr:`Limits.max_coreml_work`.

    Raises:
        Malformed: The file is not a well-formed protobuf message (a field
            as :mod:`.protobuf_wire` refuses it, a string that is no UTF-8).
        LimitExceeded: :attr:`Limits.max_coreml_work` is spent, or a
            message is given in more than
            :attr:`Limits.max_coreml_message_parts` parts, before the ML
            Program walk.
    """
    reader = Reader(WireSource(source), limits)
    top = _top_level(reader)
    found = _Description()
    if top.description is not None:
        found = _read_description(reader, top.description)
    program = None
    if top.members.number == t.ML_PROGRAM and top.members.message is not None:
        program = read_ml_program(reader, top.members.message)
    metadata = found.metadata
    member = top.members.number
    if member is None:
        member = top.members.undeclared
    return CoremlModel(
        specification_version=top.specification_version,
        is_updatable=top.is_updatable,
        model_type=t.MODEL_TYPES.get(member) if member is not None else None,
        model_type_number=member,
        type_members=tuple(top.members.declared_numbers),
        undeclared_fields=tuple(top.members.undeclared_numbers),
        inputs=found.inputs,
        outputs=found.outputs,
        states=found.states,
        training_inputs=found.training_inputs,
        predicted_feature_name=found.strings.get("predicted_feature_name"),
        predicted_probabilities_name=found.strings.get("predicted_probabilities_name"),
        short_description=metadata.get("short_description"),
        version_string=metadata.get("version_string"),
        author=metadata.get("author"),
        license=metadata.get("license"),
        user_defined=found.user_defined,
        functions=found.functions,
        default_function_name=found.strings.get("default_function_name"),
        io_function=found.io_function,
        ml_program=program,
        unread=tuple(sorted(reader.unread)),
    )


class _TypeMembers:
    """The ``Type`` oneof of a file and the undeclared fields in its range:
    the member set (the last met, its occurrences since merged), the last
    undeclared number, and their numbers within
    :attr:`Limits.max_coreml_type_members` (both lists together)."""

    def __init__(self, reader: Reader) -> None:
        self.reader = reader
        self._oneof = reader.oneof()
        self.undeclared: int | None = None
        self.declared_numbers: list[int] = []
        self.undeclared_numbers: list[int] = []

    @property
    def number(self) -> int | None:
        """The declared member set, ``None`` when none is."""
        return self._oneof.number

    @property
    def message(self) -> Message | None:
        """That member's message."""
        return self._oneof.message

    def add(self, field: Field) -> None:
        """Note *field*, a length-delimited field numbered from 200 on."""
        if field.number in t.MODEL_TYPES:
            self._oneof.add(field)
            numbers = self.declared_numbers
        else:
            self.undeclared, numbers = field.number, self.undeclared_numbers
        kept = len(self.declared_numbers) + len(self.undeclared_numbers)
        if kept < self.reader.limits.max_coreml_type_members:
            numbers.append(field.number)
        else:
            self.reader.unread.add("max_coreml_type_members")


class _Top(NamedTuple):
    """The top-level fields of a file."""

    specification_version: int | None
    is_updatable: bool | None
    description: Message | None
    members: _TypeMembers


def _top_level(reader: Reader) -> _Top:
    """``specificationVersion``, ``isUpdatable``, the description and the
    ``Type`` members, of the whole file."""
    spec: int | None = None
    updatable: bool | None = None
    description = reader.parts()
    members = _TypeMembers(reader)
    for field in reader.fields(whole(reader.source)):
        if field.wire_type == VARINT:
            if field.number == t.MODEL_SPECIFICATION_VERSION:
                spec = as_signed(field.value, 32) or None
            elif field.number == t.MODEL_IS_UPDATABLE:
                updatable = True if field.value else None
        elif field.wire_type == LENGTH_DELIMITED:
            if field.number == t.MODEL_DESCRIPTION:
                description.add(field)
            elif field.number >= t.MODEL_TYPE_FIRST:
                members.add(field)
    return _Top(spec, updatable, description.message, members)


class _Description(NamedTuple):
    """What :func:`_read_description` found."""

    inputs: tuple[CoremlFeature, ...] = ()
    outputs: tuple[CoremlFeature, ...] = ()
    states: tuple[CoremlFeature, ...] = ()
    training_inputs: tuple[CoremlFeature, ...] = ()
    strings: Mapping[str, str | None] = MappingProxyType({})
    metadata: Mapping[str, str | None] = MappingProxyType({})
    user_defined: tuple[tuple[str, str], ...] = ()
    functions: tuple[str, ...] = ()
    io_function: int | None = None


#: The repeated message fields of ``ModelDescription`` read, by name, each
#: kept within ``max_coreml_features``.
_MODEL_LISTS: Final[Mapping[int, str]] = MappingProxyType(
    {
        t.DESCRIPTION_INPUT: "inputs",
        t.DESCRIPTION_OUTPUT: "outputs",
        t.DESCRIPTION_STATE: "states",
        t.DESCRIPTION_TRAINING_INPUT: "training_inputs",
        t.DESCRIPTION_FUNCTIONS: "functions",
    }
)
#: Its strings read.
_MODEL_STRINGS: Final[Mapping[int, str]] = MappingProxyType(
    {
        t.DESCRIPTION_PREDICTED_FEATURE_NAME: "predicted_feature_name",
        t.DESCRIPTION_PREDICTED_PROBABILITIES_NAME: "predicted_probabilities_name",
        t.DESCRIPTION_DEFAULT_FUNCTION_NAME: "default_function_name",
    }
)
#: The same for ``FunctionDescription``.
_FUNCTION_LISTS: Final[Mapping[int, str]] = MappingProxyType(
    {
        t.FUNCTION_INPUT: "inputs",
        t.FUNCTION_OUTPUT: "outputs",
        t.FUNCTION_STATE: "states",
    }
)
_FUNCTION_STRINGS: Final[Mapping[int, str]] = MappingProxyType(
    {
        t.FUNCTION_NAME: "name",
        t.FUNCTION_PREDICTED_FEATURE_NAME: "predicted_feature_name",
        t.FUNCTION_PREDICTED_PROBABILITIES_NAME: "predicted_probabilities_name",
    }
)
_PREDICTED: Final = ("predicted_feature_name", "predicted_probabilities_name")


class _Fields(NamedTuple):
    """The fields of one message that a layout names: each list's
    elements, each string's last occurrence."""

    lists: dict[str, list[Message]]
    strings: dict[str, Field]


def _sort_fields(
    reader: Reader,
    message: Message,
    lists: Mapping[int, str],
    strings: Mapping[int, str],
    parts: Mapping[int, Parts] | None = None,
) -> _Fields:
    """The length-delimited fields of *message* that *lists* and *strings*
    name; a field of *parts* merged into its :class:`Parts`."""
    found = _Fields({name: [] for name in lists.values()}, {})
    for field in reader.fields(message):
        if field.wire_type != LENGTH_DELIMITED:
            continue
        if field.number in lists:
            reader.keep(found.lists[lists[field.number]], field.message)
        elif field.number in strings:
            found.strings[strings[field.number]] = field
        elif parts is not None and field.number in parts:
            parts[field.number].add(field)
    return found


def _features(reader: Reader, messages: list[Message]) -> tuple[CoremlFeature, ...]:
    """The ``FeatureDescription`` of each of *messages*."""
    return tuple(read_feature(reader, message) for message in messages)


def _read_description(reader: Reader, message: Message) -> _Description:
    """The ``ModelDescription`` *message*."""
    metadata_parts = reader.parts()
    found = _sort_fields(
        reader,
        message,
        _MODEL_LISTS,
        _MODEL_STRINGS,
        {t.DESCRIPTION_METADATA: metadata_parts},
    )
    strings = {
        name: reader.stated(found.strings.get(name)) for name in _MODEL_STRINGS.values()
    }
    metadata, user_defined = _read_metadata(reader, metadata_parts.message)
    names: list[str] = []
    default: tuple[int, _Fields] | None = None
    for index, function in enumerate(found.lists["functions"]):
        parts = _sort_fields(reader, function, _FUNCTION_LISTS, _FUNCTION_STRINGS)
        name = reader.stated(parts.strings.get("name"))
        if name is None:
            continue
        names.append(name)
        if name == strings["default_function_name"]:
            default = index, parts
    lists = found.lists
    io_function: int | None = None
    if default is not None and not (lists["inputs"] or lists["outputs"]):
        io_function, fields = default
        lists = {**lists, **fields.lists}
        strings.update(
            (name, reader.stated(fields.strings.get(name))) for name in _PREDICTED
        )
    return _Description(
        inputs=_features(reader, lists["inputs"]),
        outputs=_features(reader, lists["outputs"]),
        states=_features(reader, lists["states"]),
        training_inputs=_features(reader, found.lists["training_inputs"]),
        strings=strings,
        metadata=metadata,
        user_defined=user_defined,
        functions=tuple(names),
        io_function=io_function,
    )


def _map_entry(
    reader: Reader, entry: Message
) -> tuple[Field | None, Field | None] | None:
    """The key and the value of map entry *entry* whose both are strings:
    each the last met, ``None`` when absent; ``None`` for an entry whose
    key or value is of another wire type, which protobuf keeps as an
    unknown field, not as an entry of the map."""
    key: Field | None = None
    value: Field | None = None
    for field in reader.fields(entry):
        if field.number not in (t.MAP_KEY, t.MAP_VALUE):
            continue
        if field.wire_type != LENGTH_DELIMITED:
            return None
        if field.number == t.MAP_KEY:
            key = field
        else:
            value = field
    return key, value


def _read_metadata(
    reader: Reader, message: Message | None
) -> tuple[Mapping[str, str | None], tuple[tuple[str, str], ...]]:
    """The four strings and the sorted ``userDefined`` entries of the
    ``Metadata`` *message*."""
    if message is None:
        return {}, ()
    strings: dict[str, Field] = {}
    entries: dict[str, str] = {}
    seen = 0
    for field in reader.fields(message):
        if field.wire_type != LENGTH_DELIMITED:
            continue
        name = t.METADATA_STRINGS.get(field.number)
        if name is not None:
            strings[name] = field
        elif field.number == t.METADATA_USER_DEFINED:
            if seen >= reader.limits.max_coreml_user_defined:
                reader.unread.add("max_coreml_user_defined")
                continue
            seen += 1
            found = _map_entry(reader, field.message)
            if found is None:
                continue
            key_text, value_text = reader.text(found[0]), reader.text(found[1])
            if key_text is not None and value_text is not None:
                entries[key_text] = value_text
    read = {name: reader.stated(field) for name, field in strings.items()}
    return read, tuple(sorted(entries.items()))
