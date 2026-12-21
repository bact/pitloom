# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The bounded FlatBuffer view: one case per check, on buffers laid out by
hand (every offset written as a test sees it).

See also: :mod:`pitloom.extract.ai_model.formats.flatbuffers` and
``test_tflite_adversarial.py`` (hostile TensorFlow Lite files).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import struct

import pytest

from pitloom.extract.ai_model.formats import LimitExceeded, Malformed
from pitloom.extract.ai_model.formats.flatbuffers import (
    I32,
    KNOWN_FIELDS,
    TABLE_COST,
    U32,
    Budget,
    DeclaredBeyondFile,
    FlatBuffer,
    Vector,
)

_BIG = 1 << 20


def _view(data: bytes, limit: int = _BIG) -> FlatBuffer:
    return FlatBuffer(data, Budget(limit, "max_tflite_read_bytes"))


def _table(fields: bytes, slots: tuple[int, ...]) -> bytes:
    """A root uoffset and identifier ``TEST``, a vtable at 8 of *slots*,
    then the table (its soffset back to 8) holding *fields*."""
    vtable = struct.pack(f"<HH{len(slots)}H", 4 + 2 * len(slots), 4, *slots)
    vtable += bytes(-len(vtable) % 4)
    table_at = 8 + len(vtable)
    return (
        struct.pack("<I", table_at)
        + b"TEST"
        + vtable
        + struct.pack("<i", table_at - 8)
        + fields
    )


def test_a_scalar_is_read_at_any_alignment() -> None:
    assert _view(b"\x00\x2a\x00\x00\x00").read(U32, 1) == 42


@pytest.mark.parametrize("pos", [-1, 2, 5], ids=["before", "straddling", "past"])
def test_a_read_outside_the_view_is_malformed(pos: int) -> None:
    with pytest.raises(Malformed, match="run past the end"):
        _view(bytes(5)).read(U32, pos)


def test_a_nested_view_refuses_bytes_outside_its_range() -> None:
    nested = FlatBuffer(bytes(16), Budget(_BIG, "b"), lo=4, hi=12)
    assert nested.read(U32, 8) == 0
    for pos in (0, 12):
        with pytest.raises(Malformed):
            nested.read(U32, pos)


def test_every_byte_read_is_charged_and_the_budget_bounds_them() -> None:
    view = _view(bytes(8), limit=6)
    view.read(U32, 0)
    assert view.budget.spent == 4
    with pytest.raises(LimitExceeded) as raised:
        view.read(U32, 4)
    assert raised.value.bound == "max_tflite_read_bytes"


def test_an_offset_of_zero_leads_to_itself() -> None:
    with pytest.raises(Malformed, match="leads to itself"):
        _view(bytes(8)).follow(0)


def test_an_offset_past_the_end_is_malformed() -> None:
    with pytest.raises(Malformed, match="leads past the end"):
        _view(struct.pack("<I", 8) + bytes(4)).follow(0)


@pytest.mark.parametrize(
    "offset", [0xFFFF_FFFC, 0x8000_0000], ids=["minus-4", "minus-2gib"]
)
def test_an_offset_written_as_backward_leads_past_the_end(offset: int) -> None:
    """A ``uoffset`` is unsigned: a value meant as negative is huge."""
    with pytest.raises(Malformed, match="past the end"):
        _view(struct.pack("<I", offset) + bytes(12)).follow(0)


def test_the_root_needs_its_identifier() -> None:
    data = _table(b"", ())
    assert _view(data).root(b"TEST").pos == 12
    with pytest.raises(Malformed, match="identifier is not TFL3"):
        _view(data).root(b"TFL3")


def test_a_buffer_too_short_for_a_root_is_malformed() -> None:
    with pytest.raises(Malformed):
        _view(b"\x08\x00\x00\x00TE").root(b"TEST")


def test_a_table_reads_its_fields_by_id() -> None:
    data = _table(struct.pack("<I", 7), (4,))
    root = _view(data).root(b"TEST")
    assert root.scalar(0, U32) == 7
    assert root.slot(1) is None  # past the vtable: left out
    assert root.scalar(1, U32, 9) == 9  # the default


def test_a_slot_of_zero_is_a_field_left_out() -> None:
    root = _view(_table(bytes(4), (0, 4))).root(b"TEST")
    assert root.slot(0) is None
    assert root.slot(1) == root.pos + 4


def test_a_field_id_past_the_known_ones_is_never_read() -> None:
    slots = tuple(range(4, 4 + 2 * (KNOWN_FIELDS + 2), 2))
    root = _view(_table(bytes(64), slots)).root(b"TEST")
    assert len(root.slots) == KNOWN_FIELDS
    assert root.slot(KNOWN_FIELDS) is None


def test_a_vtable_after_its_table_is_read() -> None:
    """A negative soffset: the vtable comes after the table (every
    ``Buffer`` table of a converter's file)."""
    data = struct.pack("<I", 8) + b"TEST" + struct.pack("<i", -8) + bytes(4)
    data += struct.pack("<HHH", 6, 8, 4)
    assert _view(data).root(b"TEST").slots == (4,)


@pytest.mark.parametrize("size", [0, 2, 5], ids=["zero", "under-4", "odd"])
def test_a_vtable_of_a_bad_size_is_malformed(size: int) -> None:
    data = struct.pack("<I", 12) + b"TEST" + struct.pack("<HH", size, 4)
    data += struct.pack("<i", 4) + bytes(8)
    with pytest.raises(Malformed, match="has size"):
        _view(data).root(b"TEST")


def test_a_vtable_running_past_the_end_is_malformed() -> None:
    data = struct.pack("<I", 12) + b"TEST" + struct.pack("<HH", 40, 4)
    data += struct.pack("<i", 4)
    with pytest.raises(Malformed):
        _view(data).root(b"TEST")


def test_a_soffset_leading_outside_the_view_is_malformed() -> None:
    data = struct.pack("<I", 8) + b"TEST" + struct.pack("<i", 1 << 30) + bytes(4)
    with pytest.raises(Malformed):
        _view(data).root(b"TEST")


def test_opening_a_table_costs_its_slots_and_the_table_cost() -> None:
    view = _view(_table(bytes(8), (4, 8)))
    view.root(b"TEST")
    # identifier 4, root offset 4, soffset 4, vtable size 2, two slots 4
    assert view.budget.spent == 4 + 4 + 4 + 2 + 4 + TABLE_COST


def _vector(count: int, body: bytes) -> FlatBuffer:
    return _view(struct.pack("<I", count) + body)


def test_a_vector_gives_its_start_and_length() -> None:
    assert _vector(2, bytes(8)).vector_at(0, 4, 10, "b") == Vector(4, 2)


@pytest.mark.parametrize("count", [3, 2**32 - 1], ids=["one-past", "u32-max"])
def test_a_vector_declared_past_the_end_is_refused(count: int) -> None:
    with pytest.raises(DeclaredBeyondFile) as raised:
        _vector(count, bytes(8)).vector_at(0, 4, 2**40, "b")
    assert raised.value.count == count


def test_a_vector_over_its_bound_is_a_limit() -> None:
    with pytest.raises(LimitExceeded) as raised:
        _vector(2, bytes(8)).vector_at(0, 4, 1, "max_tflite_tensors")
    assert raised.value.bound == "max_tflite_tensors"


def test_a_vector_of_scalars_is_read_and_charged() -> None:
    view = _vector(2, struct.pack("<ii", -1, 7))
    vector = view.vector_at(0, 4, 2, "b")
    assert view.scalars(vector, I32) == (-1, 7)
    assert view.budget.spent == 4 + 8


def test_a_vector_of_tables_follows_each_element() -> None:
    data = _table(b"", ())
    view = _view(struct.pack("<I", 1) + struct.pack("<I", 8) + data[8:])
    # one element, its uoffset at 4 leading 8 on, to the table at 12
    assert view.table_in(Vector(4, 1), 0).pos == 12


def _string(length: int, body: bytes) -> FlatBuffer:
    return _view(struct.pack("<I", length) + body)


def test_a_string_is_its_utf8_bytes_before_the_nul() -> None:
    assert _string(3, "né\0".encode()).string_at(0, 9, "b") == "né"


def test_a_string_without_its_nul_is_malformed() -> None:
    with pytest.raises(Malformed, match="NUL"):
        _string(2, b"abc").string_at(0, 9, "b")


def test_a_string_whose_nul_is_past_the_end_is_malformed() -> None:
    with pytest.raises(Malformed, match="runs past the end"):
        _string(3, b"abc").string_at(0, 9, "b")


def test_a_string_of_invalid_utf8_is_malformed() -> None:
    with pytest.raises(Malformed, match="not UTF-8"):
        _string(2, b"\xff\xfe\0").string_at(0, 9, "b")


def test_a_string_of_an_encoded_surrogate_is_malformed() -> None:
    with pytest.raises(Malformed, match="not UTF-8"):
        _string(3, b"\xed\xa0\x80\0").string_at(0, 9, "b")


def test_a_string_over_its_bound_is_a_limit() -> None:
    with pytest.raises(LimitExceeded) as raised:
        _string(3, b"abc\0").string_at(0, 2, "max_tflite_string_bytes")
    assert raised.value.bound == "max_tflite_string_bytes"


def test_a_string_of_u32_max_bytes_is_malformed_not_allocated() -> None:
    with pytest.raises(Malformed):
        _string(2**32 - 1, b"abc\0").string_at(0, 2**40, "b")
