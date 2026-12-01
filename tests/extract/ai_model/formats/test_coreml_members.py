# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``Type`` member against undeclared fields in its range (a field the
pinned schema does not declare never hides a declared member), the bound on
the numbers kept, and the state features and training inputs.

See also: :mod:`pitloom.extract.ai_model.formats.coreml` and
``test_coreml.py`` (the other fields).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.formats.coreml import CoremlModel, read_coreml
from tests.extract.ai_model.formats.protobuf_builders import (
    const,
    description,
    feature,
    lfield,
    ml_program,
    model,
    multi_array,
    packed,
    tensor_type,
    vfield,
)


def _read(data: bytes, limits: Limits | None = None) -> CoremlModel:
    return read_coreml(data, limits or Limits())


def _state(*shape: int) -> bytes:
    """A ``FeatureType`` holding a ``StateFeatureType`` of a float32 array."""
    return lfield(8, lfield(1, packed(1, shape) + vfield(2, 65568)))


#: ``identity {}`` then an undeclared field 5000 (the review's file, its
#: 11 bytes).
_IDENTITY_THEN_5000 = bytes.fromhex("0809a23800c2b8020208 01".replace(" ", ""))


def test_an_undeclared_field_after_a_member_does_not_hide_it() -> None:
    assert _IDENTITY_THEN_5000 == vfield(1, 9) + lfield(900, b"") + lfield(
        5000, b"\x08\x01"
    )
    found = _read(_IDENTITY_THEN_5000)
    assert (found.model_type, found.model_type_number) == ("identity", 900)
    assert (found.type_members, found.undeclared_fields) == ((900,), (5000,))


@pytest.mark.parametrize("undeclared_first", [True, False])
def test_an_ml_program_beside_an_undeclared_field_is_counted(
    undeclared_first: bool,
) -> None:
    parts = [ml_program(const(tensor_type(3))), lfield(5000, b"")]
    if undeclared_first:
        parts.reverse()
    found = _read(model(*parts))
    assert found.model_type == "mlProgram"
    assert found.ml_program is not None
    assert found.ml_program.immediate_shapes == ((3,),)


def test_only_undeclared_fields_report_the_last_by_number() -> None:
    found = _read(model(lfield(4242, b""), lfield(4243, b"")))
    assert (found.model_type, found.model_type_number) == (None, 4243)
    assert (found.type_members, found.undeclared_fields) == ((), (4242, 4243))


def test_several_declared_members_are_listed_without_the_undeclared() -> None:
    found = _read(model(lfield(500, b""), lfield(4242, b""), lfield(400, b"")))
    assert (found.model_type, found.type_members) == ("glmClassifier", (500, 400))
    assert found.undeclared_fields == (4242,)


@pytest.mark.parametrize("count", [15, 16, 100_000])
def test_the_numbers_kept_are_bounded_the_last_member_still_counts(
    count: int,
) -> None:
    """*count* fields alternating ``identity`` and an undeclared one, then
    ``glmClassifier``: at most 16 numbers kept, the last member read."""
    fields = b"".join(lfield(900 if i % 2 else 7000, b"") for i in range(count))
    found = _read(model(fields, lfield(400, b"")))
    kept = len(found.type_members) + len(found.undeclared_fields)
    assert kept == 16
    assert found.model_type == "glmClassifier"
    assert ("max_coreml_type_members" in found.unread) is (count >= 16)


def test_states_and_training_inputs_are_read() -> None:
    data = model(
        description(
            lfield(1, feature("x", multi_array([4]))),
            lfield(13, feature("kv", _state(2, 3))),
            lfield(50, feature("x", multi_array([4]))),
            lfield(50, feature("label", lfield(1, b""))),
        )
    )
    found = _read(data)
    [state] = found.states
    assert (state.name, state.type_name, state.shape) == ("kv", "stateType", (2, 3))
    assert [f.name for f in found.training_inputs] == ["x", "label"]
    assert found.training_inputs[1].type_name == "int64Type"


def _function(name: str, *parts: bytes) -> bytes:
    return lfield(20, lfield(1, name) + b"".join(parts))


def test_a_multi_function_model_reads_its_default_functions_states() -> None:
    """The default function's ``state`` (6) replaces the empty top level;
    ``trainingInput`` has no function field and stays the top level's."""
    data = model(
        description(
            _function("main", lfield(2, feature("x", multi_array([1]))), b""),
            _function(
                "f2",
                lfield(2, feature("y", multi_array([1]))),
                lfield(6, feature("s", _state(5))),
            ),
            lfield(21, "f2"),
            lfield(50, feature("t", multi_array([1]))),
        )
    )
    found = _read(data)
    assert found.io_function == "f2"
    assert [f.name for f in found.states] == ["s"]
    assert [f.name for f in found.training_inputs] == ["t"]


def test_the_feature_bound_holds_for_states() -> None:
    state = lfield(13, feature("s", lfield(8, b"")))
    found = _read(model(description(state * 3)), Limits(max_coreml_features=2))
    assert len(found.states) == 2
    assert "max_coreml_features" in found.unread
