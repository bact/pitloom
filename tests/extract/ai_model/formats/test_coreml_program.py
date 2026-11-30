# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ML Program walk of the Core ML reader, one case per rule: each blob
once, immediate values as stored, the active block specialization, nested
blocks, the shapes, what is no constant tensor, and each bound.

See also: :mod:`pitloom.extract.ai_model.formats.coreml_program`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.extract.ai_model.formats import Limits, Malformed
from pitloom.extract.ai_model.formats.coreml import read_coreml
from pitloom.extract.ai_model.formats.coreml_program import MlProgramCount
from tests.extract.ai_model.formats.protobuf_builders import (
    const,
    description,
    entry,
    function,
    lfield,
    metadata,
    ml_program,
    model,
    operation,
    program,
    tensor_type,
    vfield,
)

_W = "@model_path/weights/weight.bin"


def _count(member: bytes, limits: Limits | None = None) -> MlProgramCount:
    found = read_coreml(model(member), limits or Limits()).ml_program
    assert found is not None
    return found


def _block(*operations: bytes) -> bytes:
    return b"".join(operations)


def test_each_blob_is_counted_once_by_file_and_offset() -> None:
    found = _count(
        ml_program(
            const(tensor_type(2, 3), blob=(_W, 64)),
            const(tensor_type(2, 3), blob=(_W, 64)),
            const(tensor_type(4), blob=(_W, 128)),
            const(tensor_type(5), blob=("other.bin", 64)),
        )
    )
    assert found.blob_shapes == ((2, 3), (4,), (5,))
    assert found.blob_references == 4
    assert found.blob_files == ("@model_path/weights/weight.bin", "other.bin")
    assert found.immediate_shapes == () and found.unread is None


def test_immediate_values_are_counted_as_stored() -> None:
    found = _count(
        ml_program(const(tensor_type()), const(tensor_type(3)), const(tensor_type(3)))
    )
    assert found.immediate_shapes == ((), (3,), (3,))
    assert found.blob_shapes == () and found.blob_references == 0


def test_a_blob_shared_by_two_functions_is_counted_once() -> None:
    ops = _block(const(tensor_type(8), blob=(_W, 64)))
    found = _count(
        program({"main": function({"CoreML5": ops}), "f2": function({"CoreML5": ops})})
    )
    assert found.blob_shapes == ((8,),)
    assert found.blob_references == 2


def test_a_function_named_twice_keeps_its_last_definition() -> None:
    first = function({"CoreML5": _block(const(tensor_type(1)))})
    last = function({"CoreML5": _block(const(tensor_type(2)))})
    member = lfield(502, entry(2, "main", first) + entry(2, "main", last))
    assert _count(member).immediate_shapes == ((2,),)


@pytest.mark.parametrize(
    ("opset", "expected"),
    [("CoreML5", ((1,),)), (None, ((1,), (2,))), ("CoreML9", ((1,), (2,)))],
    ids=["named", "absent", "names-none"],
)
def test_the_active_block_is_the_one_opset_names(
    opset: str | None, expected: tuple[tuple[int, ...], ...]
) -> None:
    blocks = {
        "CoreML5": _block(const(tensor_type(1))),
        "CoreML6": _block(const(tensor_type(2))),
    }
    found = _count(program({"main": function(blocks, opset)}))
    assert found.immediate_shapes == expected


def test_constants_in_nested_blocks_are_counted() -> None:
    inner = _block(const(tensor_type(7), blob=(_W, 1)))
    found = _count(ml_program(operation("cond", inner, _block(const(tensor_type(2))))))
    assert found.blob_shapes == ((7,),)
    assert found.immediate_shapes == ((2,),)


def _nested(depth: int) -> bytes:
    """Operations nesting *depth* blocks below the function's, one constant
    at the bottom."""
    block = _block(const(tensor_type(1)))
    for _ in range(depth):
        block = operation("while_loop", block)
    return block


@pytest.mark.parametrize(("depth", "unread"), [(15, None), (16, "max_coreml_nesting")])
def test_blocks_nest_up_to_the_bound(depth: int, unread: str | None) -> None:
    found = _count(program({"main": function({"CoreML5": _nested(depth)})}))
    assert found.unread == unread
    assert found.immediate_shapes == (() if unread else ((1,),))


def test_a_deep_nesting_needs_no_recursion() -> None:
    """Far past the recursion limit, the walk stops at its bound, not with a
    ``RecursionError``."""
    found = _count(program({"main": function({"CoreML5": _nested(3000)})}))
    assert found.unread == "max_coreml_nesting"


def test_operations_past_the_bound_stop_the_count() -> None:
    ops = [const(tensor_type(1))] * 3
    assert _count(ml_program(*ops), Limits(max_coreml_operations=3)).unread is None
    found = _count(ml_program(*ops), Limits(max_coreml_operations=2))
    assert (found.unread, found.blob_shapes, found.immediate_shapes) == (
        "max_coreml_operations",
        (),
        (),
    )


@pytest.mark.parametrize(
    ("value_type", "expected"),
    [
        (tensor_type(2, None, 3), (2, None, 3)),
        (lfield(1, vfield(2, 3) + lfield(3, lfield(1, vfield(1, 4)))), (None,)),
        (lfield(1, vfield(2, 1) + lfield(3, lfield(1, vfield(1, 4)))), (4,)),
        (lfield(1, lfield(3, b"")), (None,)),
        (lfield(1, lfield(3, lfield(1, b""))), (0,)),
        (lfield(1, lfield(3, lfield(2, b"") + lfield(1, vfield(1, 6)))), (6,)),
    ],
    ids=[
        "unknown-dimension",
        "rank-differs",
        "rank-matches",
        "no-member",
        "constant-unset-is-0",
        "dimension-oneof-last",
    ],
)
def test_a_tensor_shape_is_read_as_stored(
    value_type: bytes, expected: tuple[int | None, ...]
) -> None:
    assert _count(ml_program(const(value_type))).immediate_shapes == (expected,)


def _const_op(*attributes: bytes, op_type: str = "const") -> bytes:
    return lfield(3, lfield(1, op_type) + b"".join(attributes))


_VALUE = lfield(2, tensor_type(3)) + lfield(3, b"")


@pytest.mark.parametrize(
    "operation_bytes",
    [
        _const_op(entry(5, "val", _VALUE), op_type="add"),
        _const_op(entry(5, "x", _VALUE)),
        _const_op(entry(5, "val", lfield(2, lfield(2, b"")) + lfield(3, b""))),
        _const_op(
            entry(5, "val", lfield(2, tensor_type(3) + lfield(4, b"")) + lfield(3, b""))
        ),
        _const_op(entry(5, "val", lfield(2, tensor_type(3)))),
        _const_op(entry(5, "val", lfield(3, b""))),
        _const_op(entry(5, "val", None)),
        lfield(3, entry(5, "val", _VALUE) + lfield(1, "const") + lfield(1, "add")),
    ],
    ids=[
        "not-const",
        "not-val",
        "list-type",
        "tensor-then-dict",
        "no-value",
        "no-type",
        "no-entry-value",
        "type-last-wins",
    ],
)
def test_what_is_no_constant_tensor_is_not_counted(operation_bytes: bytes) -> None:
    found = _count(ml_program(operation_bytes))
    assert found.immediate_shapes == found.blob_shapes == ()


def test_a_const_whose_type_comes_after_its_value_is_counted() -> None:
    found = _count(ml_program(lfield(3, entry(5, "val", _VALUE) + lfield(1, "const"))))
    assert found.immediate_shapes == ((3,),)


def test_a_value_whose_val_is_given_twice_keeps_the_last() -> None:
    blob = lfield(2, tensor_type(9)) + lfield(5, lfield(1, _W))
    found = _count(
        ml_program(_const_op(entry(5, "val", _VALUE), entry(5, "val", blob)))
    )
    assert (found.immediate_shapes, found.blob_shapes) == ((), ((9,),))


@pytest.mark.parametrize(
    ("limits", "bound"),
    [
        (Limits(max_coreml_shape_rank=2), "max_coreml_shape_rank"),
        (Limits(max_coreml_string_bytes=8), "max_coreml_string_bytes"),
    ],
    ids=["shape-rank", "blob-file-name"],
)
def test_a_bound_inside_the_walk_stops_the_count(limits: Limits, bound: str) -> None:
    found = _count(ml_program(const(tensor_type(1, 2, 3), blob=(_W, 0))), limits)
    assert found.unread == bound
    assert found.blob_shapes == found.immediate_shapes == ()


def test_the_work_budget_stops_the_count_not_the_description() -> None:
    data = model(
        description(metadata(lfield(3, "me"))),
        ml_program(*[const(tensor_type(1))] * 50),
    )
    found = read_coreml(data, Limits(max_coreml_work=60))
    assert found.author == "me"
    assert found.ml_program is not None
    assert found.ml_program.unread == "max_coreml_work"
    assert read_coreml(data, Limits()).ml_program == MlProgramCount(
        (), ((1,),) * 50, (), 0
    )


def test_a_blob_file_name_that_is_no_utf8_is_malformed() -> None:
    with pytest.raises(Malformed, match="not UTF-8"):
        _count(ml_program(const(tensor_type(1), blob=(b"\xff", 0))))
