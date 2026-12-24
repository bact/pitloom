# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which constants of an ML Program count as parameters: text and truth
values never, an integer one unless every use of it is a setting, one
repeated by several functions once.

See also: ``test_coreml_program.py`` (how a constant is read) and
:mod:`pitloom.extract.ai_model.formats.coreml_constants`.
"""

from __future__ import annotations

import hashlib

import pytest

from pitloom.extract.ai_model.formats import coreml_settings as settings
from pitloom.extract.ai_model.formats.coreml import MlProgramCount
from tests.extract.ai_model.formats.coreml_ops import P as _P
from tests.extract.ai_model.formats.coreml_ops import W as _W
from tests.extract.ai_model.formats.coreml_ops import count as _count
from tests.extract.ai_model.formats.coreml_ops import outcome as _outcome
from tests.fixtures.coreml_build import (
    attribute,
    const,
    entry,
    function,
    immediate_value,
    lfield,
    ml_program,
    named_input,
    nested,
    op,
    output,
    program,
    tensor_type,
    vfield,
)

# DataType values of MIL.proto, written out: the tables are under test.
_BOOL, _STRING, _FLOAT16, _FLOAT32 = 1, 2, 10, 11
_INTEGERS = (21, 22, 23, 24, 25, 31, 32, 33, 34, 35, 36, 37, 38, 39)
_INT32 = 23


def _int(name: str | None = "c", data_type: int = _INT32) -> bytes:
    """An integer constant of 3 elements."""
    return const(tensor_type(3, data_type=data_type), name=name)


def _use(op_type: str, parameter: str, *names: str) -> bytes:
    return op(op_type, named_input(parameter, *(names or ("c",))))


_STRIDES = _use("conv", "strides")


@pytest.mark.parametrize("blob", [None, (_W, 64)], ids=["inline", "blob"])
@pytest.mark.parametrize("dims", [(5,), (None,)], ids=["known", "unknown-size"])
@pytest.mark.parametrize("data_type", [_BOOL, _STRING])
def test_text_and_truth_values_are_no_parameters(
    data_type: int, dims: tuple[int | None, ...], blob: tuple[str, int] | None
) -> None:
    """Used as data all the same, and whatever their size."""
    constant = const(tensor_type(*dims, data_type=data_type), blob=blob, name="c")
    assert _outcome(_count(ml_program(_P, constant, _use("select", "a")))) == 8


@pytest.mark.parametrize("data_type", [0, _FLOAT16, _FLOAT32, 12, 13, 40, 41, 99])
def test_any_other_type_counts_even_as_a_setting(data_type: int) -> None:
    """A type that is not known to hold no weight counts, whatever its use."""
    assert _outcome(_count(ml_program(_P, _int("c", data_type), _STRIDES))) == 11


@pytest.mark.parametrize("data_type", _INTEGERS)
def test_an_integer_setting_is_no_parameter(data_type: int) -> None:
    assert _outcome(_count(ml_program(_P, _int("c", data_type), _STRIDES))) == 8
    as_data = _use("dequantize", "input")
    assert _outcome(_count(ml_program(_P, _int("c", data_type), as_data))) == 11


def _bound_twice(first: str, last: str) -> bytes:
    """Input ``x`` whose one binding gives its ``name`` twice."""
    return entry(2, "x", lfield(1, lfield(1, first) + lfield(1, last)))


_OUT = lfield(2, "c")  # Block.outputs
_USES = {
    "setting": ((_STRIDES,), 8),
    "two-settings": ((_STRIDES, _use("transpose", "perm")), 8),
    "among-other-names": ((_use("conv", "strides", "d", "c"),), 8),
    "unused": ((), 11),
    "setting-and-data": ((_STRIDES, _use("cast", "x")), 11),
    "data-and-setting": ((_use("cast", "x"), _STRIDES), 11),
    "lookup-indices": ((_use("gather", "indices"),), 11),
    "quantised-data": ((_use("dequantize", "input"),), 11),
    "quantised-convolution": ((_use("conv_quantized", "weight"),), 11),
    "setting-of-another-operation": ((_use("matmul", "strides"),), 11),
    "other-input": ((_use("conv", "weight"),), 11),
    "long-operation-type": ((_use("conv" * 1250, "strides"),), 11),
    "long-input-name": ((_use("conv", "strides" * 750),), 11),
    "no-operation-type": (
        (lfield(3, named_input("strides", "c")),),
        11,
    ),
    "no-input-name": (
        (op("conv", lfield(2, lfield(2, lfield(1, lfield(1, "c"))))),),
        11,
    ),
    "returned": ((_STRIDES, _OUT), 11),
    "returned-listed-first": ((_OUT, _STRIDES), 11),
    "setting-in-nested-block": ((nested("cond", _STRIDES),), 8),
    "data-in-nested-block": ((_STRIDES, nested("cond", _use("cast", "x"))), 11),
    "returned-by-nested-block": ((_STRIDES, nested("cond", _OUT)), 11),
    "name-bound-twice-the-last": (
        (
            op("cast", _bound_twice("c", "d")),
            _STRIDES,
        ),
        8,
    ),
    "name-bound-twice-the-first": ((_STRIDES, op("cast", _bound_twice("d", "c"))), 11),
    "input-given-twice-the-last": (
        (op("conv", named_input("strides", "d"), named_input("strides", "c")),),
        8,
    ),
    "input-given-twice-the-first": (
        (op("conv", named_input("strides", "c"), named_input("strides", "d")),),
        11,
    ),
    "type-after-inputs": (
        (lfield(3, named_input("strides", "c") + lfield(1, "conv")),),
        8,
    ),
}


@pytest.mark.parametrize(("uses", "expected"), list(_USES.values()), ids=list(_USES))
def test_an_integer_counts_unless_every_use_is_a_setting(
    uses: tuple[bytes, ...], expected: int
) -> None:
    first = uses[:1] if uses[:1] == (_OUT,) else ()
    rest = uses[len(first) :]
    assert _outcome(_count(ml_program(*first, _P, _int(), *rest))) == expected


_TYPE = tensor_type(3, data_type=_INT32)


def _named(*outputs: bytes) -> bytes:
    """An integer constant with the ``outputs`` given."""
    return op("const", *outputs, attribute("val", immediate_value(_TYPE)))


def test_the_table_is_the_checked_one() -> None:
    """Each entry was checked against the operation registry of coremltools
    9.0: after a change, check it again, then renew the digest."""
    pairs = sorted(
        op_type + b"." + name
        for op_type, names in settings.SETTING_INPUTS.items()
        for name in names
    )
    assert len(pairs) == 106
    digest = hashlib.sha256(b"\n".join(pairs)).hexdigest()
    assert digest == (
        "a042f5005a39cb4f6d79c1ae267090f59e728de00cdaac0188336107a11ce31b"
    )


@pytest.mark.parametrize("data_type", [_BOOL, _STRING, _INT32])
def test_a_setting_of_no_known_size_is_left_out(data_type: int) -> None:
    """A rank other than the dimensions listed gives no size, not no type."""
    value_type = lfield(1, vfield(1, data_type) + vfield(2, 5))
    constant = const(value_type, name="c")
    assert _outcome(_count(ml_program(_P, constant, _STRIDES))) == 8


@pytest.mark.parametrize(("size", "expected"), [(4096, 8), (4097, 11)])
def test_the_longest_name_followed(size: int, expected: int) -> None:
    """A name over the bound is not followed: its constant is counted."""
    name = "n" * size
    uses = _use("conv", "strides", name)
    assert _outcome(_count(ml_program(_P, _int(name), uses))) == expected


def test_names_of_two_lengths_are_each_followed() -> None:
    """The longest names of an operation and an input that take a setting
    too."""
    long = _use("reduce_log_sum_exp", "keep_dims_and_more", "long")
    uses = (_STRIDES, _use("transpose", "perm", "long"))
    assert _outcome(_count(ml_program(_P, _int(), _int("long"), *uses))) == 8
    assert _outcome(_count(ml_program(_P, _int(), _int("long"), *uses, long))) == 11
    names = [(o, i) for o, found in settings.SETTING_INPUTS.items() for i in found]
    op_type, parameter = max(names, key=lambda pair: max(map(len, pair)))
    assert max(len(op_type), len(parameter)) == settings.LONGEST_NAME
    longest = _use(op_type.decode(), parameter.decode())
    assert _outcome(_count(ml_program(_P, _int(), longest))) == 8


@pytest.mark.parametrize(
    "outputs",
    [
        (),
        (output("c", _TYPE), output("d", _TYPE)),
        (output("x", _TYPE), output("c", _TYPE)),
        (lfield(3, lfield(2, _TYPE)),),
        (output("", _TYPE),),
        (output("c" * 4097, _TYPE),),
    ],
    ids=["none", "two", "two-the-last", "no-name", "empty-name", "long-name"],
)
def test_a_constant_with_no_name_to_follow_counts(outputs: tuple[bytes, ...]) -> None:
    uses = (_STRIDES, _use("conv", "strides", ""), _use("conv", "pad", "c" * 4097))
    assert _outcome(_count(ml_program(_P, _named(*outputs), *uses))) == 11


def test_one_name_given_twice_pools_its_uses() -> None:
    assert _outcome(_count(ml_program(_int(), _int(), _STRIDES, _P))) == 8
    both = ml_program(_int(), _int(), _STRIDES, _use("cast", "x"), _P)
    assert _outcome(_count(both)) == 14


def test_an_integer_blob_follows_the_same_rule() -> None:
    blob = const(_TYPE, blob=(_W, 900), name="c")
    assert _count(ml_program(_P, blob, _STRIDES)) == MlProgramCount(((8,),), 1)
    found = _count(ml_program(_P, blob, _use("gather", "indices")))
    assert found == MlProgramCount(((8,), (3,)), 2)


def test_a_setting_of_no_known_size_leaves_the_count() -> None:
    unknown = const(tensor_type(None, data_type=_INT32), name="c")
    assert _outcome(_count(ml_program(_P, unknown, _STRIDES))) == 8
    assert _outcome(_count(ml_program(_P, unknown, _use("cast", "x")))) is None


def test_a_program_of_settings_alone_has_no_parameters() -> None:
    assert _count(ml_program(_int(), _STRIDES)) == MlProgramCount()


@pytest.mark.parametrize(
    ("name", "unread"), [("cc", None), ("c", "max_coreml_total_string_bytes")]
)
def test_only_a_name_as_long_as_a_held_one_is_read(
    name: str, unread: str | None
) -> None:
    """Each name read is charged to the string budget."""
    uses = [lfield(2, "d")] * 50  # Block.outputs
    found = _count(ml_program(_int(name), *uses), max_coreml_total_string_bytes=60)
    assert found.unread == unread


_BIAS = const(tensor_type(2), data=b"\x01")
_OTHER = const(tensor_type(2), data=b"\x02")


def _functions(*blocks: bytes) -> bytes:
    return program({f"f{i}": function({"CoreML5": b}) for i, b in enumerate(blocks)})


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (_functions(_P + _BIAS, _P + _BIAS), 10),
        (_functions(_BIAS + _BIAS), 4),
        (_functions(_BIAS + _BIAS, _BIAS), 4),
        (_functions(_BIAS, _BIAS + _BIAS), 4),
        (_functions(_BIAS, _OTHER), 4),
        (_functions(_BIAS + _OTHER, _OTHER), 4),
        (_functions(_BIAS, b"", _BIAS), 2),
        (_functions(_BIAS, const(tensor_type(2, 1), data=b"\x01")), 4),
        (program({"main": function({"a": _BIAS, "b": _BIAS}, opset=None)}), 2),
        (_functions(_int() + _STRIDES, _int() + _use("cast", "x")), 3),
        (_functions(_int() + _use("cast", "x"), _int() + _STRIDES), 3),
    ],
    ids=[
        "shared",
        "twice-in-one-function",
        "most-in-first",
        "most-in-second",
        "other-value",
        "one-of-two-shared",
        "function-with-none",
        "other-type",
        "two-block-specializations",
        "names-of-one-function-setting-first",
        "names-of-one-function-data-first",
    ],
)
def test_a_constant_repeated_by_functions_counts_once(
    data: bytes, expected: int
) -> None:
    assert _outcome(_count(data)) == expected


def test_a_value_longer_than_a_chunk_is_compared_whole() -> None:
    """Two values that differ in their last byte only are two."""
    long = [const(tensor_type(2), data=bytes(1 << 17) + end) for end in (b"a", b"b")]
    assert _outcome(_count(_functions(*long))) == 4
    assert _outcome(_count(_functions(long[0], long[0]))) == 2


def test_comparing_values_is_charged_to_the_work_budget() -> None:
    """A KiB of a value held by two functions costs a unit; a value of a
    length no other function holds is not read."""
    big = const(tensor_type(2), data=bytes(1 << 20))
    other = const(tensor_type(2), data=bytes((1 << 20) + 1))
    found = _count(_functions(big, big), max_coreml_work=1000)
    assert found.unread == "max_coreml_work"
    assert _outcome(_count(_functions(big, other), max_coreml_work=1000)) == 4
    assert _outcome(_count(_functions(big, big), max_coreml_work=3000)) == 2


def test_comparing_a_small_value_costs_a_unit() -> None:
    small, longer = const(tensor_type(2)), const(tensor_type(2), data=b"\0")

    def cost(program_of: bytes) -> int:
        return next(
            units
            for units in range(20, 1000)  # fewer end the read before it
            if _count(program_of, max_coreml_work=units).unread is None
        )

    assert cost(_functions(small, small)) == cost(_functions(small, longer)) + 2


def test_an_unknown_size_in_two_functions_leaves_no_count() -> None:
    unknown = const(tensor_type(None))
    found = _count(_functions(unknown + _BIAS, unknown))
    assert found == MlProgramCount(((2,), (None,)))


def test_no_input_that_holds_data_is_a_setting() -> None:
    """The inputs a quantised or palettised weight is given through."""
    data = {b"indices", b"index", b"lengths", b"box_indices", b"input", b"x"}
    data |= {b"zero_point", b"weight", b"bias", b"data", b"values", b"y"}
    for op_type, inputs in settings.SETTING_INPUTS.items():
        assert not data & inputs, op_type
        assert not op_type.startswith(b"constexpr_")
    assert b"conv_quantized" not in settings.SETTING_INPUTS
    assert len(b"reduce_sum_square") <= settings.LONGEST_NAME < 36
