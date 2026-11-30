# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The TensorFlow Lite reader: one case per check, on the vendored real
files (values as the ``tflite`` bindings dumped them, the operator code by
the format's own rule) and on files built from the schema.

See also: :mod:`pitloom.extract.ai_model.formats.tflite`,
``test_tflite_adversarial.py`` (hostile input) and
``tests/fixtures/tflite_build.py`` (the builder).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from pitloom.extract.ai_model.formats import (
    LimitExceeded,
    Limits,
    Malformed,
    UnsupportedVersion,
)
from pitloom.extract.ai_model.formats.flatbuffers import (
    Budget,
    DeclaredBeyondFile,
    FlatBuffer,
)
from pitloom.extract.ai_model.formats.tflite import (
    BufferBeyondFile,
    TfliteModel,
    TfliteOperatorCode,
    TfliteTensor,
    TfliteWeight,
    read_tflite,
)
from pitloom.extract.ai_model.formats.tflite_tables import (
    BUILTIN_OPERATORS,
    SCHEMA_COMMIT,
    TENSOR_TYPES,
)
from tests.fixtures.tflite_build import (
    Tables,
    buffer,
    model,
    model_metadata,
    offset_buffer,
    opcode,
    shared_buffers,
    subgraph,
    tensor,
    tflite,
    with_metadata,
)

_DIR = Path(__file__).parents[3] / "fixtures" / "aimodels" / "tflite"
_LIMITS = Limits()


def _read(name: str) -> TfliteModel:
    return read_tflite((_DIR / name).read_bytes(), _LIMITS)


def _elements(weights: tuple[TfliteWeight, ...]) -> int:
    return sum(w.elements for w in weights)


def test_the_tables_are_the_pinned_schemas() -> None:
    assert SCHEMA_COMMIT == "fa4d0f894d1be725150a541f7b5525778f8173e5"
    assert len(BUILTIN_OPERATORS) == 210
    assert BUILTIN_OPERATORS[0] == "ADD"
    assert BUILTIN_OPERATORS[32] == "CUSTOM"
    assert BUILTIN_OPERATORS[127] == "PLACEHOLDER_FOR_GREATER_OP_CODES"
    assert BUILTIN_OPERATORS[209] == "STABLEHLO_CASE"
    assert TENSOR_TYPES[0] == "FLOAT32"
    assert TENSOR_TYPES[9] == "INT8"
    assert TENSOR_TYPES[-1] == "FLOAT8_E5M2"
    assert len(TENSOR_TYPES) == 23


def test_hello_world_float_as_the_bindings_read_it() -> None:
    found = _read("hello_world_float.tflite")
    assert found.version == 3
    assert found.description == "MLIR Converted."
    assert found.buffer_count == 13
    assert found.tensor_count == 10
    (main,) = found.subgraphs
    assert (main.name, main.tensor_count, main.operator_count) == ("main", 10, 3)
    assert main.inputs == (
        TfliteTensor(0, "serving_default_dense_input:0", 0, (1, 1), (-1, 1)),
    )
    assert main.outputs == (
        TfliteTensor(9, "StatefulPartitionedCall:0", 0, (1, 1), (-1, 1)),
    )
    assert len(found.weights) == 6
    assert _elements(found.weights) == 321
    assert found.operator_codes == (TfliteOperatorCode(9, 9, None, 1),)
    assert found.metadata_names == ("min_runtime_version", "CONVERSION_METADATA")
    assert found.min_runtime_version == "1.5.0"
    (signature,) = found.signatures
    assert (signature.key, signature.subgraph_index) == ("serving_default", 0)
    assert (signature.inputs, signature.outputs) == (("dense_input",), ("dense_2",))
    assert found.tensor_types == ((0, 10),)
    assert found.model_metadata is None


def test_micro_speech_stores_the_deprecated_code_only() -> None:
    """TOCO wrote ``deprecated_builtin_code`` alone: the effective operator
    is the greater field (REPORT surprise 1: the bindings' ``BuiltinCode()``
    is not the stored field)."""
    found = _read("micro_speech_quantized.tflite")
    assert [
        (c.deprecated_builtin_code, c.builtin_code) for c in found.operator_codes
    ] == [
        (4, 0),
        (9, 0),
        (22, 0),
        (25, 0),
    ]
    assert [c.builtin_name for c in found.operator_codes] == [
        "DEPTHWISE_CONV_2D",
        "FULLY_CONNECTED",
        "RESHAPE",
        "SOFTMAX",
    ]
    assert [c.version for c in found.operator_codes] == [3, 4, 1, 2]
    assert found.description == "TOCO Converted."
    assert found.min_runtime_version == "1.5.0"  # a 5-byte buffer, no padding
    (main,) = found.subgraphs
    assert main.name is None
    assert main.inputs == (TfliteTensor(3, "Reshape_1", 9, (1, 1960), None),)
    assert main.outputs == (TfliteTensor(9, "labels_softmax", 9, (1, 4), None),)
    assert _elements(found.weights) == 16656
    assert found.tensor_types == ((2, 3), (9, 7))  # INT32 biases, INT8


def test_multi_signatures_has_two_subgraphs_and_signatures() -> None:
    found = _read("multi_signatures.tflite")
    assert [s.name for s in found.subgraphs] == ["add", "sub"]
    assert [(s.key, s.subgraph_index) for s in found.signatures] == [
        ("add", 0),
        ("sub", 1),
    ]
    assert found.subgraphs[1].inputs[0].name == "sub_x:0"
    assert _elements(found.weights) == 2
    assert [c.builtin_name for c in found.operator_codes] == ["ADD", "SUB"]


def test_test_model_has_a_custom_operator_and_an_empty_buffer_zero() -> None:
    """A hand-written file whose buffer 0 has a ``data`` vector of length
    0: the sentinel still."""
    found = _read("test_model.tflite")
    assert found.description is None
    assert found.operator_codes[1] == TfliteOperatorCode(32, 0, "testing_op", 1)
    assert found.operator_codes[1].builtin_name == "CUSTOM"
    assert [w.buffer for w in found.weights] == [1]
    assert _elements(found.weights) == 1
    assert [t.name for t in found.subgraphs[0].inputs] == ["input0", "input1"]


def test_a_sparse_tensor_counts_by_its_dense_shape() -> None:
    """12 bytes stored, ``shape`` ``[4, 4]``: 16 elements, as ONNX counts
    a sparse initializer by its ``dims``."""
    found = _read("sparse_tensor.tflite")
    assert found.weights == (TfliteWeight(1, 16),)
    assert found.operator_codes[0].custom_code == "FakeOp"


def test_a_buffer_shared_by_tensors_counts_once() -> None:
    found = read_tflite(shared_buffers(), _LIMITS)
    # the first tensor's shape, [2, 3], not w_flat's [7] nor the second
    # subgraph's [8]: each of another element count, so taking any but the
    # first changes the count
    assert found.weights == (TfliteWeight(1, 6), TfliteWeight(2, 4))
    assert _elements(found.weights) == 10
    assert found.tensor_count == 5


def test_buffer_zero_never_counts_even_with_data() -> None:
    """Excluded by its index: the sentinel holds no weight even when a
    writer gives it bytes."""
    built = model([subgraph([tensor([3], 0)])])
    built.fields[4] = Tables([buffer(bytes(12))])
    assert read_tflite(tflite(built), _LIMITS).weights == ()


def test_a_buffer_without_data_holds_no_weight() -> None:
    data = tflite(model([subgraph([tensor([3], 1)])], [buffer()]))
    assert read_tflite(data, _LIMITS).weights == ()


def test_a_scalar_constant_is_one_element() -> None:
    data = tflite(model([subgraph([tensor([], 1)])], [buffer(bytes(4))]))
    assert read_tflite(data, _LIMITS).weights == (TfliteWeight(1, 1),)


def test_a_buffer_past_the_flatbuffer_is_read_by_offset_and_size() -> None:
    found = read_tflite(offset_buffer(), _LIMITS)
    assert found.weights == (TfliteWeight(1, 8),)


@pytest.mark.parametrize("past", [1, 2**63], ids=["one-byte", "huge"])
def test_a_buffer_whose_offset_and_size_pass_the_end_is_refused(past: int) -> None:
    with pytest.raises(BufferBeyondFile) as raised:
        read_tflite(offset_buffer(past_end=past), _LIMITS)
    assert raised.value.size == 32 + past


@pytest.mark.parametrize("offset", [0, 1], ids=["zero", "one"])
def test_an_offset_of_one_or_less_is_no_data(offset: int) -> None:
    """``offset`` "is only valid if > 1" (the schema)."""
    data = tflite(model([subgraph([tensor([8], 1)])], [buffer(offset=offset, size=8)]))
    assert read_tflite(data, _LIMITS).weights == ()


def test_a_tensor_of_an_external_buffer_counts_once_per_buffer() -> None:
    tensors = [tensor([4], 0, external=1), tensor([4], 0, external=1)]
    data = tflite(model([subgraph([*tensors, tensor([2], 0, external=2)])]))
    assert read_tflite(data, _LIMITS).weights == (
        TfliteWeight(1, 4, True),
        TfliteWeight(2, 2, True),
    )


def test_the_model_metadata_is_read_from_its_buffer() -> None:
    found = read_tflite(with_metadata(), _LIMITS)
    assert found.metadata_names == ("min_runtime_version", "TFLITE_METADATA")
    assert found.min_runtime_version == "2.3.0"
    assert found.model_metadata is not None
    assert found.model_metadata._asdict() == {
        "name": "Tiny classifier",
        "description": "Sorts inputs into two classes.",
        "version": "v2",
        "author": "Example Team",
        "license": "Apache License. Version 2.0",
        "min_parser_version": "1.0.0",
    }


def test_a_metadata_buffer_without_m001_is_no_model_metadata() -> None:
    other = model_metadata(name="x")[:4] + b"M002" + model_metadata(name="x")[8:]
    data = tflite(
        model([subgraph([])], [buffer(other)], metadata=[("TFLITE_METADATA", 1)])
    )
    found = read_tflite(data, _LIMITS)
    assert found.model_metadata is None
    assert found.metadata_names == ("TFLITE_METADATA",)


def test_only_the_first_entry_of_a_name_is_read() -> None:
    data = tflite(
        model(
            [subgraph([])],
            [buffer(b"1.0\0"), buffer(b"\xff")],
            metadata=[("min_runtime_version", 1), ("min_runtime_version", 2)],
        )
    )
    assert read_tflite(data, _LIMITS).min_runtime_version == "1.0"


@pytest.mark.parametrize("name", ["min_runtime_version", "TFLITE_METADATA"])
def test_a_metadata_entry_naming_buffer_zero_has_no_value(name: str) -> None:
    """Buffer 0 is the sentinel: no value, even in a model whose buffers
    vector is left out, for both entries alike."""
    built = model([subgraph([])], metadata=[(name, 0)])
    del built.fields[4]  # no buffers at all
    found = read_tflite(tflite(built), _LIMITS)
    assert found.metadata_names == (name,)
    assert (found.min_runtime_version, found.model_metadata) == (None, None)


def test_a_min_runtime_version_not_utf8_is_malformed() -> None:
    data = tflite(
        model(
            [subgraph([])], [buffer(b"\xff\0")], metadata=[("min_runtime_version", 1)]
        )
    )
    with pytest.raises(Malformed, match="min_runtime_version"):
        read_tflite(data, _LIMITS)


@pytest.mark.parametrize("version", [0, 2, 4])
def test_a_schema_version_other_than_3_is_unsupported(version: int) -> None:
    with pytest.raises(UnsupportedVersion):
        read_tflite(tflite(model([subgraph([])], version=version)), _LIMITS)


def test_a_file_without_tfl3_is_malformed() -> None:
    data = bytearray(tflite(model([subgraph([])])))
    data[4:8] = b"TFL2"
    with pytest.raises(Malformed, match="TFL3"):
        read_tflite(bytes(data), _LIMITS)


@pytest.mark.parametrize(
    "data", [b"", b"\x1c\x00\x00\x00TFL3"], ids=["empty", "header"]
)
def test_a_file_too_short_is_malformed(data: bytes) -> None:
    with pytest.raises(Malformed):
        read_tflite(data, _LIMITS)


def test_the_32_byte_placeholder_is_malformed() -> None:
    """``tiny.tflite``: its root table's vtable has size 0."""
    with pytest.raises(Malformed, match="has size 0"):
        _read("tiny.tflite")


@pytest.mark.parametrize("index", [-1, 1], ids=["negative", "past"])
def test_an_input_index_naming_no_tensor_is_malformed(index: int) -> None:
    data = tflite(model([subgraph([tensor([1])], inputs=[index])]))
    with pytest.raises(Malformed, match="tensor"):
        read_tflite(data, _LIMITS)


def test_a_tensor_naming_no_buffer_is_malformed() -> None:
    data = tflite(model([subgraph([tensor([1], 5)])]))
    with pytest.raises(Malformed, match="buffer 5 of 1"):
        read_tflite(data, _LIMITS)


def test_an_unknown_operator_or_type_is_kept_as_its_number() -> None:
    data = tflite(
        model([subgraph([tensor([1], dtype=99)], [0])], opcodes=[opcode(0, 250)])
    )
    found = read_tflite(data, _LIMITS)
    assert found.operator_codes[0].builtin == 250
    assert found.operator_codes[0].builtin_name is None
    assert found.subgraphs[0].inputs[0].dtype == 99
    assert found.tensor_types == ((99, 1),)


def test_an_operator_code_with_neither_field_is_add() -> None:
    data = tflite(model([subgraph([])], opcodes=[opcode(0, 0)]))
    assert read_tflite(data, _LIMITS).operator_codes[0].builtin_name == "ADD"


@pytest.mark.parametrize(
    ("bound", "data"),
    [
        ("max_tflite_subgraphs", tflite(model([subgraph([])] * 3))),
        ("max_tflite_tensors", tflite(model([subgraph([tensor([1])] * 3)]))),
        # the sentinel and two more
        ("max_tflite_buffers", tflite(model([subgraph([])], [buffer()] * 2))),
        (
            "max_tflite_operator_codes",
            tflite(model([subgraph([])], opcodes=[opcode(0)] * 3)),
        ),
        (
            "max_tflite_metadata",
            tflite(model([subgraph([])], [buffer()], metadata=[("a", 1)] * 3)),
        ),
        (
            "max_tflite_signatures",
            tflite(model([subgraph([])], signatures=[("k", 0, (), ())] * 3)),
        ),
        ("max_tflite_shape_rank", tflite(model([subgraph([tensor([1, 1, 1])], [0])]))),
        (
            "max_tflite_weights",  # three distinct weight buffers
            tflite(
                model(
                    [subgraph([tensor([1], 1), tensor([1], 2), tensor([1], 3)])],
                    [buffer(b"w")] * 3,
                )
            ),
        ),
    ],
    ids=lambda v: v if isinstance(v, str) else "",
)
def test_each_count_bound_is_a_limit(bound: str, data: bytes) -> None:
    with pytest.raises(LimitExceeded) as raised:
        read_tflite(data, Limits(**{bound: 2}))
    assert raised.value.bound == bound
    read_tflite(data, Limits(**{bound: 3}))  # at the bound: read


def test_the_string_bound_is_a_limit() -> None:
    data = tflite(model([subgraph([], name="abcd")]))
    with pytest.raises(LimitExceeded) as raised:
        read_tflite(data, Limits(max_tflite_string_bytes=3))
    assert raised.value.bound == "max_tflite_string_bytes"


def _vector_count_at(data: bytes, field: int) -> int:
    """Where the count of the Model table's vector field *field* is."""
    view = FlatBuffer(data, Budget(1 << 20, "b"))
    slot = view.root(b"TFL3").slot(field)
    assert slot is not None
    return view.follow(slot)


@pytest.mark.parametrize("past", [True, False], ids=["one-past", "u32-max"])
def test_a_subgraph_count_past_the_end_is_declared_beyond_the_file(
    past: bool,
) -> None:
    data = bytearray(tflite(model([subgraph([])])))
    at = _vector_count_at(bytes(data), 2)
    assert struct.unpack_from("<I", data, at) == (1,)
    count = (len(data) - at - 4) // 4 + 1 if past else 2**32 - 1
    struct.pack_into("<I", data, at, count)
    with pytest.raises(DeclaredBeyondFile):
        read_tflite(bytes(data), _LIMITS)


def test_the_work_read_is_reported_and_within_the_budget() -> None:
    found = _read("micro_speech_quantized.tflite")
    assert 0 < found.read_bytes <= _LIMITS.max_tflite_read_bytes
