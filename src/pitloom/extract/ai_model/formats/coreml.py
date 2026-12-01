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
  member is present (``identity {}``). Several members: the last wins, as
  protobuf has it, and :attr:`CoremlModel.type_members` lists them. A
  length-delimited field numbered from 200 on that the schema does not
  declare is no member (a later schema may add any field there): it never
  hides a declared member, and is listed in
  :attr:`CoremlModel.undeclared_fields`; only when no declared member is
  set is the last one reported as the model type, by number (it may be a
  member of a later schema). Both lists keep at most
  :attr:`Limits.max_coreml_type_members` numbers together; the last of
  each is kept whatever their number.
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
  passed over by a seek, never read.

Proto3 cannot tell an unset scalar from ``0`` or ``""``: such a value is
returned as ``None``. A message, even of zero length, is present. Field
numbers, wire types and the merge rule are those of
:mod:`.protobuf_wire`; a known field of an unexpected wire type is skipped
as unknown. ``userDefined`` is returned sorted by key: writers emit map
entries in no stable order. A bound of :class:`Limits` reached leaves what
it bounds unread and names itself in :attr:`CoremlModel.unread`; only
:attr:`Limits.max_coreml_work` spent outside the ML Program walk refuses
the file.

See also: :mod:`pitloom.extract.ai_model.coreml` (Pitloom's adapter).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import IO, TYPE_CHECKING, Final, NamedTuple

from . import coreml_tables as t
from ._limits import Limits
from .coreml_features import CoremlFeature, Reader, read_feature
from .coreml_program import MlProgramCount, read_ml_program
from .protobuf_wire import (
    LENGTH_DELIMITED,
    VARINT,
    Field,
    WireSource,
    as_signed,
    map_entry,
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
        model_type: The name of the last ``Type`` member set that the
            schema declares; ``None`` when none is.
        model_type_number: That member's field number; when the file sets
            no declared member, the number of its last undeclared field
            (:attr:`undeclared_fields`), whose name is unknown.
        type_members: The field number of every declared member seen, in
            file order (more than one: the file sets several, and the last
            counts).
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
            missing key or value is ``""``, a repeated key keeps its last
            value.
        functions: The function names of a multi-function model, in file
            order.
        default_function_name: ``defaultFunctionName``.
        io_function: The function whose inputs and outputs these are, when
            they come from one.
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
    io_function: str | None
    ml_program: MlProgramCount | None
    unread: tuple[str, ...]


def read_coreml(source: Buffer | IO[bytes], limits: Limits) -> CoremlModel:
    """Read a ``.mlmodel`` file's specification fields, nothing else.

    *source* is a bytes-like buffer (a memory map) or a seekable binary
    file object; it is read where a field is, never whole. Every field and
    packed element read costs a unit of :attr:`Limits.max_coreml_work`.

    Raises:
        Malformed: The file is not a well-formed protobuf message (a field
            as :mod:`.protobuf_wire` refuses it, a string that is no UTF-8).
        LimitExceeded: :attr:`Limits.max_coreml_work` is spent before the
            ML Program walk (``bound`` ``"max_coreml_work"``).
    """
    reader = Reader(WireSource(source), limits)
    spec, updatable, description, members = _top_level(reader)
    found = _Description()
    if description is not None:
        found = _read_description(reader, description)
    program = None
    if members.declared is not None and members.declared.number == t.ML_PROGRAM:
        program = read_ml_program(reader, members.declared)
    metadata = found.metadata
    member = members.declared or members.undeclared
    return CoremlModel(
        specification_version=spec,
        is_updatable=updatable,
        model_type=t.MODEL_TYPES.get(member.number) if member else None,
        model_type_number=member.number if member else None,
        type_members=tuple(members.declared_numbers),
        undeclared_fields=tuple(members.undeclared_numbers),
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


# pylint: disable-next=too-few-public-methods
class _TypeMembers:
    """The ``Type`` members of a file and the undeclared fields in their
    range: the last of each kind, and their numbers within
    :attr:`Limits.max_coreml_type_members` (both lists together)."""

    def __init__(self, reader: Reader) -> None:
        self.reader = reader
        self.declared: Field | None = None
        self.undeclared: Field | None = None
        self.declared_numbers: list[int] = []
        self.undeclared_numbers: list[int] = []

    def add(self, field: Field) -> None:
        """Note *field*, a length-delimited field numbered from 200 on."""
        if field.number in t.MODEL_TYPES:
            self.declared, numbers = field, self.declared_numbers
        else:
            self.undeclared, numbers = field, self.undeclared_numbers
        kept = len(self.declared_numbers) + len(self.undeclared_numbers)
        if kept < self.reader.limits.max_coreml_type_members:
            numbers.append(field.number)
        else:
            self.reader.unread.add("max_coreml_type_members")


def _top_level(
    reader: Reader,
) -> tuple[int | None, bool | None, Field | None, _TypeMembers]:
    """``specificationVersion``, ``isUpdatable``, the description field and
    the ``Type`` members, of the whole file."""
    whole = Field(0, LENGTH_DELIMITED, reader.source.size, 0, reader.source.size)
    spec: int | None = None
    updatable: bool | None = None
    description: Field | None = None
    members = _TypeMembers(reader)
    for field in reader.fields(whole):
        if field.wire_type == VARINT:
            if field.number == t.MODEL_SPECIFICATION_VERSION:
                spec = as_signed(field.value, 32) or None
            elif field.number == t.MODEL_IS_UPDATABLE:
                updatable = True if field.value else None
        elif field.wire_type == LENGTH_DELIMITED:
            if field.number == t.MODEL_DESCRIPTION:
                description = field
            elif field.number >= t.MODEL_TYPE_FIRST:
                members.add(field)
    return spec, updatable, description, members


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
    io_function: str | None = None


#: The fields of ``ModelDescription`` read: field number -> (name, whether
#: repeated). A repeated one is kept within ``max_coreml_features``.
_MODEL_LAYOUT: Final[Mapping[int, tuple[str, bool]]] = MappingProxyType(
    {
        t.DESCRIPTION_INPUT: ("inputs", True),
        t.DESCRIPTION_OUTPUT: ("outputs", True),
        t.DESCRIPTION_STATE: ("states", True),
        t.DESCRIPTION_TRAINING_INPUT: ("training_inputs", True),
        t.DESCRIPTION_FUNCTIONS: ("functions", True),
        t.DESCRIPTION_PREDICTED_FEATURE_NAME: ("predicted_feature_name", False),
        t.DESCRIPTION_PREDICTED_PROBABILITIES_NAME: (
            "predicted_probabilities_name",
            False,
        ),
        t.DESCRIPTION_DEFAULT_FUNCTION_NAME: ("default_function_name", False),
        t.DESCRIPTION_METADATA: ("metadata", False),
    }
)
#: The same for ``FunctionDescription``.
_FUNCTION_LAYOUT: Final[Mapping[int, tuple[str, bool]]] = MappingProxyType(
    {
        t.FUNCTION_NAME: ("name", False),
        t.FUNCTION_INPUT: ("inputs", True),
        t.FUNCTION_OUTPUT: ("outputs", True),
        t.FUNCTION_STATE: ("states", True),
        t.FUNCTION_PREDICTED_FEATURE_NAME: ("predicted_feature_name", False),
        t.FUNCTION_PREDICTED_PROBABILITIES_NAME: (
            "predicted_probabilities_name",
            False,
        ),
    }
)
_PREDICTED = ("predicted_feature_name", "predicted_probabilities_name")


def _sort_fields(
    reader: Reader, region: Field, layout: Mapping[int, tuple[str, bool]]
) -> dict[str, list[Field]]:
    """The length-delimited fields of *region* that *layout* names, by
    name: every one of a repeated field, the last of a singular one."""
    found: dict[str, list[Field]] = {}
    for field in reader.fields(region):
        entry = layout.get(field.number)
        if entry is None or field.wire_type != LENGTH_DELIMITED:
            continue
        name, repeated = entry
        kept = found.setdefault(name, [])
        if repeated:
            reader.collect(kept, field)
        else:
            kept[:] = [field]
    return found


def _one(found: dict[str, list[Field]], name: str) -> Field | None:
    """The field *name* of :func:`_sort_fields`' result, ``None`` absent."""
    kept = found.get(name)
    return kept[-1] if kept else None


def _read_description(reader: Reader, region: Field) -> _Description:
    """The ``ModelDescription`` *region*."""
    found = _sort_fields(reader, region, _MODEL_LAYOUT)
    strings = {
        name: reader.stated(_one(found, name))
        for name in (*_PREDICTED, "default_function_name")
    }
    metadata, user_defined = _read_metadata(reader, _one(found, "metadata"))
    names: list[str] = []
    default: dict[str, list[Field]] | None = None
    for function in found.get("functions", []):
        parts = _sort_fields(reader, function, _FUNCTION_LAYOUT)
        name = reader.stated(_one(parts, "name"))
        if name is None:
            continue
        names.append(name)
        if name == strings["default_function_name"]:
            default = parts
    io_function: str | None = None
    training = found.get("training_inputs", [])
    if default is not None and not (found.get("inputs") or found.get("outputs")):
        found, io_function = default, strings["default_function_name"]
        strings.update((name, reader.stated(_one(found, name))) for name in _PREDICTED)

    def features(name: str) -> tuple[CoremlFeature, ...]:
        return tuple(read_feature(reader, f) for f in found.get(name, []))

    return _Description(
        inputs=features("inputs"),
        outputs=features("outputs"),
        states=features("states"),
        training_inputs=tuple(read_feature(reader, f) for f in training),
        strings=strings,
        metadata=metadata,
        user_defined=user_defined,
        functions=tuple(names),
        io_function=io_function,
    )


def _read_metadata(
    reader: Reader, region: Field | None
) -> tuple[Mapping[str, str | None], tuple[tuple[str, str], ...]]:
    """The four strings and the sorted ``userDefined`` entries of the
    ``Metadata`` *region*."""
    if region is None:
        return {}, ()
    strings: dict[str, Field] = {}
    entries: dict[str, str] = {}
    seen = 0
    for field in reader.fields(region):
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
            key, value = map_entry(reader.source, field, reader.budget)
            key_text, value_text = reader.text(key), reader.text(value)
            if key_text is not None and value_text is not None:
                entries[key_text] = value_text
    read = {name: reader.stated(field) for name, field in strings.items()}
    return read, tuple(sorted(entries.items()))
