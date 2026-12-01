# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The protobuf wire reader, one case per check: varints, wire types, field
numbers, lengths against their region, the payload and string helpers,
packed elements, map entries, sign and zig-zag, the work budget, and a file
object read through its window.

See also: :mod:`pitloom.extract.ai_model.formats.protobuf_wire` and
``test_coreml_adversarial.py`` (the hostile corpus).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io

import pytest

from pitloom.extract.ai_model.formats import LimitExceeded, Malformed
from pitloom.extract.ai_model.formats.protobuf_wire import (
    FIXED32,
    FIXED64,
    LENGTH_DELIMITED,
    VARINT,
    Budget,
    Field,
    WireSource,
    as_signed,
    fields,
    map_entry,
    packed_varints,
    payload,
    text,
    varint,
    zigzag,
)
from tests.extract.ai_model.formats.protobuf_builders import (
    entry,
    fixed32,
    fixed64,
    key,
    lfield,
    packed,
    vfield,
)
from tests.extract.ai_model.formats.protobuf_builders import varint as encode


def _budget(limit: int = 1000) -> Budget:
    return Budget(limit, "max_test")


def _fields(data: bytes, budget: Budget | None = None) -> list[Field]:
    source = WireSource(data)
    return list(fields(source, 0, source.size, budget or _budget()))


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


def test_a_ten_byte_varint_ending_in_one_is_64_bits() -> None:
    data = b"\xff" * 9 + b"\x01"
    assert varint(WireSource(data), 0, 10) == (2**64 - 1, 10)


def test_a_varint_stops_at_its_region_not_the_file() -> None:
    data = b"\x80\x01"  # 128, two bytes
    with pytest.raises(Malformed, match="runs past"):
        varint(WireSource(data), 0, 1)


def test_each_wire_type_read_gives_its_value_and_span() -> None:
    data = vfield(1, 150) + fixed64(2, 2**40) + lfield(3, b"abc") + fixed32(4, 7)
    assert _fields(data) == [
        Field(1, VARINT, 150, 1, 3),
        Field(2, FIXED64, 2**40, 4, 12),
        Field(3, LENGTH_DELIMITED, 3, 14, 17),
        Field(4, FIXED32, 7, 18, 22),
    ]


@pytest.mark.parametrize("wire_type", [3, 4, 6, 7])
def test_groups_and_undefined_wire_types_are_refused(wire_type: int) -> None:
    with pytest.raises(Malformed, match=f"wire type {wire_type}"):
        _fields(key(1, wire_type) + b"\x00")


@pytest.mark.parametrize("number", [0, 2**29], ids=["zero", "over-2-29"])
def test_a_field_number_outside_protobufs_range_is_refused(number: int) -> None:
    with pytest.raises(Malformed, match="not a protobuf field number"):
        _fields(key(number, 0) + b"\x00")


def test_the_largest_field_number_is_read() -> None:
    assert _fields(key(2**29 - 1, 0) + b"\x05")[0].number == 2**29 - 1


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (key(1, 2) + encode(5) + b"abc", "declares 5 bytes"),
        (key(1, 1) + b"\x00" * 7, "runs past the end"),
        (key(1, 5) + b"\x00" * 3, "runs past the end"),
        (key(1, 2) + encode(2**63) + b"x", "declares"),
    ],
    ids=["length", "fixed64", "fixed32", "huge-length"],
)
def test_a_field_past_its_message_is_malformed(data: bytes, reason: str) -> None:
    with pytest.raises(Malformed, match=reason):
        _fields(data)


def test_a_nested_length_is_checked_against_its_own_message() -> None:
    """The inner field fits in the file but not in its message."""
    inner = key(1, 2) + encode(4) + b"ab"  # declares 4, message holds 2
    data = lfield(1, inner) + lfield(2, b"cdefgh")
    outer = _fields(data)[0]
    source = WireSource(data)
    with pytest.raises(Malformed, match="past the end of its message"):
        list(fields(source, outer.start, outer.end, _budget()))


def test_a_region_outside_the_source_is_malformed() -> None:
    source = WireSource(b"\x08\x01")
    with pytest.raises(Malformed, match="outside the file"):
        list(fields(source, 0, 3, _budget()))


def test_each_field_costs_one_unit_of_the_budget() -> None:
    data = vfield(1, 1) * 3
    budget = _budget(3)
    assert len(_fields(data, budget)) == 3
    assert budget.spent == 3
    with pytest.raises(LimitExceeded) as caught:
        _fields(data, _budget(2))
    assert caught.value.bound == "max_test"


def test_payload_and_text_are_capped() -> None:
    field = _fields(lfield(1, "héllo"))[0]
    source = WireSource(lfield(1, "héllo"))
    assert payload(source, field, 6, "b") == "héllo".encode()
    assert text(source, field, 6, "b") == "héllo"
    with pytest.raises(LimitExceeded) as caught:
        text(source, field, 5, "max_bound")
    assert caught.value.bound == "max_bound"


def test_a_string_that_is_no_utf8_is_malformed() -> None:
    data = lfield(1, b"\xff\xfe")
    with pytest.raises(Malformed, match="not UTF-8"):
        text(WireSource(data), _fields(data)[0], 10, "b")


def test_packed_varints_are_read_packed_and_unpacked() -> None:
    data = packed(1, [1, 300, 2**40]) + vfield(1, 9)
    source = WireSource(data)
    found = _fields(data)
    budget = _budget()
    assert packed_varints(source, found[0], budget, 10, "b") == [1, 300, 2**40]
    assert packed_varints(source, found[1], budget, 10, "b") == [9]
    assert budget.spent == 3  # one per packed element; the caller pays the key


@pytest.mark.parametrize("which", [0, 1], ids=["packed", "unpacked"])
def test_more_packed_elements_than_allowed_is_over_the_bound(which: int) -> None:
    data = packed(1, [1, 2, 3]) + vfield(1, 9)
    found = _fields(data)
    most = 2 if which == 0 else 0
    with pytest.raises(LimitExceeded) as caught:
        packed_varints(WireSource(data), found[which], _budget(), most, "max_rank")
    assert caught.value.bound == "max_rank"


def test_a_packed_element_that_runs_past_its_field_is_malformed() -> None:
    data = lfield(1, b"\x01\x80")
    with pytest.raises(Malformed, match="runs past"):
        packed_varints(WireSource(data), _fields(data)[0], _budget(), 10, "b")


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (entry(1, "k", "v"), (b"k", b"v")),
        (entry(1, None, "v"), (None, b"v")),
        (entry(1, "k", None), (b"k", None)),
        (lfield(1, lfield(1, "a") + lfield(1, "b") + lfield(2, "x")), (b"b", b"x")),
        (lfield(1, lfield(3, "z") + lfield(2, "x")), (None, b"x")),
    ],
    ids=["both", "no-key", "no-value", "key-twice-last-wins", "unknown-field"],
)
def test_a_map_entry_is_its_last_key_and_value(
    data: bytes, expected: tuple[bytes | None, bytes | None]
) -> None:
    source = WireSource(data)
    found_key, found_value = map_entry(source, _fields(data)[0], _budget())
    got = tuple(
        None if f is None else source.read(f.start, f.end)
        for f in (found_key, found_value)
    )
    assert got == expected


@pytest.mark.parametrize(
    ("value", "bits", "expected"),
    [
        (1, 32, 1),
        (2**64 - 1, 32, -1),
        (2**64 - 1, 64, -1),
        (2**32 + 5, 32, 5),  # truncated to 32 bits, as protobuf reads int32
        (2**31, 32, -(2**31)),
        (2**63 - 1, 64, 2**63 - 1),
    ],
)
def test_as_signed_reads_twos_complement(value: int, bits: int, expected: int) -> None:
    assert as_signed(value, bits) == expected


@pytest.mark.parametrize(
    ("value", "expected"), [(0, 0), (1, -1), (2, 1), (3, -2), (2**64 - 1, -(2**63))]
)
def test_zigzag_decodes_sint(value: int, expected: int) -> None:
    assert zigzag(value) == expected


class _Counting(io.BytesIO):
    """Counts the bytes and calls of every read."""

    def __init__(self, data: bytes) -> None:
        super().__init__(data)
        self.total = 0
        self.calls = 0

    def read(self, size: int | None = -1, /) -> bytes:
        data = super().read(size)
        self.total += len(data)
        self.calls += 1
        return data


def test_a_file_object_is_read_through_its_window() -> None:
    data = lfield(1, b"x" * 100) + vfield(2, 7)
    handle = _Counting(data)
    source = WireSource(handle, window=16)
    assert [f.number for f in fields(source, 0, source.size, _budget())] == [1, 2]
    assert source.read(2, 102) == b"x" * 100  # longer than the window: direct
    assert source.bytes_read == handle.total
    assert handle.total < 2 * len(data)


def test_a_file_that_shrinks_while_read_is_malformed() -> None:
    class _Short(io.BytesIO):
        def read(self, size: int | None = -1, /) -> bytes:
            return super().read(size)[:1]

    source = WireSource(_Short(vfield(1, 300)))
    with pytest.raises(Malformed, match="truncated"):
        source.read(0, 3)


def test_a_buffer_is_never_read_as_a_file() -> None:
    data = memoryview(vfield(1, 5))
    source = WireSource(data)
    assert [f.value for f in fields(source, 0, source.size, _budget())] == [5]
    assert source.bytes_read == 0
