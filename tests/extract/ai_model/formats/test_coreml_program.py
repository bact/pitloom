# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ML Program walk on hand-encoded programs: which constants are
counted, each blob once, which weights stop the count as compressed, the
protobuf rules for a field given more than once (a scalar's last value, a
message's merge, a map key's last entry, a oneof's last member), and the
walk's bounds.

The repeated-field cases were measured against the protobuf runtime (the
coremltools 9.0 bindings parsing each file, then a walk of the parsed
``const`` operations): each expectation here is that runtime's answer,
except the blob stated by two element counts, which the runtime's reading
counts by its last shape and the reader refuses to count.

See also: :mod:`pitloom.extract.ai_model.formats.coreml_program`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.extract.ai_model.formats.coreml import MlProgramCount
from tests.extract.ai_model.formats.coreml_ops import B16 as _B16
from tests.extract.ai_model.formats.coreml_ops import B32 as _B32
from tests.extract.ai_model.formats.coreml_ops import IMM as _IMM
from tests.extract.ai_model.formats.coreml_ops import LIST as _LIST
from tests.extract.ai_model.formats.coreml_ops import P as _P
from tests.extract.ai_model.formats.coreml_ops import W as _W
from tests.extract.ai_model.formats.coreml_ops import attr as _a
from tests.extract.ai_model.formats.coreml_ops import blob as _blob
from tests.extract.ai_model.formats.coreml_ops import count as _count
from tests.extract.ai_model.formats.coreml_ops import input_value as _input
from tests.extract.ai_model.formats.coreml_ops import operation as _op
from tests.extract.ai_model.formats.coreml_ops import outcome as _outcome
from tests.extract.ai_model.formats.coreml_ops import type_of as _t
from tests.fixtures.coreml_build import (
    const,
    entry,
    function,
    lfield,
    ml_program,
    nested,
    program,
    tensor_type,
    vfield,
)

_BLOCK_CASES = {
    "type-after-val": (_P + _op(_a("val", _B16), _t("const")), 24),
    "val-after-type": (_P + _op(_t("const"), _a("val", _B16)), 24),
    "type-const-then-cond": (_P + _op(_t("const"), _a("val", _B16), _t("cond")), "c"),
    "type-cond-then-const": (_P + _op(_t("cond"), _a("val", _B16), _t("const")), 24),
    "type-constexpr-then-const": (
        _P + _op(_t("constexpr_lut_to_dense"), _a("val", _B16), _t("const")),
        24,
    ),
    "type-const-then-constexpr": (
        _P + _op(_t("const"), _a("val", _B16), _t("constexpr_lut_to_dense")),
        "c",
    ),
    "entry-value-before-key": (
        _P + _op(_t("const"), lfield(5, lfield(2, _B16) + lfield(1, "val"))),
        24,
    ),
    "val-key-twice": (_P + _op(_t("const"), _a("val", _B16), _a("val", _B32)), 40),
    "val-twice-first-list-blob": (
        _P + _op(_t("const"), _a("val", _blob(0, 64, _LIST)), _a("val", _B32)),
        40,
    ),
    "val-then-val-no-value": (
        _P + _op(_t("const"), _a("val", _B16), _a("val", None)),
        8,
    ),
    "blocks-before-type-cond": (
        _P + _op(lfield(4, const(tensor_type(7), blob=(_W, 300))), _t("cond")),
        15,
    ),
    "blocks-before-type-constexpr": (
        _P + _op(lfield(4, const(tensor_type(7), blob=(_W, 300))), _t("constexpr_x")),
        "c",
    ),
    "input-blob-before-attributes": (
        _P + _op(_input(_B16), _a("val", _B32), _t("const")),
        "c",
    ),
    "input-blob-after-attributes": (
        _P + _op(_t("const"), _a("val", _B32), _input(_B16)),
        "c",
    ),
    "other-attribute-blob": (
        _P + _op(_t("cond"), _a("foo", _B16), _a("val", _B32), _t("const")),
        "c",
    ),
    "entry-key-foo-then-val": (
        _P
        + _op(
            _t("const"),
            lfield(5, lfield(1, "foo") + lfield(2, _B16) + lfield(1, "val")),
        ),
        24,
    ),
    "entry-key-val-then-foo": (
        _P
        + _op(
            _t("const"),
            lfield(5, lfield(1, "val") + lfield(2, _B16) + lfield(1, "foo")),
        ),
        "c",
    ),
    "entry-value-blob-then-immediate": (
        _P
        + _op(
            _t("const"), lfield(5, lfield(1, "val") + lfield(2, _B16) + lfield(2, _IMM))
        ),
        40,
    ),
    "entry-value-list-blob-then-empty": (
        _P
        + _op(
            _t("const"),
            lfield(
                5,
                lfield(1, "val")
                + lfield(2, lfield(2, _LIST) + lfield(3, lfield(3, lfield(1, _B16))))
                + lfield(2, b""),
            ),
        ),
        "c",
    ),
    "type-wrong-wire-type": (_P + _op(_t("const"), _a("val", _B16), vfield(1, 5)), 24),
    "val-of-another-op-immediate": (_P + _op(_t("add"), _a("val", _IMM)), 8),
    "const-val-list-blob": (_P + _op(_t("const"), _a("val", _blob(0, 64, _LIST))), "c"),
    "val-blob-then-immediate": (
        _P
        + _op(
            _t("const"),
            _a("val", _B16 + lfield(3, lfield(1, b""))),
        ),
        24,
    ),
    "val-type-tensor-then-list": (
        _P
        + _op(_t("const"), _a("val", lfield(2, tensor_type(16)) + _blob(0, 64, _LIST))),
        "c",
    ),
    "val-type-twice-merged": (
        _P + _op(_t("const"), _a("val", lfield(2, tensor_type(2)) + _blob(3, 64))),
        14,
    ),
    "val-key-absent": (_P + _op(_t("const"), lfield(5, lfield(2, _B16))), "c"),
    "type-absent": (_P + _op(_a("val", _B16)), "c"),
    "type-const-then-empty": (_P + _op(_t("const"), _a("val", _B16), _t("")), "c"),
    "val-around-type": (
        _P + _op(_a("val", _B16), _t("const"), _a("val", _B32), _input(_IMM)),
        40,
    ),
    "blocks-between-vals": (
        _P
        + _op(
            _a("val", _B16),
            lfield(4, const(tensor_type(7), blob=(_W, 300))),
            _t("const"),
            _a("val", _B32),
        ),
        47,
    ),
    "val-twice-last-no-tensor": (
        _P
        + _op(
            _t("const"),
            _a("val", _B16),
            _a("val", lfield(2, _LIST) + lfield(3, lfield(3, b""))),
        ),
        8,
    ),
    "val-twice-last-wrong-wire-type": (
        _P
        + _op(_t("const"), _a("val", _B16), lfield(5, lfield(1, "val") + vfield(2, 7))),
        24,
    ),
    "tensor-type-attribute-blob": (
        _P
        + _op(
            _t("const"),
            _a(
                "val",
                lfield(
                    2,
                    lfield(
                        1,
                        vfield(1, 11)
                        + lfield(3, lfield(1, vfield(1, 4)))
                        + entry(4, "q", _B16),
                    ),
                )
                + lfield(3, lfield(1, b"")),
            ),
        ),
        12,
    ),
    "output-type-attribute-blob": (
        _P
        + _op(
            _t("add"),
            lfield(
                3,
                lfield(1, "o")
                + lfield(2, lfield(1, vfield(1, 11) + entry(4, "q", _B16))),
            ),
        ),
        8,
    ),
}


@pytest.mark.parametrize(
    ("block", "expected"), list(_BLOCK_CASES.values()), ids=list(_BLOCK_CASES)
)
def test_a_block_counts_as_the_protobuf_runtime_reads_it(
    block: bytes, expected: int | str
) -> None:
    found = _count(ml_program(block))
    assert _outcome(found) == ("compressed" if expected == "c" else expected)


def test_a_blob_stated_by_two_element_counts_is_no_count() -> None:
    """The runtime reads both statements and keeps no record of which is
    true: the reader counts neither."""
    block = nested("cond", const(tensor_type(10), blob=(_W, 64))) + const(
        tensor_type(1000), blob=(_W, 64)
    )
    assert _outcome(_count(ml_program(block))) == "ambiguous"


def test_one_blob_by_two_shapes_of_one_count_is_counted_once() -> None:
    """Met again, a blob is not a new weight, even at the weights bound."""
    block = const(tensor_type(2, 6), blob=(_W, 64)) + const(
        tensor_type(12), blob=(_W, 64)
    )
    found = _count(ml_program(block), max_coreml_weights=1)
    assert (found.shapes, found.blobs) == (((12,),), 1)


def test_a_blob_is_at_the_last_offset_it_states() -> None:
    """A name or an offset of another wire type is an unknown field."""
    twice = lfield(2, tensor_type(16)) + lfield(
        5, lfield(1, _W) + vfield(2, 64) + vfield(2, 200) + vfield(1, 7)
    )
    block = _op(_t("const"), _a("val", twice)) + const(tensor_type(16), blob=(_W, 200))
    found = _count(ml_program(block))
    assert (_outcome(found), found.blobs) == (16, 1)


def test_shared_blobs_of_several_functions_are_counted_once() -> None:
    shared = function({"CoreML5": _P + const(tensor_type(5), blob=(_W, 999))})
    found = _count(program({"a": shared, "b": function({"CoreML5": _P})}))
    assert (_outcome(found), found.blobs) == (13, 2)


@pytest.mark.parametrize(
    ("value_type", "expected"),
    [
        (tensor_type(3, None), None),
        (
            lfield(
                1, vfield(1, 11) + vfield(2, 3) + lfield(3, lfield(1, vfield(1, 4)))
            ),
            None,
        ),
        (
            lfield(
                1, vfield(1, 11) + vfield(2, 1) + lfield(3, lfield(1, vfield(1, 4)))
            ),
            4,
        ),
        (tensor_type(), 1),
        (tensor_type(0, 5), 0),
        (lfield(1, lfield(3, lfield(1, b""))), 0),
        (
            lfield(
                1,
                vfield(1, 11)
                + lfield(
                    3,
                    vfield(9, 1)
                    + lfield(9, b"")
                    + lfield(1, lfield(1, b"x") + vfield(9, 1) + vfield(1, 4)),
                ),
            )
            + vfield(9, 1)
            + lfield(9, b""),
            4,
        ),
    ],
    ids=[
        "unknown-dim",
        "rank-disagrees",
        "rank-agrees",
        "scalar",
        "zero-dim",
        "dim-size-absent",
        "stray-fields",
    ],
)
def test_a_blob_tensor_element_count(value_type: bytes, expected: int | None) -> None:
    found = _count(ml_program(const(value_type, blob=(_W, 0))))
    assert found.shapes == ((expected,),)


def test_immediates_are_summed_into_one_shape_and_an_unknown_one_said() -> None:
    block = const(tensor_type(2)) + const(tensor_type(3)) + const(tensor_type(None))
    found = _count(ml_program(_P + block))
    assert found.shapes == ((8,), (5,), (None,))


@pytest.mark.parametrize(
    "stored",
    [
        lfield(2, b"") + lfield(5, lfield(1, _W)),
        lfield(3, lfield(2, lfield(1, _B16))),
        lfield(3, lfield(3, lfield(1, _B16))),
        lfield(3, lfield(4, lfield(1, lfield(1, _B16)))),
        lfield(3, lfield(4, lfield(1, lfield(2, _B16)))),
    ],
    ids=["empty-type", "in-a-tuple", "in-a-list", "a-dict-key", "a-dict-value"],
)
def test_a_blob_anywhere_but_a_const_tensor_is_compressed(stored: bytes) -> None:
    block = _op(_t("const"), _a("val", stored))
    assert _outcome(_count(ml_program(block))) == "compressed"


@pytest.mark.parametrize(
    "value",
    [b"", lfield(2, b""), lfield(2, tensor_type(2)), lfield(3, lfield(9, b""))],
    ids=["empty", "list-type-no-value", "type-no-value", "unknown-immediate"],
)
def test_a_value_that_holds_no_weight_counts_nothing(value: bytes) -> None:
    found = _count(ml_program(_op(_t("const"), _a("val", value))))
    assert found == MlProgramCount()


def test_an_operation_input_bound_by_name_is_not_a_value() -> None:
    by_name = entry(2, "x", lfield(1, lfield(2, _B16) + lfield(1, "y")))
    assert _outcome(_count(ml_program(_P + _op(_t("add"), by_name)))) == 8
