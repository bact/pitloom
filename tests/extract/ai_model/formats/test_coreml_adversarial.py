# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Core ML reader on hostile files: every truncation of a model, a
seeded fuzz corpus, deep nesting, a map key repeated a great many times,
and the work of a read counted unit by unit, so a test shows it linear in
the file without timing it.

See also: :mod:`pitloom.extract.ai_model.formats.coreml` and
:mod:`pitloom.extract.ai_model.formats.protobuf_wire`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import random
from collections.abc import Callable

import pytest

from pitloom.extract.ai_model.formats import (
    LimitExceeded,
    Limits,
    Malformed,
    protobuf_wire,
)
from pitloom.extract.ai_model.formats.coreml import read_coreml
from tests.fixtures.coreml_build import (
    const,
    description,
    entry,
    feature,
    function,
    lfield,
    ml_program,
    model,
    multi_array,
    nested,
    program,
    rich,
    tensor_type,
    vfield,
)

_W = "@model_path/weights/weight.bin"


def _work(data: bytes, monkeypatch: pytest.MonkeyPatch, **limits: int) -> int:
    """The units a read of *data* spends."""
    spent: list[int] = []
    spend = protobuf_wire.Budget.spend

    def counted(self: protobuf_wire.Budget, units: int = 1) -> None:
        spent.append(units)
        spend(self, units)

    with monkeypatch.context() as patch:
        patch.setattr(protobuf_wire.Budget, "spend", counted)
        read_coreml(data, Limits(**limits))
    return sum(spent)


def test_every_truncation_is_read_or_malformed() -> None:
    data = rich()
    for end in range(len(data)):
        try:
            read_coreml(data[:end], Limits())
        except Malformed:
            pass


def test_a_fuzz_corpus_raises_only_the_coded_failures() -> None:
    """Seeded byte flips, insertions and cuts of a model with features,
    metadata and an ML Program: each is read, :class:`Malformed` or
    :class:`LimitExceeded`; nothing else leaves the reader."""
    base = rich() + model(
        description(lfield(13, feature("s", lfield(8, lfield(1, b""))))),
        program({"f": function({"CoreML5": nested("cond", const(tensor_type(3)))})}),
        spec=None,
    )
    rng = random.Random("coreml-fuzz")
    outcomes = {"read": 0, "malformed": 0, "limit": 0}
    limits = Limits(max_coreml_work=20_000)
    for _ in range(600):
        data = bytearray(base)
        for _ in range(rng.randint(1, 4)):
            at = rng.randrange(len(data))
            action = rng.randrange(3)
            if action == 0:
                data[at] = rng.randrange(256)
            elif action == 1:
                data.insert(at, rng.randrange(256))
            else:
                del data[at:]
                if not data:
                    break
        try:
            read_coreml(bytes(data), limits)
            outcomes["read"] += 1
        except Malformed:
            outcomes["malformed"] += 1
        except LimitExceeded:
            outcomes["limit"] += 1
    assert outcomes["read"] and outcomes["malformed"]


def test_a_description_nested_without_end_is_read_flat() -> None:
    """The header reads no message inside a field it does not know, so a
    deep nest of unknown fields costs one step over it."""
    deep = b""
    for _ in range(2000):
        deep = lfield(7, deep)
    assert read_coreml(description(deep), Limits()).inputs == ()


def test_a_deep_program_stops_at_its_nesting_bound_without_recursion() -> None:
    block = const(tensor_type(1), blob=(_W, 0))
    for _ in range(3000):
        block = nested("cond", block)
    found = read_coreml(model(ml_program(block)), Limits()).ml_program
    assert found is not None and found.unread == "max_coreml_nesting"


def test_a_function_name_repeated_keeps_one_function() -> None:
    """A map key given a great many times replaces its entry each time:
    one function is kept, under any bound on functions."""
    plain = function({"CoreML5": const(tensor_type(4), blob=(_W, 0))})
    data = lfield(502, vfield(1, 1) + entry(2, "main", plain) * 2000)
    found = read_coreml(model(data), Limits(max_coreml_functions=1)).ml_program
    assert found is not None and found.shapes == ((4,),)


def test_a_huge_stated_dimension_is_kept_for_the_caller_to_judge() -> None:
    data = model(ml_program(const(tensor_type(2**63, 2**63), blob=(_W, 0))))
    found = read_coreml(data, Limits()).ml_program
    assert found is not None and found.shapes == ((2**126,),)


def test_a_huge_stated_shape_rank_stops_at_its_bound() -> None:
    data = model(description(lfield(1, feature("x", multi_array(range(1000))))))
    found = read_coreml(data, Limits(max_coreml_shape_rank=64))
    assert found.inputs[0].shape is None
    assert found.unread == ("max_coreml_shape_rank",)


def _operations(count: int) -> bytes:
    return model(
        ml_program(*(const(tensor_type(1), blob=(_W, i)) for i in range(count)))
    )


def _nest(levels: int) -> bytes:
    block = const(tensor_type(1), blob=(_W, 0))
    for _ in range(levels):
        block = nested("cond", block)
    return model(ml_program(block))


@pytest.mark.parametrize("build", [_operations, _nest], ids=["operations", "nesting"])
def test_the_work_of_a_read_is_linear(
    build: Callable[[int], bytes], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each field is read once: the work of ``n`` more parts is ``n`` times
    the work of one more, whether they follow each other or nest."""
    limits = {"max_coreml_nesting": 1000}
    w0, w10, w20 = (_work(build(n), monkeypatch, **limits) for n in (0, 10, 20))
    assert w20 - w10 == w10 - w0 > 0


def test_the_work_is_bounded_by_the_fields_of_the_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Never more units than the file has bytes: each unit is a field or a
    packed element, at least one byte each."""
    data = rich()
    assert 0 < _work(data, monkeypatch) <= len(data)
