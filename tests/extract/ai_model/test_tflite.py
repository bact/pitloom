# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The TensorFlow Lite adapter: each vendored real file against the values
the ``tflite`` bindings dumped for it (copied here as literals), the count
once per buffer, the converter's description rule, the Model Metadata's
mapping, the provenance strings and how a failed read is said.

See also: :mod:`pitloom.extract.ai_model.tflite`,
``formats/test_tflite.py`` (the reader) and ``test_tflite_bindings.py``
(the drift guard against the bindings).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import struct
from pathlib import Path
from typing import NoReturn

import pytest

from pitloom.extract.ai_model import tflite as adapter
from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.formats.flatbuffers import Budget, FlatBuffer
from pitloom.extract.ai_model.limits import ModelLimitExceeded, ModelOverCap
from pitloom.extract.ai_model.tflite import read_tflite
from pitloom.logging_config import CODE_ATTR
from tests.fixtures.tflite_build import (
    buffer,
    model,
    offset_buffer,
    opcode,
    shared_buffers,
    subgraph,
    tensor,
    tflite,
    with_metadata,
)

pytestmark = pytest.mark.platform  # a memory map, closed before the file goes

_DIR = Path(__file__).parents[2] / "fixtures" / "aimodels" / "tflite"
_COUNT_FIELD = "buffers holding data, each once by the shape of its first tensor"


def _write(tmp_path: Path, data: bytes, name: str = "m.tflite") -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


def _json(meta_value: str) -> object:
    return json.loads(meta_value)


def test_hello_world_float(tmp_path: Path) -> None:
    meta = read_tflite(_DIR / "hello_world_float.tflite")
    info = meta.format_info
    assert (info.model_format, info.format_version) == ("tflite", "3")
    assert info.framework == "tensorflow-lite"
    assert meta.parameter_count == 321
    assert meta.inputs == [
        {
            "name": "serving_default_dense_input:0",
            "dtype": "float32",
            "shape": [1, 1],
            "shape_signature": [-1, 1],
        }
    ]
    assert meta.outputs == [
        {
            "name": "StatefulPartitionedCall:0",
            "dtype": "float32",
            "shape": [1, 1],
            "shape_signature": [-1, 1],
        }
    ]
    # "MLIR Converted." is the converter's: no description, the text kept
    assert meta.description is None
    assert meta.properties["description"] == "MLIR Converted."
    assert meta.name is None and meta.version is None and meta.license is None
    assert meta.type_of_model is None and meta.quantization is None
    props = meta.properties
    assert (props["schema_version"], props["subgraph_count"]) == ("3", "1")
    assert (props["tensor_count"], props["buffer_count"]) == ("10", "13")
    assert props["weight_buffer_count"] == "6"
    assert props["min_runtime_version"] == "1.5.0"
    assert _json(props["operators"]) == ["FULLY_CONNECTED"]
    assert _json(props["tensor_types"]) == {"FLOAT32": 10}
    assert _json(props["metadata_names"]) == [
        "min_runtime_version",
        "CONVERSION_METADATA",
    ]
    assert _json(props["signature_defs"]) == [
        {
            "inputs": ["dense_input"],
            "key": "serving_default",
            "outputs": ["dense_2"],
            "subgraph_index": 0,
        }
    ]
    assert "custom_operators" not in props
    assert meta.raw_metadata["tensor_types"] == {"FLOAT32": "10"}
    assert meta.raw_metadata_types["tensor_count"] == "integer"
    # the file is closed: it can go (Windows refuses to remove a mapped file)
    copy = _write(tmp_path, (_DIR / "hello_world_float.tflite").read_bytes())
    read_tflite(copy)
    copy.unlink()


def test_micro_speech_quantized() -> None:
    meta = read_tflite(_DIR / "micro_speech_quantized.tflite")
    assert meta.parameter_count == 16656
    assert meta.inputs == [{"name": "Reshape_1", "dtype": "int8", "shape": [1, 1960]}]
    assert meta.outputs == [
        {"name": "labels_softmax", "dtype": "int8", "shape": [1, 4]}
    ]
    assert meta.description is None
    assert meta.properties["description"] == "TOCO Converted."
    # deprecated_builtin_code alone: named by the format's rule, not the
    # bindings' accessor
    assert _json(meta.properties["operators"]) == [
        "DEPTHWISE_CONV_2D",
        "FULLY_CONNECTED",
        "RESHAPE",
        "SOFTMAX",
    ]
    assert _json(meta.properties["tensor_types"]) == {"INT32": 3, "INT8": 7}
    assert "signature_defs" not in meta.properties


def test_multi_signatures() -> None:
    meta = read_tflite(_DIR / "multi_signatures.tflite")
    assert meta.parameter_count == 2
    assert [i["name"] for i in meta.inputs] == ["add_x:0"]  # the first subgraph's
    assert meta.properties["subgraph_count"] == "2"
    signatures = _json(meta.properties["signature_defs"])
    assert isinstance(signatures, list)
    assert [s["key"] for s in signatures] == ["add", "sub"]
    assert _json(meta.properties["operators"]) == ["ADD", "SUB"]


def test_test_model_and_its_custom_operator() -> None:
    meta = read_tflite(_DIR / "test_model.tflite")
    assert meta.parameter_count == 1
    assert [i["name"] for i in meta.inputs] == ["input0", "input1"]
    assert [o["shape"] for o in meta.outputs] == [[3], [3]]
    assert meta.description is None and "description" not in meta.properties
    assert _json(meta.properties["custom_operators"]) == ["testing_op"]
    assert _json(meta.properties["operators"]) == ["CONV_2D", "CUSTOM"]


def test_a_sparse_tensor_counts_dense() -> None:
    assert read_tflite(_DIR / "sparse_tensor.tflite").parameter_count == 16


def test_the_provenance_strings(tmp_path: Path) -> None:
    meta = read_tflite(_DIR / "hello_world_float.tflite")
    source = "Source: hello_world_float.tflite"
    assert meta.provenance["parameter_count"] == (
        f"{source} | Field: {_COUNT_FIELD} | Method: tensor_element_sum"
    )
    assert meta.provenance["format_version"] == f"{source} | Field: version"
    assert meta.provenance["inputs"] == f"{source} | Field: subgraphs[0].inputs"
    assert meta.provenance["properties.min_runtime_version"] == (
        f"{source} | Field: metadata min_runtime_version"
    )
    named = read_tflite(_write(tmp_path, with_metadata()))
    assert named.provenance["name"] == "Source: m.tflite | Field: TFLITE_METADATA.name"
    assert named.provenance["originators"] == (
        "Source: m.tflite | Field: TFLITE_METADATA.author"
    )


def test_a_buffer_shared_by_tensors_of_two_subgraphs_counts_once(
    tmp_path: Path,
) -> None:
    meta = read_tflite(_write(tmp_path, shared_buffers()))
    assert meta.parameter_count == 10  # 25 counting every tensor
    assert meta.properties["weight_buffer_count"] == "2"


def test_a_buffer_outside_the_flatbuffer_counts(tmp_path: Path) -> None:
    assert read_tflite(_write(tmp_path, offset_buffer())).parameter_count == 8


@pytest.mark.parametrize(
    ("description", "kept"),
    [
        ("MLIR Converted.", "property"),
        ("TOCO Converted.", "property"),
        ("main", "property"),  # the subgraph's name (MediaPipe BlazeFace)
        ("Detects faces.", "description"),
        ("  ", None),  # blank: nothing stated, recorded nowhere
        ("", None),
    ],
    ids=["mlir", "toco", "subgraph-name", "real", "blank", "empty"],
)
def test_a_converter_description_is_no_description(
    tmp_path: Path, description: str, kept: str | None
) -> None:
    data = tflite(model([subgraph([], name="main")], description=description))
    meta = read_tflite(_write(tmp_path, data))
    assert meta.description == (description if kept == "description" else None)
    assert ("description" in meta.properties) is (kept == "property")
    assert ("properties.description" in meta.provenance) is (kept == "property")
    if kept == "description":
        assert meta.provenance["description"] == "Source: m.tflite | Field: description"


def test_the_model_metadata_states_the_model(tmp_path: Path) -> None:
    meta = read_tflite(_write(tmp_path, with_metadata()))
    assert meta.name == "Tiny classifier"
    assert meta.description == "Sorts inputs into two classes."
    assert meta.version == "v2"
    assert meta.originators == ["Example Team"]
    assert meta.license == "Apache License. Version 2.0"
    assert meta.provenance["license"] == (
        "Source: m.tflite | Field: TFLITE_METADATA.license"
    )
    assert meta.properties["TFLITE_METADATA.min_parser_version"] == "1.0.0"
    assert meta.properties["description"] == "MLIR Converted."  # the raw text kept
    assert meta.properties["min_runtime_version"] == "2.3.0"


def test_an_author_with_a_comma_is_one_originator(tmp_path: Path) -> None:
    data = with_metadata().replace(b"Example Team", b"Doe, Jane   ")
    assert read_tflite(_write(tmp_path, data)).originators == ["Doe, Jane"]


def test_an_unknown_tensor_type_has_no_dtype_and_its_number(tmp_path: Path) -> None:
    data = tflite(model([subgraph([tensor([1], dtype=99)], [0])]))
    meta = read_tflite(_write(tmp_path, data))
    assert meta.inputs == [{"shape": [1]}]
    assert _json(meta.properties["tensor_types"]) == {"99": 1}


@pytest.mark.parametrize(
    ("data", "match"),
    [
        (b"", "not a readable TensorFlow Lite model"),
        ((_DIR / "tiny.tflite").read_bytes(), "vtable of the table at 28 has size 0"),
        (tflite(model([subgraph([])], version=2)), "schema version 2 is not 3"),
    ],
    ids=["empty", "placeholder", "version"],
)
def test_a_file_that_does_not_parse_is_a_value_error(
    tmp_path: Path, data: bytes, match: str
) -> None:
    with pytest.raises(ValueError, match=match):
        read_tflite(_write(tmp_path, data))


def test_a_declaration_past_the_end_is_a_bound_reason(tmp_path: Path) -> None:
    path = _write(tmp_path, offset_buffer(past_end=8))
    with pytest.raises(ModelLimitExceeded) as raised:
        read_tflite(path)
    assert raised.value.reason == "TF Lite buffer of 40 bytes, past the end of the file"
    data = bytearray(tflite(model([subgraph([])])))
    view = FlatBuffer(bytes(data), Budget(1 << 20, "b"))
    slot = view.root(b"TFL3").slot(2)  # Model.subgraphs
    assert slot is not None
    struct.pack_into("<I", data, view.follow(slot), 2**32 - 1)
    with pytest.raises(ModelLimitExceeded) as raised:
        read_tflite(_write(tmp_path, bytes(data), "v.tflite"))
    assert raised.value.reason == (
        "TF Lite vector of 4294967295 elements, more than the file holds"
    )


@pytest.mark.parametrize(
    ("bound", "limit", "reason"),
    [
        ("max_tflite_subgraphs", 1, "larger than the 1-entry TFLite-subgraphs cap"),
        ("max_tflite_weights", 1, "larger than the 1-entry TFLite-weights cap"),
        # a work budget, said in units (bytes looked at, 16 a table more),
        # never the file's size
        ("max_tflite_read_bytes", 64, "larger than the 64-unit TFLite-read cap"),
    ],
    ids=["count", "weights", "work"],
)
def test_a_bound_is_a_cap(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    bound: str,
    limit: int,
    reason: str,
) -> None:
    monkeypatch.setattr(adapter, "TFLITE_LIMITS", Limits(**{bound: limit}))
    path = _write(tmp_path, shared_buffers())  # two subgraphs, two weights
    with pytest.raises(ModelOverCap) as raised:
        read_tflite(path)
    cap = raised.value.cap
    assert (cap.limit, cap.reason, cap.model_format) == (limit, reason, "tflite")


@pytest.mark.parametrize(
    "error",
    [
        OverflowError("cannot fit 'int' into an index-sized integer"),
        ValueError("empty"),
    ],
    ids=["over-address-space", "emptied"],
)
def test_a_file_that_cannot_be_mapped_is_a_value_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    """A file over 2 GB on a 32-bit Python (``OverflowError``), or one
    emptied after its size was looked at, fails as any read does: only the
    documented exceptions leave the reader."""

    def refuse(*_args: object, **_kwargs: object) -> NoReturn:
        raise error

    monkeypatch.setattr(adapter, "mmap", refuse)
    path = _write(tmp_path, shared_buffers())
    with pytest.raises(
        ValueError, match="^Failed to read TensorFlow Lite file"
    ) as raised:
        read_tflite(path)
    assert raised.value.__cause__ is error


def test_a_long_list_is_cut_with_one_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    codes = [opcode(32, 32, f"op{i:04}") for i in range(1001)]
    meta = read_tflite(_write(tmp_path, tflite(model([subgraph([])], opcodes=codes))))
    customs = _json(meta.properties["custom_operators"])
    assert isinstance(customs, list) and len(customs) == 1000
    assert customs[-1] == "op0999"
    [record] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert "the first 1000 kept in properties.custom_operators" in record.getMessage()


def test_a_signature_s_long_inputs_are_cut_with_one_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A signature's inputs and outputs are cut as the other lists are:
    1,000 kept and the cut said, once for both signatures over it."""
    names = [f"in{i:04}" for i in range(1005)]
    signatures = [("a", 0, names, ["out"]), ("b", 0, names[:3], names)]
    data = tflite(model([subgraph([])], signatures=signatures))
    meta = read_tflite(_write(tmp_path, data))
    found = _json(meta.properties["signature_defs"])
    assert isinstance(found, list)
    first, second = found
    assert len(first["inputs"]) == 1000 and first["inputs"][-1] == "in0999"
    assert first["outputs"] == ["out"]
    assert len(second["inputs"]) == 3 and len(second["outputs"]) == 1000
    [record] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert (
        "the first 1000 kept in properties.signature_defs.inputs, "
        "properties.signature_defs.outputs"
    ) in record.getMessage()


def test_no_weight_is_no_count(tmp_path: Path) -> None:
    data = tflite(model([subgraph([tensor([4], 1)])], [buffer()]))
    meta = read_tflite(_write(tmp_path, data))
    assert meta.parameter_count is None
    assert "parameter_count" not in meta.provenance
