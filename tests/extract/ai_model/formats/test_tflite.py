# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The TensorFlow Lite reader: one case per check, on files built from the
schema (the operator code by the format's own rule).

See also: :mod:`pitloom.extract.ai_model.formats.tflite`,
``test_tflite_adversarial.py`` (hostile input) and
``tests/fixtures/tflite_build.py`` (the builder).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import struct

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
    rich,
    shared_buffers,
    subgraph,
    tensor,
    tflite,
    with_metadata,
)

_LIMITS = Limits()


def _weights(data: bytes, limits: Limits = _LIMITS) -> tuple[TfliteWeight, ...]:
    found = read_tflite(data, limits).weights
    assert found is not None
    return found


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


def test_every_field_read_of_a_rich_model() -> None:
    found = read_tflite(rich(), _LIMITS)
    assert (found.version, found.description) == (3, "MLIR Converted.")
    assert (found.buffer_count, found.tensor_count) == (5, 5)
    main, tail = found.subgraphs
    assert (main.name, main.tensor_count, main.operator_count) == ("main", 4, 0)
    assert main.inputs == (TfliteTensor(0, "features", 9, (1, 49, 40), (-1, 49, 40)),)
    assert main.outputs == (TfliteTensor(3, "scores", 9, (1, 4), None),)
    assert (tail.name, tail.inputs, tail.outputs) == ("tail", (), ())
    # buffer 1 by the first tensor using it, once; buffer 2 the bias
    assert found.weights == (TfliteWeight(1, 7840), TfliteWeight(2, 4))
    assert found.operator_codes == (
        TfliteOperatorCode(9, 0, None, 4),
        TfliteOperatorCode(25, 25, None, 1),
        TfliteOperatorCode(32, 0, "AudioSpectrogram", 1),
    )
    assert found.metadata_names == ("min_runtime_version", "TFLITE_METADATA")
    assert found.min_runtime_version == "2.3.0"  # no NUL padding
    assert [
        (s.key, s.subgraph_index, s.inputs, s.outputs) for s in found.signatures
    ] == [
        ("serving_default", 0, ("features",), ("scores",)),
        ("tail", 1, ("weights_again",), ()),
    ]
    assert found.tensor_types == ((2, 1), (9, 4))
    assert found.model_metadata is not None
    assert found.model_metadata.license == "Apache-2.0"
    assert 0 < found.read_bytes <= _LIMITS.max_tflite_read_bytes


@pytest.mark.parametrize(
    ("deprecated", "builtin", "name"),
    [(4, 0, "DEPTHWISE_CONV_2D"), (0, 4, "DEPTHWISE_CONV_2D"), (127, 150, None)],
    ids=["deprecated-only", "builtin-only", "greater-wins"],
)
def test_the_operator_is_the_greater_of_its_two_fields(
    deprecated: int, builtin: int, name: str | None
) -> None:
    """TOCO wrote ``deprecated_builtin_code`` alone; a newer writer puts
    127 there and the code in ``builtin_code``: the runtime takes the
    greater (``GetBuiltinCode``)."""
    data = tflite(model([subgraph([])], opcodes=[opcode(deprecated, builtin)]))
    (code,) = read_tflite(data, _LIMITS).operator_codes
    assert code.builtin == max(deprecated, builtin)
    expected = name if name is not None else BUILTIN_OPERATORS[150]
    assert code.builtin_name == expected


def test_a_buffer_shared_by_tensors_counts_once() -> None:
    found = read_tflite(shared_buffers(), _LIMITS)
    # the first tensor's shape, [2, 3], not w_flat's [7] nor the second
    # subgraph's [8]: each of another element count, so taking any but the
    # first changes the count
    assert found.weights == (TfliteWeight(1, 6), TfliteWeight(2, 4))
    assert found.tensor_count == 5


def test_buffer_zero_never_counts_even_with_data() -> None:
    """Excluded by its index: the sentinel holds no weight even when a
    writer gives it bytes."""
    built = model([subgraph([tensor([3], 0)])])
    built.fields[4] = Tables([buffer(bytes(12))])
    assert not _weights(tflite(built))


@pytest.mark.parametrize(
    ("shape", "stored", "elements"),
    [([3], b"", None), ([], bytes(4), 1), ([4, 4], bytes(12), 16)],
    ids=["no-data", "scalar", "sparse-dense"],
)
def test_a_weight_counts_by_its_shape_when_its_buffer_holds_data(
    shape: list[int], stored: bytes, elements: int | None
) -> None:
    """A buffer with no data holds no weight; a scalar is one element; a
    sparse tensor counts by its dense ``shape``, as ONNX counts a sparse
    initializer by its ``dims``, whatever bytes it stores."""
    data = tflite(model([subgraph([tensor(shape, 1)])], [buffer(stored)]))
    expected = () if elements is None else (TfliteWeight(1, elements),)
    assert _weights(data) == expected


def test_a_buffer_past_the_flatbuffer_is_read_by_offset_and_size() -> None:
    assert _weights(offset_buffer()) == (TfliteWeight(1, 8),)


@pytest.mark.parametrize("past", [1, 2**63], ids=["one-byte", "huge"])
def test_a_buffer_whose_offset_and_size_pass_the_end_is_refused(past: int) -> None:
    with pytest.raises(BufferBeyondFile) as raised:
        read_tflite(offset_buffer(past_end=past), _LIMITS)
    assert raised.value.size == 32 + past


@pytest.mark.parametrize("offset", [0, 1], ids=["zero", "one"])
def test_an_offset_of_one_or_less_is_no_data(offset: int) -> None:
    """``offset`` "is only valid if > 1" (the schema)."""
    data = tflite(model([subgraph([tensor([8], 1)])], [buffer(offset=offset, size=8)]))
    assert not _weights(data)


def test_a_tensor_of_an_external_buffer_counts_once_per_buffer() -> None:
    tensors = [tensor([4], 0, external=1), tensor([4], 0, external=1)]
    data = tflite(model([subgraph([*tensors, tensor([2], 0, external=2)])]))
    assert _weights(data) == (TfliteWeight(1, 4, True), TfliteWeight(2, 2, True))


def test_a_buffer_and_an_external_buffer_of_one_index_are_two_weights() -> None:
    tensors = [tensor([4], 1), tensor([2], 0, external=1)]
    data = tflite(model([subgraph(tensors)], [buffer(b"w")]))
    assert _weights(data) == (TfliteWeight(1, 4), TfliteWeight(1, 2, True))


@pytest.mark.parametrize("most", [1, 2, 3], ids=["two-over", "over", "at"])
def test_past_the_weight_bound_no_weight_is_kept_and_the_rest_is_read(
    most: int,
) -> None:
    """Three distinct weight buffers: at the bound all are kept, past it
    none (not all known), and the read goes on to the end."""
    tensors = [tensor([1], 1), tensor([1], 2), tensor([1], 3)]
    data = tflite(model([subgraph(tensors, name="last")], [buffer(b"w")] * 3))
    found = read_tflite(data, Limits(max_tflite_weights=most))
    assert found.subgraphs[0].name == "last"
    assert (found.weights is None) == (most < 3)


def test_past_the_weight_bound_no_further_weight_shape_is_read() -> None:
    """Once the weights are over their bound, a later weight's shape is not
    read: one deeper than the rank bound does not stop the read."""
    deep = tensor([1] * 65, 3)
    tensors = [tensor([1], 1), tensor([1], 2), deep]
    data = tflite(model([subgraph(tensors)], [buffer(b"w")] * 3))
    assert read_tflite(data, Limits(max_tflite_weights=1)).weights is None
    with pytest.raises(LimitExceeded):  # the control: read, it is refused
        read_tflite(data, Limits(max_tflite_weights=3))


@pytest.mark.parametrize("size", [40, 41], ids=["at", "over"])
def test_a_runtime_version_buffer_is_bounded_as_a_string(size: int) -> None:
    """The ``min_runtime_version`` buffer is read whole, so it is bounded
    as a string is: every string of the model fits in 40 bytes."""
    version = buffer(b"2.3.0".ljust(size, b"\0"))
    data = tflite(
        model(
            [subgraph([])],
            [version],
            metadata=[("min_runtime_version", 1)],
        )
    )
    limits = Limits(max_tflite_string_bytes=40)
    if size == 40:
        assert read_tflite(data, limits).min_runtime_version == "2.3.0"
        return
    with pytest.raises(LimitExceeded) as raised:
        read_tflite(data, limits)
    assert raised.value.bound == "max_tflite_string_bytes"
    assert "buffer of 41 bytes" in str(raised.value)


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


@pytest.mark.parametrize("stored", ["other", "short"])
def test_a_metadata_buffer_without_m001_is_no_model_metadata(stored: str) -> None:
    built = model_metadata(name="x")
    other = built[:4] + b"M002" + built[8:] if stored == "other" else b"abc"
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


@pytest.mark.parametrize("name", ["min_runtime_version", "TFLITE_METADATA"])
def test_a_metadata_entry_of_a_buffer_without_data_has_no_value(name: str) -> None:
    data = tflite(model([subgraph([])], [buffer()], metadata=[(name, 1)]))
    found = read_tflite(data, _LIMITS)
    assert (found.min_runtime_version, found.model_metadata) == (None, None)


def test_a_min_runtime_version_not_utf8_is_malformed() -> None:
    data = tflite(
        model(
            [subgraph([])], [buffer(b"\xff\0")], metadata=[("min_runtime_version", 1)]
        )
    )
    with pytest.raises(Malformed, match="min_runtime_version"):
        read_tflite(data, _LIMITS)


def test_a_min_runtime_version_over_the_string_bound_is_a_limit() -> None:
    data = tflite(
        model([subgraph([])], [buffer(b"1.2.3")], metadata=[("min_runtime_version", 1)])
    )
    with pytest.raises(LimitExceeded) as raised:
        read_tflite(data, Limits(max_tflite_string_bytes=4))
    assert raised.value.bound == "max_tflite_string_bytes"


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
    "data",
    [b"", b"\x1c\x00\x00\x00TFL3", b"\x1c\x00\x00\x00TFL3" + bytes(24)],
    ids=["empty", "header", "zero-vtable"],
)
def test_a_file_too_short_or_empty_is_malformed(data: bytes) -> None:
    with pytest.raises(Malformed):
        read_tflite(data, _LIMITS)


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
    assert read_tflite(data, Limits(max_tflite_string_bytes=4)).subgraphs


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


def test_zero_subgraphs_and_zero_tensors_read_as_nothing() -> None:
    for built in (model([]), model([subgraph([])])):
        found = read_tflite(tflite(built), _LIMITS)
        assert (found.tensor_count, found.weights, found.tensor_types) == (0, (), ())
