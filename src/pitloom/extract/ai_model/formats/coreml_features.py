# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The inputs and outputs of a Core ML model (``FeatureDescription``), and
the state of one read: the source, the work budget and the string caps.

:func:`read_feature` reads a feature's name, short description and type:
which ``FeatureType`` member is set (a zero-length one is present; a field
number the schema does not declare is kept by number when no declared
member is set), a multi-array's (or a state's array's) shape and
``dataType``, an image's size and colour space, a dictionary's key type, a
sequence's element type, and ``isOptional``. Shape flexibility
(``enumeratedShapes``, ``shapeRange``), image size ranges and optional
default values are not read. A message given in several parts is read as
their merge (:mod:`.protobuf_wire`).

See also: :mod:`pitloom.extract.ai_model.formats.coreml` (the caller).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, NamedTuple, TypeVar

from . import coreml_tables as t
from ._errors import LimitExceeded, Malformed
from ._limits import Limits
from .protobuf_wire import (
    LENGTH_DELIMITED,
    VARINT,
    Budget,
    Field,
    Message,
    Oneof,
    Parts,
    WireSource,
    as_signed,
    fields,
    packed_varints,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

__all__ = ["CoremlFeature", "Reader", "read_feature"]

_T = TypeVar("_T")

#: The bound of a message given in more parts than a read merges.
PARTS_BOUND: Final = "max_coreml_message_parts"


class CoremlFeature(NamedTuple):
    """One input or output (``FeatureDescription``).

    Attributes:
        name: The feature's name.
        short_description: Its ``shortDescription``.
        type_name: The ``FeatureType`` member set (``multiArrayType``,
            ``imageType``, ...), ``None`` when none is.
        type_number: That member's field number; with no member set, the
            number of the last field the schema does not declare, if any.
        data_type: A multi-array's (or a state's array's) ``dataType``
            value (:data:`.coreml_tables.ARRAY_DATA_TYPES`).
        shape: A multi-array's (or a state's array's) default shape, as
            stored (0 marks a flexible dimension in some files).
        image_width: An image's width.
        image_height: An image's height.
        color_space: An image's ``colorSpace`` value
            (:data:`.coreml_tables.COLOR_SPACES`).
        key_type: A dictionary's key type member (``int64KeyType``,
            ``stringKeyType``).
        element_type: A sequence's element type member (``int64Type``,
            ``stringType``).
        optional: ``True`` when ``isOptional`` is set.
    """

    name: str | None = None
    short_description: str | None = None
    type_name: str | None = None
    type_number: int | None = None
    data_type: int | None = None
    shape: tuple[int, ...] | None = None
    image_width: int | None = None
    image_height: int | None = None
    color_space: int | None = None
    key_type: str | None = None
    element_type: str | None = None
    optional: bool | None = None


class Reader:
    """The source, the work budget and the string caps of one read.

    Attributes:
        unread: The :class:`Limits` fields whose bound left something
            unread.
    """

    def __init__(self, source: WireSource, limits: Limits) -> None:
        self.source = source
        self.limits = limits
        self.budget = Budget(limits.max_coreml_work, "max_coreml_work")
        self.string_bytes = 0
        self.unread: set[str] = set()

    def fields(self, message: Message) -> Iterator[Field]:
        """The fields of *message*."""
        return fields(self.source, message, self.budget)

    def parts(self) -> Parts:
        """A singular message field's occurrences, to merge."""
        return Parts(self.limits.max_coreml_message_parts, PARTS_BOUND)

    def oneof(self) -> Oneof:
        """A oneof of message members."""
        return Oneof(self.limits.max_coreml_message_parts, PARTS_BOUND)

    def text(self, field: Field | None) -> str | None:
        """String *field*'s text, ``""`` when absent or of another wire
        type (proto3's default); ``None`` when over a string cap, which is
        then noted in :attr:`unread`.

        Raises:
            Malformed: Not UTF-8, as protobuf requires of a ``string``.
        """
        if field is None or field.wire_type != LENGTH_DELIMITED:
            return ""
        limits = self.limits
        if field.value > limits.max_coreml_string_bytes:
            self.unread.add("max_coreml_string_bytes")
            return None
        if self.string_bytes + field.value > limits.max_coreml_total_string_bytes:
            self.unread.add("max_coreml_total_string_bytes")
            return None
        self.string_bytes += field.value
        data = self.source.read(field.start, field.end)
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise Malformed(f"field {field.number} is not UTF-8") from exc

    def stated(self, field: Field | None) -> str | None:
        """String *field*'s text, ``None`` when absent, empty or over a cap."""
        return self.text(field) or None

    def keep(self, kept: list[_T], item: _T) -> None:
        """Keep *item* in *kept* within :attr:`Limits.max_coreml_features`."""
        if len(kept) < self.limits.max_coreml_features:
            kept.append(item)
        else:
            self.unread.add("max_coreml_features")


def read_feature(reader: Reader, message: Message) -> CoremlFeature:
    """The ``FeatureDescription`` *message*."""
    name: Field | None = None
    description: Field | None = None
    feature_type = reader.parts()
    for field in reader.fields(message):
        if field.wire_type != LENGTH_DELIMITED:
            continue
        if field.number == t.FEATURE_NAME:
            name = field
        elif field.number == t.FEATURE_SHORT_DESCRIPTION:
            description = field
        elif field.number == t.FEATURE_TYPE:
            feature_type.add(field)
    feature = CoremlFeature(reader.stated(name), reader.stated(description))
    found = feature_type.message
    return feature if found is None else _read_feature_type(reader, found, feature)


def _read_feature_type(
    reader: Reader, message: Message, feature: CoremlFeature
) -> CoremlFeature:
    """*feature* with the ``FeatureType`` *message* read into it."""
    member = reader.oneof()
    undeclared: int | None = None
    optional: bool | None = None
    for field in reader.fields(message):
        if field.number == t.FEATURE_IS_OPTIONAL:
            if field.wire_type == VARINT:
                optional = True if field.value else None
        elif field.wire_type == LENGTH_DELIMITED:
            if field.number in t.FEATURE_TYPES:
                member.add(field)
            elif field.number < t.FEATURE_IS_OPTIONAL:
                undeclared = field.number
    feature = feature._replace(optional=optional)
    found = member.message
    if member.number is None or found is None:
        return feature._replace(type_number=undeclared)
    feature = feature._replace(
        type_name=t.FEATURE_TYPES[member.number], type_number=member.number
    )
    detail = _MEMBER_READERS.get(member.number)
    return feature if detail is None else detail(reader, found, feature)


def _read_array(
    reader: Reader, message: Message, feature: CoremlFeature
) -> CoremlFeature:
    """*feature* with the ``ArrayFeatureType`` *message*'s shape and type."""
    most = reader.limits.max_coreml_shape_rank
    shape: list[int] | None = []
    data_type: int | None = None
    for field in reader.fields(message):
        if field.number == t.ARRAY_DATA_TYPE and field.wire_type == VARINT:
            data_type = as_signed(field.value, 32) or None
        elif field.number == t.ARRAY_SHAPE and field.wire_type in (
            VARINT,
            LENGTH_DELIMITED,
        ):
            if shape is None:
                continue
            try:
                values = packed_varints(
                    reader.source,
                    field,
                    reader.budget,
                    most - len(shape),
                    "max_coreml_shape_rank",
                )
            except LimitExceeded as exc:
                if exc.bound != "max_coreml_shape_rank":
                    raise
                reader.unread.add(exc.bound)
                shape = None
                continue
            shape += (as_signed(value, 64) for value in values)
    return feature._replace(data_type=data_type, shape=tuple(shape) if shape else None)


def _read_state(
    reader: Reader, message: Message, feature: CoremlFeature
) -> CoremlFeature:
    """*feature* with the array of the ``StateFeatureType`` *message*."""
    array = reader.parts()
    for field in reader.fields(message):
        if field.wire_type == LENGTH_DELIMITED and field.number == t.STATE_ARRAY:
            array.add(field)
    found = array.message
    return feature if found is None else _read_array(reader, found, feature)


def _read_image(
    reader: Reader, message: Message, feature: CoremlFeature
) -> CoremlFeature:
    """*feature* with the ``ImageFeatureType`` *message*'s size and colours."""
    values: dict[int, int] = {}
    for field in reader.fields(message):
        if field.wire_type == VARINT and field.number in (
            t.IMAGE_WIDTH,
            t.IMAGE_HEIGHT,
            t.IMAGE_COLOR_SPACE,
        ):
            bits = 32 if field.number == t.IMAGE_COLOR_SPACE else 64
            values[field.number] = as_signed(field.value, bits)
    return feature._replace(
        image_width=values.get(t.IMAGE_WIDTH) or None,
        image_height=values.get(t.IMAGE_HEIGHT) or None,
        color_space=values.get(t.IMAGE_COLOR_SPACE) or None,
    )


def _read_dictionary(
    reader: Reader, message: Message, feature: CoremlFeature
) -> CoremlFeature:
    """*feature* with the ``DictionaryFeatureType`` *message*'s key type."""
    member = _last_member(reader, message, t.DICTIONARY_KEY_TYPES)
    if member is None:
        return feature
    return feature._replace(key_type=t.DICTIONARY_KEY_TYPES[member])


def _read_sequence(
    reader: Reader, message: Message, feature: CoremlFeature
) -> CoremlFeature:
    """*feature* with the ``SequenceFeatureType`` *message*'s element type."""
    member = _last_member(reader, message, t.SEQUENCE_TYPES)
    if member is None:
        return feature
    return feature._replace(element_type=t.SEQUENCE_TYPES[member])


def _last_member(
    reader: Reader, message: Message, numbers: Mapping[int, str]
) -> int | None:
    """The number of the last length-delimited field of *message* that is
    one of *numbers* (a oneof's members): the member set."""
    found: int | None = None
    for field in reader.fields(message):
        if field.wire_type == LENGTH_DELIMITED and field.number in numbers:
            found = field.number
    return found


_MEMBER_READERS: Final = {
    t.FEATURE_TYPE_MULTI_ARRAY: _read_array,
    t.FEATURE_TYPE_STATE: _read_state,
    t.FEATURE_TYPE_IMAGE: _read_image,
    t.FEATURE_TYPE_DICTIONARY: _read_dictionary,
    t.FEATURE_TYPE_SEQUENCE: _read_sequence,
}
