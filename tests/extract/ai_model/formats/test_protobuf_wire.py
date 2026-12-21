# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The protobuf wire reader, one case per check: varints, keys, wire types,
lengths against their region, regions against the source, the merge of a
message given in parts, a oneof's last member, packed elements, sign, and
the work budget.

See also: :mod:`pitloom.extract.ai_model.formats.protobuf_wire` and
``test_coreml_adversarial.py`` (the hostile corpus).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.extract.ai_model.formats import LimitExceeded, Malformed
from pitloom.extract.ai_model.formats.protobuf_wire import (
    FIXED32,
    FIXED64,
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
    varint,
    whole,
)
from tests.fixtures.coreml_build import (
    fixed32,
    fixed64,
    key,
    lfield,
    packed,
    vfield,
)
from tests.fixtures.coreml_build import varint as encode


def _fields(
    data: bytes, message: Message | None = None, limit: int = 1000
) -> list[Field]:
    source = WireSource(data)
    region = whole(source) if message is None else message
    return list(fields(source, region, Budget(limit, "max_test")))


@pytest.mark.parametrize(
    "value", [0, 1, 127, 128, 300, 2**31, 2**63, 2**64 - 1], ids=str
)
def test_a_varint_round_trips(value: int) -> None:
    data = encode(value)
    assert varint(WireSource(data), 0, len(data)) == (value, len(data))


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"\xff" * 10 + b"\x01", "longer than 10 bytes"),
        (b"\xff" * 9 + b"\x02", "overflows 64 bits"),
        (b"\x80\x80", "runs past its message"),
        (b"", "runs past its message"),
    ],
    ids=["eleven-bytes", "65-bits", "cut-short", "empty"],
)
def test_a_bad_varint_is_malformed(data: bytes, reason: str) -> None:
    with pytest.raises(Malformed, match=reason):
        varint(WireSource(data), 0, len(data))


def test_a_varint_is_cut_by_its_region_not_the_source() -> None:
    data = encode(300) + b"\x00"
    with pytest.raises(Malformed, match="runs past"):
        varint(WireSource(data), 0, 1)


def test_each_wire_type_read_gives_its_value_and_span() -> None:
    data = vfield(1, 150) + fixed64(2, 7) + lfield(3, b"abc") + fixed32(4, 9)
    found = _fields(data)
    assert [(f.number, f.wire_type, f.value) for f in found] == [
        (1, VARINT, 150),
        (2, FIXED64, 7),
        (3, LENGTH_DELIMITED, 3),
        (4, FIXED32, 9),
    ]
    payload = found[2]
    assert data[payload.start : payload.end] == b"abc"
    assert payload.message == ((payload.start, payload.end),)


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (key(0, VARINT) + b"\x00", "field number 0"),
        (encode((1 << 29) << 3), "is not a protobuf field number"),
        (key(1, 3), "wire type 3"),
        (key(1, 4), "wire type 4"),
        (key(1, 6), "wire type 6"),
        (key(1, 7), "wire type 7"),
        (key(1, LENGTH_DELIMITED) + encode(5) + b"abc", "past the end"),
        (key(1, FIXED64) + b"\x00" * 7, "runs past the end"),
        (key(1, FIXED32) + b"\x00" * 3, "runs past the end"),
        (key(1, VARINT), "runs past its message"),
    ],
    ids=[
        "number-0",
        "number-2-29",
        "group-start",
        "group-end",
        "type-6",
        "type-7",
        "length-past-end",
        "fixed64-short",
        "fixed32-short",
        "varint-missing",
    ],
)
def test_a_bad_field_is_malformed(data: bytes, reason: str) -> None:
    with pytest.raises(Malformed, match=reason):
        _fields(data)


def test_the_largest_field_number_is_read() -> None:
    assert _fields(vfield((1 << 29) - 1, 1))[0].number == (1 << 29) - 1


def test_a_nested_length_is_checked_against_its_own_region() -> None:
    """The inner field claims 3 bytes; its message holds 2: caught at the
    inner level, though the file has bytes enough after it."""
    inner = key(1, LENGTH_DELIMITED) + encode(3) + b"ab"
    outer = _fields(lfield(1, inner))[0]
    with pytest.raises(Malformed, match="past the end"):
        _fields(lfield(1, inner) + b"zzzz", outer.message)


@pytest.mark.parametrize(
    "region",
    [((0, 99),), ((5, 2),), ((-1, 2),)],
    ids=["past-the-source", "reversed", "negative"],
)
def test_a_region_outside_the_source_is_malformed(region: Message) -> None:
    with pytest.raises(Malformed, match="outside the file"):
        _fields(vfield(1, 1), region)


def test_a_message_in_regions_is_read_region_after_region() -> None:
    first, second = vfield(1, 1), vfield(2, 2)
    data = first + second
    split = ((len(first), len(data)), (0, len(first)))
    assert [f.number for f in _fields(data, split)] == [2, 1]


def test_each_field_costs_one_unit_and_the_budget_is_a_hard_stop() -> None:
    data = vfield(1, 1) * 3
    budget = Budget(3, "max_test")
    source = WireSource(data)
    assert len(list(fields(source, whole(source), budget))) == 3
    assert budget.spent == 3
    with pytest.raises(LimitExceeded) as raised:
        list(fields(source, whole(source), Budget(2, "max_test")))
    assert raised.value.bound == "max_test"


def test_parts_merge_in_file_order_within_their_bound() -> None:
    a, b = lfield(1, vfield(1, 1)), lfield(1, vfield(2, 2))
    found = _fields(a + b)
    parts = Parts(2, "max_parts")
    before = parts.message
    assert before is None
    for field in found:
        parts.add(field)
    assert parts.message == tuple((f.start, f.end) for f in found)
    with pytest.raises(LimitExceeded) as raised:
        parts.add(found[0])
    assert raised.value.bound == "max_parts"


def test_a_oneof_keeps_its_last_member_and_merges_its_repeats() -> None:
    data = lfield(5, b"a") + lfield(6, b"b") + lfield(6, b"c")
    found = _fields(data)
    oneof = Oneof(4, "max_parts")
    assert (oneof.number, oneof.message) == (None, None)
    for field in found:
        oneof.add(field)
    assert oneof.number == 6
    assert oneof.message == tuple((f.start, f.end) for f in found[1:])


def test_a_member_met_again_after_another_starts_afresh() -> None:
    found = _fields(lfield(5, b"a") + lfield(6, b"b") + lfield(5, b"c"))
    oneof = Oneof(1, "max_parts")
    for field in found:
        oneof.add(field)
    assert oneof.number == 5
    assert oneof.message == ((found[2].start, found[2].end),)


def _packed(data: bytes, most: int = 8, limit: int = 100) -> list[int]:
    source = WireSource(data)
    field = _fields(data)[0]
    return packed_varints(source, field, Budget(limit, "max_test"), most, "max_n")


def test_packed_and_unpacked_elements_are_read() -> None:
    assert _packed(packed(1, [1, 300, 0])) == [1, 300, 0]
    assert _packed(vfield(1, 7)) == [7]
    assert not _packed(packed(1, []))


@pytest.mark.parametrize(
    ("data", "most", "limit", "bound"),
    [
        (packed(1, [1, 2, 3]), 2, 100, "max_n"),
        (vfield(1, 1), 0, 100, "max_n"),
        (packed(1, [1, 2, 3]), 8, 2, "max_test"),
    ],
    ids=["over-most", "unpacked-over-most", "over-budget"],
)
def test_packed_elements_are_bounded(
    data: bytes, most: int, limit: int, bound: str
) -> None:
    with pytest.raises(LimitExceeded) as raised:
        _packed(data, most, limit)
    assert raised.value.bound == bound


def test_a_packed_element_cut_short_is_malformed() -> None:
    with pytest.raises(Malformed, match="runs past"):
        _packed(lfield(1, b"\x80"))


@pytest.mark.parametrize(
    ("value", "bits", "expected"),
    [
        (5, 32, 5),
        (2**64 - 1, 32, -1),
        (2**64 - 1, 64, -1),
        (2**31, 32, -(2**31)),
        (2**32 + 3, 32, 3),
        (2**63 - 1, 64, 2**63 - 1),
    ],
    ids=["small", "minus-one-32", "minus-one-64", "int32-min", "truncated", "max64"],
)
def test_a_varint_is_signed_as_protobuf_reads_it(
    value: int, bits: int, expected: int
) -> None:
    assert as_signed(value, bits) == expected


def test_a_memory_view_is_read_without_a_copy_of_the_whole() -> None:
    data = bytearray(vfield(1, 1) + lfield(2, b"xyz"))
    found = _fields(bytes(memoryview(data)))
    assert WireSource(memoryview(data)).read(found[1].start, found[1].end) == b"xyz"
