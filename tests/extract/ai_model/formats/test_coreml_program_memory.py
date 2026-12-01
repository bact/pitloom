# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the ML Program walk keeps in memory: a value is looked into as it
is met, so an operation, block, function or program of very many
attributes, bindings, nested values or blocks costs no memory; the functions
and the block specializations it must keep are bounded; and a ``const``
whose ``val`` is no tensor yet names a blob stops the count.

See also: :mod:`pitloom.extract.ai_model.formats.coreml_program`,
``test_coreml_program.py`` (the count's rules) and
``test_coreml_program_weights.py`` (weights the walk does not count).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import tracemalloc
from collections.abc import Callable

import pytest

from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.formats.coreml import read_coreml
from pitloom.extract.ai_model.formats.coreml_program import MlProgramCount
from tests.extract.ai_model.formats.protobuf_builders import (
    const,
    entry,
    function,
    lfield,
    model,
    operation,
    tensor_type,
    vfield,
)

pytestmark = pytest.mark.platform  # memory traced on every OS

_W = "@model_path/weights/weight.bin"
_PLAIN = const(tensor_type(4, 2), blob=(_W, 128))
#: A ``Value`` naming a blob, and one stored in the model file.
_BLOB = lfield(2, tensor_type(16)) + lfield(5, lfield(1, _W) + vfield(2, 64))
_IMMEDIATE = lfield(2, tensor_type(2)) + lfield(3, lfield(1, b""))
#: Repeats of the wide inputs: 224 bytes each were kept before, 1.1 MB.
_MANY = 5000
_KEPT_AT_MOST = 100_000


def _member(
    block: bytes = _PLAIN, in_function: bytes = b"", in_program: bytes = b""
) -> bytes:
    """An ML Program of one function, ``main``, whose ``CoreML5`` block is
    *block*, with more fields in the function and in the program."""
    body = function({"CoreML5": block}) + in_function
    return lfield(502, vfield(1, 1) + entry(2, "main", body) + in_program)


def _in_operation(fields: bytes) -> bytes:
    return _member(_PLAIN + lfield(3, lfield(1, "x") + fields))


def _attribute(number: int) -> Callable[[bytes], bytes]:
    return lambda value: entry(number, "a", value)


#: Each place a value can stand: how one ``Value`` is held there, and the
#: ML Program around the values joined.
_PLACES: dict[str, tuple[Callable[[bytes], bytes], Callable[[bytes], bytes]]] = {
    "operation-attributes": (_attribute(5), _in_operation),
    "operation-blocks": (
        lambda value: lfield(4, entry(4, "a", value) if value else b""),
        _in_operation,
    ),
    "operation-inputs": (
        lambda value: entry(2, "i", lfield(1, lfield(2, value))),
        _in_operation,
    ),
    "input-bindings": (
        lambda value: lfield(1, lfield(2, value)),
        lambda joined: _in_operation(entry(2, "i", joined)),
    ),
    "values-of-a-tuple": (
        lambda value: lfield(1, value),
        lambda joined: _in_operation(entry(5, "a", lfield(3, lfield(2, joined)))),
    ),
    "block-attributes": (_attribute(4), lambda joined: _member(_PLAIN + joined)),
    "function-attributes": (_attribute(4), lambda joined: _member(in_function=joined)),
    "program-attributes": (_attribute(4), lambda joined: _member(in_program=joined)),
}


def _wide(place: str, many: int, last: bytes = b"") -> bytes:
    """A ``Model`` whose *place* holds *many* empty values, then *last*."""
    held, around = _PLACES[place]
    return model(around(held(b"") * many + held(last)))


def _traced(data: bytes, limits: Limits | None = None) -> tuple[MlProgramCount, int]:
    """The ML Program of *data* and the peak memory traced while reading."""
    tracemalloc.start()
    try:
        found = read_coreml(data, limits or Limits()).ml_program
        _now, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert found is not None
    return found, peak


@pytest.mark.parametrize("place", sorted(_PLACES))
def test_many_values_of_one_message_are_not_kept(place: str) -> None:
    found, peak = _traced(_wide(place, _MANY))
    assert found == MlProgramCount(((4, 2),), (), (_W,), 1)  # the count stands
    assert peak < _KEPT_AT_MOST


@pytest.mark.parametrize("place", sorted(_PLACES))
def test_a_blob_after_many_values_still_stops_the_count(place: str) -> None:
    """Not vacuous: each place is one the walk looks into, to its end."""
    found, _peak = _traced(_wide(place, 3, _BLOB))
    assert found.weights_outside_const and found.blob_shapes == ()
    assert not _traced(_wide(place, 3, _IMMEDIATE))[0].weights_outside_const


def test_constants_are_recorded_in_file_order_nested_ones_included() -> None:
    inner = const(tensor_type(7), blob=(_W, 1))
    block = _PLAIN + operation("cond", inner) + const(tensor_type(9), blob=(_W, 2))
    found, _peak = _traced(model(_member(block)))
    assert found.blob_shapes == ((4, 2), (7,), (9,))


# -- The functions and block specializations kept ------------------------------


def _functions(count: int) -> bytes:
    """An ML Program of *count* functions, the first with a constant."""
    body = entry(2, "main", function({"CoreML5": _PLAIN}))
    body += b"".join(entry(2, b"f%d" % i, b"") for i in range(count - 1))
    return lfield(502, vfield(1, 1) + body)


def _specializations(count: int) -> bytes:
    """A function of *count* block specializations, the named one first."""
    return _member(
        in_function=b"".join(entry(3, b"s%d" % i, b"") for i in range(count - 1))
    )


@pytest.mark.parametrize("build", [_functions, _specializations])
@pytest.mark.parametrize(("count", "unread"), [(3, None), (4, "max_coreml_functions")])
def test_functions_and_specializations_are_kept_to_the_bound(
    build: Callable[[int], bytes], count: int, unread: str | None
) -> None:
    found, _peak = _traced(model(build(count)), Limits(max_coreml_functions=3))
    assert found.unread == unread
    assert found.blob_shapes == (() if unread else ((4, 2),))


def test_a_function_named_again_is_one_function_kept() -> None:
    body = entry(2, "main", function({"CoreML5": _PLAIN})) * 5
    found, _peak = _traced(
        model(lfield(502, vfield(1, 1) + body)), Limits(max_coreml_functions=1)
    )
    assert (found.unread, found.blob_shapes) == (None, ((4, 2),))


@pytest.mark.parametrize("build", [_functions, _specializations])
def test_many_functions_or_specializations_stop_at_the_default_bound(
    build: Callable[[int], bytes],
) -> None:
    found, peak = _traced(model(build(_MANY)))
    assert (found.unread, found.blob_shapes) == ("max_coreml_functions", ())
    assert peak < 3 << 20  # 4,096 kept, some 0.4 KiB each


# -- A ``const`` whose ``val`` is no tensor -----------------------------------

_LIST_TYPE = lfield(2, lfield(2, b""))


def _held(member: int, *values: bytes) -> bytes:
    """An ``immediateValue`` that is a tuple (2), list (3) or dictionary (4)
    of *values*."""
    if member == 4:
        pairs = b"".join(
            lfield(1, lfield(1, _IMMEDIATE) + lfield(2, v)) for v in values
        )
        return lfield(3, lfield(4, pairs))
    return lfield(3, lfield(member, b"".join(lfield(1, v) for v in values)))


def _const_val(value: bytes) -> bytes:
    return lfield(3, lfield(1, "const") + entry(5, "val", value))


@pytest.mark.parametrize(
    "value",
    [
        _LIST_TYPE + _held(3, _BLOB),
        _LIST_TYPE + _held(2, _IMMEDIATE, _BLOB),
        _LIST_TYPE + _held(4, _BLOB),
        _held(3, _held(2, _BLOB)),
        _LIST_TYPE + lfield(5, lfield(1, _W) + vfield(2, 64)),
        lfield(5, lfield(1, _W) + vfield(2, 64)),
    ],
    ids=[
        "list-of-blobs",
        "tuple",
        "dictionary",
        "no-type-list-in-list",
        "blob-of-list-type",
        "blob-of-no-type",
    ],
)
def test_a_const_val_that_is_no_tensor_yet_names_a_blob_stops_the_count(
    value: bytes,
) -> None:
    found, _peak = _traced(model(_member(_PLAIN + _const_val(value))))
    assert found.weights_outside_const and found.unread is None
    assert found.blob_shapes == found.immediate_shapes == ()


@pytest.mark.parametrize(
    "value",
    [_LIST_TYPE + _held(3, _IMMEDIATE), _LIST_TYPE, _held(2, _IMMEDIATE)],
    ids=["list-of-immediates", "list-type-no-value", "no-type-tuple"],
)
def test_a_const_val_that_is_no_tensor_and_names_no_blob_is_not_counted(
    value: bytes,
) -> None:
    found, _peak = _traced(model(_member(_PLAIN + _const_val(value))))
    assert not found.weights_outside_const
    assert (found.blob_shapes, found.immediate_shapes) == (((4, 2),), ())
