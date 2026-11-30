# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The inputs and outputs of a Core ML model (``FeatureDescription``), and
the state of one read: the source, the work budget and the string caps.

:func:`read_feature` reads a feature's name, short description and type:
which ``FeatureType`` member is set (a zero-length one is present; an
unknown one is kept by number), a multi-array's (or a state's array's)
shape and ``dataType``, an image's size and colour space, a dictionary's
key type, a sequence's element type, and ``isOptional``. Shape
flexibility (``enumeratedShapes``, ``shapeRange``), image size ranges and
optional default values are not read.

See also: :mod:`pitloom.extract.ai_model.formats.coreml` (the caller).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from . import coreml_tables as t
from ._errors import LimitExceeded
from ._limits import Limits
from .protobuf_wire import (
    LENGTH_DELIMITED,
    VARINT,
    Budget,
    Field,
    WireSource,
    as_signed,
    fields,
    packed_varints,
    text,
)

if TYPE_CHECKING:
    from collections.abc import Iterator


class CoremlFeature(NamedTuple):
    """One input or output (``FeatureDescription``).

    Attributes:
        name: The feature's name.
        short_description: Its ``shortDescription``.
        type_name: The ``FeatureType`` member set (``multiArrayType``,
            ``imageType``, ...), ``None`` when none is or the member is
            unknown.
        type_number: That member's field number, an unknown one's too.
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
    """The source, the work budget and the string caps of one read."""

    def __init__(self, source: WireSource, limits: Limits) -> None:
        self.source = source
        self.limits = limits
        self.budget = Budget(limits.max_coreml_work, "max_coreml_work")
        self.string_bytes = 0
        self.unread: set[str] = set()

    def fields(self, region: Field) -> Iterator[Field]:
        """The fields of the message *region* (a length-delimited field)."""
        return fields(self.source, region.start, region.end, self.budget)

    def text(self, field: Field | None) -> str | None:
        """String *field*'s text, ``""`` when absent or of another wire
        type (proto3's default); ``None`` when over a string cap, which is
        then noted in :attr:`unread`."""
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
        return text(self.source, field, field.value, "max_coreml_string_bytes")

    def stated(self, field: Field | None) -> str | None:
        """String *field*'s text, ``None`` when absent, empty or over a cap."""
        return self.text(field) or None

    def collect(self, kept: list[Field], field: Field) -> None:
        """Keep *field* in *kept* within :attr:`Limits.max_coreml_features`."""
        if len(kept) < self.limits.max_coreml_features:
            kept.append(field)
        else:
            self.unread.add("max_coreml_features")


def read_feature(reader: Reader, region: Field) -> CoremlFeature:
    """The ``FeatureDescription`` *region*."""
    name: Field | None = None
    description: Field | None = None
    feature_type: Field | None = None
    for field in reader.fields(region):
        if field.wire_type != LENGTH_DELIMITED:
            continue
        if field.number == t.FEATURE_NAME:
            name = field
        elif field.number == t.FEATURE_SHORT_DESCRIPTION:
            description = field
        elif field.number == t.FEATURE_TYPE:
            feature_type = field
    feature = CoremlFeature(reader.stated(name), reader.stated(description))
    if feature_type is None:
        return feature
    return _read_feature_type(reader, feature_type, feature)


def _read_feature_type(
    reader: Reader, region: Field, feature: CoremlFeature
) -> CoremlFeature:
    """*feature* with the ``FeatureType`` *region* read into it."""
    member: Field | None = None
    optional: bool | None = None
    for field in reader.fields(region):
        if field.number == t.FEATURE_IS_OPTIONAL:
            if field.wire_type == VARINT:
                optional = True if field.value else None
        elif (
            field.wire_type == LENGTH_DELIMITED and field.number < t.FEATURE_IS_OPTIONAL
        ):
            member = field  # the oneof: the last member wins
    feature = feature._replace(optional=optional)
    if member is None:
        return feature
    feature = feature._replace(
        type_name=t.FEATURE_TYPES.get(member.number), type_number=member.number
    )
    detail = _MEMBER_READERS.get(member.number)
    return feature if detail is None else detail(reader, member, feature)


def _read_array(reader: Reader, region: Field, feature: CoremlFeature) -> CoremlFeature:
    """*feature* with the ``ArrayFeatureType`` *region*'s shape and type."""
    most = reader.limits.max_coreml_shape_rank
    shape: list[int] | None = []
    data_type: int | None = None
    for field in reader.fields(region):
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


def _read_state(reader: Reader, region: Field, feature: CoremlFeature) -> CoremlFeature:
    """*feature* with the array of the ``StateFeatureType`` *region*."""
    array = _last(reader, region, (t.STATE_ARRAY,))
    return feature if array is None else _read_array(reader, array, feature)


def _read_image(reader: Reader, region: Field, feature: CoremlFeature) -> CoremlFeature:
    """*feature* with the ``ImageFeatureType`` *region*'s size and colours."""
    values: dict[int, int] = {}
    for field in reader.fields(region):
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
    reader: Reader, region: Field, feature: CoremlFeature
) -> CoremlFeature:
    """*feature* with the ``DictionaryFeatureType`` *region*'s key type."""
    member = _last(reader, region, tuple(t.DICTIONARY_KEY_TYPES))
    if member is None:
        return feature
    return feature._replace(key_type=t.DICTIONARY_KEY_TYPES[member.number])


def _read_sequence(
    reader: Reader, region: Field, feature: CoremlFeature
) -> CoremlFeature:
    """*feature* with the ``SequenceFeatureType`` *region*'s element type."""
    member = _last(reader, region, tuple(t.SEQUENCE_TYPES))
    if member is None:
        return feature
    return feature._replace(element_type=t.SEQUENCE_TYPES[member.number])


def _last(reader: Reader, region: Field, numbers: tuple[int, ...]) -> Field | None:
    """The last length-delimited field of *region* numbered one of
    *numbers* (a oneof's member)."""
    found: Field | None = None
    for field in reader.fields(region):
        if field.wire_type == LENGTH_DELIMITED and field.number in numbers:
            found = field
    return found


_MEMBER_READERS = {
    t.FEATURE_TYPE_MULTI_ARRAY: _read_array,
    t.FEATURE_TYPE_STATE: _read_state,
    t.FEATURE_TYPE_IMAGE: _read_image,
    t.FEATURE_TYPE_DICTIONARY: _read_dictionary,
    t.FEATURE_TYPE_SEQUENCE: _read_sequence,
}
