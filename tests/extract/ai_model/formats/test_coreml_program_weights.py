# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ML Program walk and weights it does not count: a ``constexpr_``
operation or a blob reference anywhere but in a ``const`` operation's
``val`` stops the count (each place ``MIL.proto`` lets a value stand), the
three real coremltools files, and the names the walk reads, bounded in
bytes read and in memory.

See also: :mod:`pitloom.extract.ai_model.formats.coreml_program` and
``test_coreml_program.py`` (the count's rules).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import tracemalloc

import pytest

from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.formats.coreml import read_coreml
from pitloom.extract.ai_model.formats.coreml_program import MlProgramCount
from tests.extract.ai_model.formats.protobuf_builders import (
    COREML_FIXTURES,
    const,
    description,
    entry,
    function,
    lfield,
    metadata,
    ml_program,
    model,
    tensor_type,
    vfield,
)

pytestmark = pytest.mark.platform  # reads fixture files, a file object

_W = "@model_path/weights/weight.bin"
#: A ``Value`` naming a blob, and one stored in the model file.
_BLOB = lfield(2, tensor_type(16)) + lfield(5, lfield(1, _W) + vfield(2, 64))
_IMMEDIATE = lfield(2, tensor_type(2)) + lfield(3, lfield(1, b""))


def _count(member: bytes, limits: Limits | None = None) -> MlProgramCount:
    found = read_coreml(model(member), limits or Limits()).ml_program
    assert found is not None
    return found


def _op(
    op_type: str,
    attributes: dict[str, bytes] | None = None,
    inputs: dict[str, list[bytes]] | None = None,
) -> bytes:
    """An ``Operation`` of *op_type*: *attributes* (key -> ``Value``) and
    *inputs* (name -> its ``Argument.Binding`` messages)."""
    body = lfield(1, op_type)
    for name, bindings in (inputs or {}).items():
        body += entry(2, name, b"".join(lfield(1, b) for b in bindings))
    for key, value in (attributes or {}).items():
        body += entry(5, key, value)
    return lfield(3, body)


def _bound(value: bytes) -> bytes:
    """An ``Argument.Binding`` holding *value*."""
    return lfield(2, value)


def _held(member: int, *values: bytes) -> bytes:
    """A ``Value`` whose ``immediateValue`` is a tuple (2), list (3) or
    dictionary (4) of *values*."""
    if member == 4:
        pairs = b"".join(
            lfield(1, lfield(1, _IMMEDIATE) + lfield(2, v)) for v in values
        )
        return lfield(3, lfield(4, pairs))
    return lfield(3, lfield(member, b"".join(lfield(1, v) for v in values)))


_PLAIN = const(tensor_type(4, 2), blob=(_W, 128))


@pytest.mark.parametrize(
    "operation_bytes",
    [
        _op("constexpr_lut_to_dense", {"lut": _BLOB, "indices": _BLOB}),
        _op("constexpr_blockwise_shift_scale", inputs={"data": [_bound(_BLOB)]}),
        _op("constexpr_affine_dequantize"),
        _op("const", {"val": _IMMEDIATE, "extra": _BLOB}),
        _op("add", {"val": _BLOB}),
        _op("linear", inputs={"weight": [_bound(_BLOB)]}),
        _op("concat", inputs={"values": [lfield(1, "x"), _bound(_BLOB)]}),
        _op("linear", {"x": _held(2, _IMMEDIATE, _BLOB)}),
        _op("linear", {"x": _held(3, _held(2, _BLOB))}),
        _op("linear", {"x": _held(4, _BLOB)}),
    ],
    ids=[
        "constexpr-attributes",
        "constexpr-inputs",
        "constexpr-no-value",
        "const-other-attribute",
        "val-of-another-operation",
        "input-binding",
        "second-binding",
        "in-a-tuple",
        "in-a-list-in-a-tuple",
        "in-a-dictionary",
    ],
)
def test_weights_outside_a_const_val_stop_the_count(operation_bytes: bytes) -> None:
    found = _count(ml_program(_PLAIN, operation_bytes))
    assert found.weights_outside_const and found.unread is None
    assert found.blob_shapes == found.immediate_shapes == ()
    assert found.blob_files == ()


@pytest.mark.parametrize(
    "operation_bytes",
    [
        _op(
            "linear", {"name": _IMMEDIATE}, {"x": [lfield(1, "a"), _bound(_IMMEDIATE)]}
        ),
        lfield(3, lfield(1, "constexpr_lut_to_dense") + lfield(1, "add")),
        _op("constexpr"),
        _op("const_", {"val": _IMMEDIATE}),
        _op("linear", {"x": _held(2, _IMMEDIATE)}),
    ],
    ids=[
        "immediates-only",
        "type-last-wins",
        "no-underscore",
        "not-const",
        "immediate-tuple",
    ],
)
def test_what_names_no_weights_outside_leaves_the_count(operation_bytes: bytes) -> None:
    found = _count(ml_program(_PLAIN, operation_bytes))
    assert not found.weights_outside_const
    assert found.blob_shapes == ((4, 2),)


def _with_attribute(where: str) -> bytes:
    """An ML Program of one ``const``, a blob named in the attributes of its
    block, its function or the program."""
    block = _PLAIN + (entry(4, "w", _BLOB) if where == "block" else b"")
    body = function({"CoreML5": block})
    if where == "function":
        body += entry(4, "w", _BLOB)
    program = vfield(1, 1) + entry(2, "main", body)
    if where == "program":
        program += entry(4, "w", _BLOB)
    return lfield(502, program)


@pytest.mark.parametrize("where", ["block", "function", "program"])
def test_a_blob_in_any_attributes_map_stops_the_count(where: str) -> None:
    assert _count(_with_attribute(where)).weights_outside_const
    assert not _count(_with_attribute("none")).weights_outside_const


def test_a_value_nested_too_deep_stops_the_count_at_the_bound() -> None:
    value = _BLOB
    for _ in range(20):
        value = _held(3, value)
    found = _count(ml_program(_PLAIN, _op("linear", {"x": value})))
    assert (found.unread, found.weights_outside_const) == ("max_coreml_nesting", False)


@pytest.mark.parametrize(
    ("name", "blobs", "outside"),
    [
        ("linear-ml-program.mlmodel", ((128, 64), (128,)), False),
        ("linear-ml-program-palettised.mlmodel", (), True),
        ("linear-ml-program-quantised-ios18.mlmodel", (), True),
    ],
    ids=["plain", "palettised", "quantised-ios18"],
)
def test_the_real_linear_programs(
    name: str, blobs: tuple[tuple[int, ...], ...], outside: bool
) -> None:
    """coremltools 9.0's output (``generate_fixtures.py``): 8,320 parameters
    plain; palettised (iOS 16: the data are attributes of a
    ``constexpr_lut_to_dense``) or quantised (iOS 18: inline input bindings
    of a ``constexpr_blockwise_shift_scale``) the ``const`` left is the bias
    alone (128), which is no count."""
    path = COREML_FIXTURES / name
    if not path.is_file():
        pytest.skip(f"{name} is not on disk")
    found = read_coreml(path.read_bytes(), Limits()).ml_program
    assert found is not None
    assert (found.blob_shapes, found.weights_outside_const) == (blobs, outside)


# -- The names the walk reads -------------------------------------------------


class _Counted(io.BytesIO):
    """A file object that counts the bytes read from it."""

    def __init__(self, data: bytes) -> None:
        super().__init__(data)
        self.taken = 0

    def read(self, size: int | None = -1, /) -> bytes:
        data = super().read(size)
        self.taken += len(data)
        return data


def _read_counted(data: bytes, limits: Limits | None = None) -> tuple[object, int, int]:
    """The ML Program of *data* read from a file object, the bytes read and
    the peak memory traced while reading."""
    source = _Counted(data)
    tracemalloc.start()
    try:
        found = read_coreml(source, limits or Limits()).ml_program
        _now, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return found, source.taken, peak


_MIB = 1 << 20


def test_long_operation_types_are_not_read() -> None:
    """Eight operations of a 1 MiB type: none is read (none is as long as
    ``const`` or holds the ``constexpr_`` prefix in its first bytes)."""
    ops = b"".join(lfield(3, lfield(1, b"x" * _MIB)) for _ in range(8))
    found, taken, peak = _read_counted(model(ml_program(ops, _PLAIN)))
    assert isinstance(found, MlProgramCount) and found.blob_shapes == ((4, 2),)
    assert taken < 8 * 2 * 65_536 + 65_536  # a 64 KiB window per field
    assert peak < _MIB


def test_an_operation_type_longer_than_a_string_is_no_bound() -> None:
    """One type of 1.1 MiB, longer than the string cap: the count stands
    (it cannot be ``const``)."""
    found = _count(ml_program(lfield(3, lfield(1, b"y" * (_MIB + _MIB // 10))), _PLAIN))
    assert (found.unread, found.blob_shapes) == (None, ((4, 2),))


def test_long_blob_file_names_end_the_count_unread() -> None:
    ops = b"".join(
        const(tensor_type(2), blob=(b"%03d" % i + b"n" * _MIB, i)) for i in range(4)
    )
    found, taken, peak = _read_counted(model(ml_program(ops)))
    assert isinstance(found, MlProgramCount)
    assert (found.unread, found.blob_shapes) == ("max_coreml_name_bytes", ())
    assert taken < 8 * 65_536
    assert peak < _MIB


def test_a_long_block_key_beside_the_named_one_is_not_read() -> None:
    blocks = {"CoreML5": _PLAIN, "k" * _MIB: const(tensor_type(9))}
    member = lfield(502, vfield(1, 1) + entry(2, "main", function(blocks)))
    found, taken, _peak = _read_counted(model(member))
    assert isinstance(found, MlProgramCount)
    assert (found.blob_shapes, found.immediate_shapes) == (((4, 2),), ())
    assert taken < 4 * 65_536


def test_an_opset_over_the_name_cap_ends_the_count() -> None:
    blocks = {"CoreML5": _PLAIN}
    member = lfield(502, vfield(1, 1) + entry(2, "main", function(blocks, "o" * 9)))
    found = _count(member, Limits(max_coreml_name_bytes=8))
    assert found.unread == "max_coreml_name_bytes"


def test_the_names_read_share_the_string_budget_with_the_description() -> None:
    """The walk reads 56 bytes of names (``main``, ``CoreML5`` twice,
    ``const``, ``val``, a 30-byte blob name): within 60 alone, over it
    after a 20-byte ``author``."""
    program = ml_program(const(tensor_type(2), blob=("w" * 30, 0)))
    limits = Limits(max_coreml_total_string_bytes=60)
    alone = read_coreml(model(program), limits).ml_program
    assert alone is not None and alone.unread is None
    data = model(description(metadata(lfield(3, "a" * 20))), program)
    shared = read_coreml(data, limits).ml_program
    assert shared is not None and shared.unread == "max_coreml_total_string_bytes"


@pytest.mark.parametrize("key", [lfield(1, b""), b""], ids=["empty", "absent"])
def test_an_empty_opset_names_the_block_whose_key_is_empty(key: bytes) -> None:
    """proto3: an absent string is ``""``, so an empty ``opset`` names a
    block whose key is empty or left out, and no other block is walked."""
    named = lfield(3, key + lfield(2, _PLAIN))
    other = entry(3, "CoreML6", const(tensor_type(9)))
    body = lfield(2, b"") + named + other
    member = lfield(502, vfield(1, 1) + entry(2, "main", body))
    found = _count(member)
    assert (found.blob_shapes, found.immediate_shapes) == (((4, 2),), ())
