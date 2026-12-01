# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Core ML ``.mlmodel`` reader: each fixture against the values the
coremltools 9.0 bindings gave (copied from the measurement dumps), then one
case per check on hand-encoded files: proto3 absence, the ``Type`` oneof,
features, metadata, multi-function models, the bounds and the ML Program
count.

See also: :mod:`pitloom.extract.ai_model.formats.coreml`,
``test_coreml_program.py`` (the ML Program walk) and
``test_coreml_adversarial.py`` (the hostile corpus).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import math
from typing import Any

import pytest

from pitloom.extract.ai_model.formats import LimitExceeded, Limits, Malformed
from pitloom.extract.ai_model.formats.coreml import (
    CoremlFeature,
    CoremlModel,
    read_coreml,
)
from tests.extract.ai_model.formats.protobuf_builders import (
    COREML_FIXTURES,
    description,
    entry,
    feature,
    lfield,
    metadata,
    model,
    multi_array,
    packed,
    vfield,
)

pytestmark = pytest.mark.platform  # reads fixture files

_LIMITS = Limits()
_FLOAT32, _DOUBLE, _INT32 = 65568, 65600, 131104
_USER = (
    ("com.github.apple.coremltools.source", "hand-built"),
    ("com.github.apple.coremltools.version", "9.0"),
)


def _input(name: str, feature_type: bytes) -> bytes:
    """``ModelDescription.input`` (field 1) of one feature."""
    return lfield(1, feature(name, feature_type))


def _read(data: bytes, limits: Limits = _LIMITS) -> CoremlModel:
    return read_coreml(data, limits)


def _array(name: str, shape: tuple[int, ...], data_type: int, **more: Any) -> Any:
    return CoremlFeature(name, None, "multiArrayType", 5, data_type, shape, **more)


def _scalar(name: str, member: str, number: int) -> CoremlFeature:
    return CoremlFeature(name, None, member, number)


def _dictionary(name: str, key_type: str) -> CoremlFeature:
    return CoremlFeature(name, None, "dictionaryType", 6, key_type=key_type)


# The values the coremltools 9.0 bindings read from each fixture
# (readers-measure dumps/*.json, 2026-11-30); the blob and immediate element
# sums of the ML Programs are the bindings' too (scripts/coreml_measure.py
# and a const walk with the generated classes).
_EXPECTED: dict[str, dict[str, Any]] = {
    "nn-classifier.mlmodel": {
        "specification_version": 1,
        "model_type": "neuralNetworkClassifier",
        "model_type_number": 403,
        "inputs": (
            CoremlFeature("x", "four features", "multiArrayType", 5, _DOUBLE, (4,)),
        ),
        "outputs": (
            _dictionary("probs", "stringKeyType"),
            _scalar("label", "stringType", 3),
        ),
        "predicted_feature_name": "label",
        "predicted_probabilities_name": "probs",
        "short_description": "Pitloom test fixture: neural network classifier",
        "user_defined": _USER,
    },
    "glm-classifier.mlmodel": {
        "specification_version": 1,
        "model_type": "glmClassifier",
        "model_type_number": 400,
        "inputs": (_array("x", (2,), _DOUBLE),),
        "outputs": (
            _scalar("label", "int64Type", 1),
            _dictionary("classProbability", "int64KeyType"),
        ),
        "predicted_feature_name": "label",
        "predicted_probabilities_name": "classProbability",
        "short_description": "Pitloom test fixture: GLM classifier",
        "user_defined": _USER,
    },
    "tree-regressor.mlmodel": {
        "specification_version": 1,
        "model_type": "treeEnsembleRegressor",
        "model_type_number": 302,
        "inputs": (
            _scalar("f0", "doubleType", 2),
            _scalar("f1", "doubleType", 2),
        ),
        "outputs": (_scalar("y", "doubleType", 2),),
        "predicted_feature_name": "y",
        "predicted_probabilities_name": None,
        "short_description": "Pitloom test fixture: tree ensemble regressor",
        "user_defined": _USER,
    },
    "pipeline-scaler-glm.mlmodel": {
        "specification_version": 4,
        "model_type": "pipeline",
        "model_type_number": 202,
        "inputs": (_array("x", (2,), _DOUBLE),),
        "outputs": (_scalar("y", "doubleType", 2),),
        "predicted_feature_name": None,
        "predicted_probabilities_name": None,
        "short_description": (
            "Pitloom test fixture: pipeline (scaler then GLM regressor)"
        ),
        "user_defined": _USER,
    },
    "silero-vad-ml-program.mlmodel": {
        "specification_version": 6,
        "model_type": "mlProgram",
        "model_type_number": 502,
        "inputs": (
            _array("audio_input", (1, 576), _FLOAT32),
            _array("hidden_state", (1, 128), _FLOAT32),
            _array("cell_state", (1, 128), _FLOAT32),
        ),
        "outputs": (
            _array("vad_output", (1, 1, 1), _FLOAT32),
            _array("new_hidden_state", (1, 128), _FLOAT32),
            _array("new_cell_state", (1, 128), _FLOAT32),
        ),
        "predicted_feature_name": None,
        "predicted_probabilities_name": None,
        "short_description": "Silero VAD Unified Model (STFT + Encoder + Decoder)",
        "version_string": "6.0.0",
        "author": "Fluid Infernece + Silero Team",
        "license": None,
        "user_defined": (
            ("com.github.apple.coremltools.conversion_date", "2025-09-15"),
            ("com.github.apple.coremltools.source", "torch==2.7.0"),
            ("com.github.apple.coremltools.source_dialect", "TorchScript"),
            ("com.github.apple.coremltools.version", "9.0b1"),
        ),
        "program": (13, 309_120, 76, 101),
    },
    "jina-embeddings-v2-small-en-ml-program.mlmodel": {
        "specification_version": 6,
        "model_type": "mlProgram",
        "model_type_number": 502,
        "inputs": (
            _array("input_ids", (1, 128), _INT32)._replace(
                short_description="Indices of input sequence tokens in the vocabulary"
            ),
            _array("attention_mask", (1, 128), _INT32)._replace(
                short_description=(
                    "Mask to avoid performing attention on padding token indices "
                    "(1 = not masked, 0 = masked)"
                )
            ),
        ),
        "outputs": (
            _array("last_hidden_state", (1, 128, 512), _FLOAT32)._replace(
                short_description=(
                    "Sequence of hidden-states at the output of the last layer "
                    "of the model"
                )
            ),
            _array("pooler_output", (1, 512), _FLOAT32)._replace(
                short_description=(
                    "Last layer hidden-state of the first token of the sequence"
                )
            ),
        ),
        "predicted_feature_name": None,
        "predicted_probabilities_name": None,
        "short_description": "jina-embeddings-v2-small-en-airgap (feature-extraction)",
        "version_string": None,
        "author": None,
        "license": None,
        "user_defined": (
            ("co.huggingface.exporters.architecture", "JinaBertForMaskedLM"),
            ("co.huggingface.exporters.framework", "pytorch"),
            ("co.huggingface.exporters.name", "jina-embeddings-v2-small-en-airgap"),
            ("co.huggingface.exporters.precision", "float32"),
            ("co.huggingface.exporters.task", "feature-extraction"),
            ("com.github.apple.coremltools.source", "torch==2.0.0"),
            ("com.github.apple.coremltools.version", "7.0"),
            ("transformers_version", "4.26.0"),
        ),
        "program": (68, 32_890_368, 101, 249),
    },
}
for _generated in list(_EXPECTED)[:4]:
    _EXPECTED[_generated].update(
        version_string="0.0.1", author="Pitloom test suite", license="CC0-1.0"
    )


@pytest.fixture(name="fixture_bytes", scope="module")
def _fixture_bytes() -> dict[str, bytes]:
    return {name: (COREML_FIXTURES / name).read_bytes() for name in _EXPECTED}


@pytest.mark.parametrize("name", sorted(_EXPECTED))
def test_a_fixture_reads_as_the_bindings_read_it(
    name: str, fixture_bytes: dict[str, bytes]
) -> None:
    found = _read(fixture_bytes[name])._asdict()
    expected = dict(_EXPECTED[name])
    program = expected.pop("program", None)
    assert {k: found[k] for k in expected} == expected
    assert found["is_updatable"] is None  # false in every fixture
    assert found["type_members"] == (expected["model_type_number"],)
    assert found["functions"] == () and found["io_function"] is None
    assert found["unread"] == ()
    counted = found["ml_program"]
    if program is None:
        assert counted is None
        return
    blobs, blob_elements, immediates, immediate_elements = program
    assert counted.unread is None
    assert len(counted.blob_shapes) == counted.blob_references == blobs
    assert sum(math.prod(s) for s in counted.blob_shapes) == blob_elements
    assert len(counted.immediate_shapes) == immediates
    assert sum(math.prod(s) for s in counted.immediate_shapes) == immediate_elements
    assert counted.blob_files == ("@model_path/weights/weight.bin",)


@pytest.mark.parametrize("name", sorted(_EXPECTED))
def test_a_file_object_and_a_buffer_read_alike(
    name: str, fixture_bytes: dict[str, bytes]
) -> None:
    data = fixture_bytes[name]
    assert read_coreml(io.BytesIO(data), _LIMITS) == _read(data)


# The three made-up files of the measurement's generated-edge/ folder: Pitloom's
# recognition (08, a byte under 0x80, 12) rejects all three, so the scanner
# would never route them here; the reader still reads them.
_IDENTITY_IO = bytes.fromhex("0a070a01781a02120052070a01791a021200")


@pytest.mark.parametrize(
    ("data", "spec", "io_read"),
    [
        (bytes.fromhex("0801a23800"), 1, False),
        (bytes.fromhex("1212") + _IDENTITY_IO + bytes.fromhex("a23800"), None, True),
        (
            bytes.fromhex("08c8011212") + _IDENTITY_IO + bytes.fromhex("a23800"),
            200,
            True,
        ),
    ],
    ids=["no-description", "version-0", "version-200"],
)
def test_the_edge_files_read(data: bytes, spec: int | None, io_read: bool) -> None:
    found = _read(data)
    assert found.specification_version == spec
    assert (found.model_type, found.model_type_number) == ("identity", 900)
    names = ([f.name for f in found.inputs], [f.name for f in found.outputs])
    assert names == ((["x"], ["y"]) if io_read else ([], []))
    if io_read:
        assert found.inputs[0].type_name == "doubleType"


def test_an_empty_file_is_an_empty_model() -> None:
    found = _read(b"")
    assert found.specification_version is None and found.model_type is None
    assert found.type_members == () and found.inputs == ()
    assert found.user_defined == ()


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0, None), (6, 6), (-1, -1), (2**32 + 7, 7)],
    ids=["zero-absent", "six", "negative", "truncated-to-int32"],
)
def test_the_specification_version_is_an_int32(
    value: int, expected: int | None
) -> None:
    assert _read(vfield(1, value)).specification_version == expected


@pytest.mark.parametrize(("value", "expected"), [(0, None), (1, True), (2, True)])
def test_is_updatable_is_set_or_absent(value: int, expected: bool | None) -> None:
    assert _read(vfield(10, value)).is_updatable is expected


def test_a_field_of_the_wrong_wire_type_is_skipped_as_unknown() -> None:
    found = _read(lfield(1, b"\x06") + vfield(2, 1) + vfield(502, 3))
    assert found.specification_version is None
    assert found.model_type is None and found.type_members == ()


def test_a_zero_length_type_member_is_present() -> None:
    found = _read(model(lfield(900, b"")))
    assert (found.model_type, found.model_type_number) == ("identity", 900)


def test_two_type_members_the_last_wins_and_both_are_listed() -> None:
    found = _read(model(lfield(500, b""), lfield(400, b"")))
    assert (found.model_type, found.type_members) == ("glmClassifier", (500, 400))


def test_an_unknown_type_member_is_reported_by_number() -> None:
    found = _read(model(lfield(4242, b"\x08\x01")))
    assert (found.model_type, found.model_type_number) == (None, 4242)


def test_a_plain_field_below_the_type_range_is_no_member() -> None:
    assert _read(model(lfield(199, b"x"))).type_members == ()


def test_a_neural_network_member_is_passed_over_unread() -> None:
    """A 10 MB member costs no read: the reader seeks past it."""

    class _Counting(io.BytesIO):
        total = 0

        def read(self, size: int | None = -1, /) -> bytes:
            data = super().read(size)
            self.total += len(data)
            return data

    data = model(
        description(_input("x", lfield(2, b""))), lfield(500, b"\0" * (10 << 20))
    )
    handle = _Counting(data)
    found = read_coreml(handle, _LIMITS)
    assert found.model_type == "neuralNetwork" and found.ml_program is None
    assert handle.total < 200_000


@pytest.mark.parametrize(
    ("feature_type", "expected"),
    [
        (lfield(1, b""), {"type_name": "int64Type", "type_number": 1}),
        (
            lfield(4, vfield(1, 224) + vfield(2, 112) + vfield(3, 30)),
            {
                "type_name": "imageType",
                "image_width": 224,
                "image_height": 112,
                "color_space": 30,
            },
        ),
        (lfield(4, b""), {"type_name": "imageType"}),
        (
            multi_array([1, 0, 3], _FLOAT32) + vfield(1000, 1),
            {
                "type_name": "multiArrayType",
                "shape": (1, 0, 3),
                "data_type": _FLOAT32,
                "optional": True,
            },
        ),
        (
            lfield(5, vfield(1, 2) + vfield(1, 3) + packed(1, [4])),
            {"type_name": "multiArrayType", "shape": (2, 3, 4)},
        ),
        (lfield(5, packed(1, [-1])), {"type_name": "multiArrayType", "shape": (-1,)}),
        (lfield(5, vfield(2, 0)), {"type_name": "multiArrayType"}),
        (
            lfield(6, lfield(2, b"")),
            {"type_name": "dictionaryType", "key_type": "stringKeyType"},
        ),
        (
            lfield(6, lfield(2, b"") + lfield(1, b"")),
            {"type_name": "dictionaryType", "key_type": "int64KeyType"},
        ),
        (
            lfield(7, lfield(3, b"")),
            {"type_name": "sequenceType", "element_type": "stringType"},
        ),
        (
            lfield(8, lfield(1, packed(1, [1, 8]) + vfield(2, _INT32))),
            {"type_name": "stateType", "shape": (1, 8), "data_type": _INT32},
        ),
        (lfield(9, b""), {"type_name": None, "type_number": 9}),
        (
            lfield(2, b"") + lfield(3, b""),
            {"type_name": "stringType", "type_number": 3},
        ),
        (vfield(1000, 0), {"type_name": None}),
    ],
    ids=[
        "int64",
        "image",
        "image-empty",
        "array-optional",
        "array-unpacked-and-packed",
        "array-negative-dimension",
        "array-no-shape",
        "dictionary",
        "dictionary-last-wins",
        "sequence",
        "state",
        "unknown-member",
        "oneof-last-wins",
        "optional-false",
    ],
)
def test_a_feature_type_reads_what_its_member_states(
    feature_type: bytes, expected: dict[str, Any]
) -> None:
    found = _read(model(description(_input("f", feature_type)))).inputs[0]
    assert {k: getattr(found, k) for k in expected} == expected


def test_a_feature_without_a_type_keeps_its_name() -> None:
    found = _read(model(description(lfield(1, lfield(1, "x"))))).inputs
    assert found == (CoremlFeature("x"),)


def _user_defined(*entries: bytes) -> tuple[tuple[str, str], ...]:
    return _read(model(description(metadata(*entries)))).user_defined


def test_user_defined_is_sorted_by_key_whatever_the_file_order() -> None:
    forward = _user_defined(entry(100, "a", "1"), entry(100, "b", "2"))
    backward = _user_defined(entry(100, "b", "2"), entry(100, "a", "1"))
    assert forward == backward == (("a", "1"), ("b", "2"))


@pytest.mark.parametrize(
    ("entries", "expected"),
    [
        ((entry(100, "k", "1"), entry(100, "k", "2")), (("k", "2"),)),
        ((entry(100, None, "v"),), (("", "v"),)),
        ((entry(100, "k", None),), (("k", ""),)),
        ((lfield(100, b""),), (("", ""),)),
    ],
    ids=["duplicate-last-wins", "no-key", "no-value", "empty-entry"],
)
def test_a_user_defined_entry_follows_the_map_rules(
    entries: tuple[bytes, ...], expected: tuple[tuple[str, str], ...]
) -> None:
    assert _user_defined(*entries) == expected


def test_proto3_empty_metadata_strings_are_absent() -> None:
    found = _read(
        model(description(metadata(lfield(1, ""), lfield(2, "1.0"), lfield(3, ""))))
    )
    assert (found.short_description, found.version_string, found.author) == (
        None,
        "1.0",
        None,
    )


def test_a_repeated_singular_string_keeps_its_last_value() -> None:
    found = _read(model(description(lfield(11, "a"), lfield(11, "b"))))
    assert found.predicted_feature_name == "b"


def test_a_string_that_is_no_utf8_is_malformed() -> None:
    with pytest.raises(Malformed, match="not UTF-8"):
        _read(model(description(metadata(lfield(3, b"\xc3")))))


def _function(name: str, *parts: bytes) -> bytes:
    return lfield(20, lfield(1, name) + b"".join(parts))


_IN = lfield(2, feature("fx", lfield(2, b"")))
_OUT = lfield(3, feature("fy", lfield(2, b"")))


@pytest.mark.parametrize(
    ("parts", "io_function", "names"),
    [
        (
            (_function("main", _IN, _OUT, lfield(4, "fy")), lfield(21, "main")),
            "main",
            (["fx"], ["fy"]),
        ),
        ((_function("main", _IN, _OUT), lfield(21, "other")), None, ([], [])),
        ((_function("main", _IN, _OUT),), None, ([], [])),
        (
            (
                lfield(1, feature("top", lfield(2, b""))),
                _function("main", _IN, _OUT),
                lfield(21, "main"),
            ),
            None,
            (["top"], []),
        ),
    ],
    ids=["default-function", "default-unknown", "no-default", "top-level-kept"],
)
def test_a_multi_function_model_reads_its_default_function(
    parts: tuple[bytes, ...], io_function: str | None, names: tuple[list[str], ...]
) -> None:
    found = _read(model(description(*parts)))
    assert found.functions == ("main",)
    assert found.io_function == io_function
    assert ([f.name for f in found.inputs], [f.name for f in found.outputs]) == names
    if io_function:
        assert found.predicted_feature_name == "fy"
        assert found.default_function_name == "main"


def test_function_names_are_listed_in_file_order() -> None:
    found = _read(model(description(_function("b"), _function("a"), _function(""))))
    assert found.functions == ("b", "a")


@pytest.mark.parametrize(
    ("limits", "data", "bound", "check"),
    [
        (
            Limits(max_coreml_features=1),
            description(lfield(1, b""), lfield(1, b""), lfield(10, b"")),
            "max_coreml_features",
            lambda m: (len(m.inputs), len(m.outputs)) == (1, 1),
        ),
        (
            Limits(max_coreml_user_defined=1),
            description(metadata(entry(100, "a", "1"), entry(100, "b", "2"))),
            "max_coreml_user_defined",
            lambda m: m.user_defined == (("a", "1"),),
        ),
        (
            Limits(max_coreml_string_bytes=3),
            description(metadata(lfield(1, "abcd"), lfield(3, "abc"))),
            "max_coreml_string_bytes",
            lambda m: (m.short_description, m.author) == (None, "abc"),
        ),
        (
            Limits(max_coreml_total_string_bytes=4),
            description(metadata(lfield(1, "abc"), lfield(3, "de"))),
            "max_coreml_total_string_bytes",
            lambda m: (m.short_description, m.author) == ("abc", None),
        ),
        (
            Limits(max_coreml_shape_rank=2),
            description(
                _input("x", multi_array([1, 2, 3])), _input("y", multi_array([4]))
            ),
            "max_coreml_shape_rank",
            lambda m: (m.inputs[0].shape, m.inputs[1].shape) == (None, (4,)),
        ),
        (
            Limits(max_coreml_string_bytes=1),
            description(metadata(entry(100, "ab", "c"), entry(100, "d", "e"))),
            "max_coreml_string_bytes",
            lambda m: m.user_defined == (("d", "e"),),
        ),
    ],
    ids=[
        "features",
        "user-defined",
        "string",
        "total-strings",
        "shape-rank",
        "map-key",
    ],
)
def test_a_bound_reached_leaves_what_it_bounds_unread(
    limits: Limits, data: bytes, bound: str, check: Any
) -> None:
    found = _read(model(data), limits)
    assert found.unread == (bound,)
    assert check(found)


def test_the_work_budget_spent_outside_the_program_refuses_the_file() -> None:
    data = model(description(*(lfield(1, b"") for _ in range(10))))
    with pytest.raises(LimitExceeded) as caught:
        _read(data, Limits(max_coreml_work=5))
    assert caught.value.bound == "max_coreml_work"
    assert _read(data, Limits(max_coreml_work=12)).inputs  # 1 + 1 + 10 fields
