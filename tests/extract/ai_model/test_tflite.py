# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The TensorFlow Lite adapter on built files: the fields and properties,
the count once per buffer, the converter's description rule, the Model
Metadata's mapping, the claim of every value, and how a failed read is
said.

See also: :mod:`pitloom.extract.ai_model.tflite`,
``formats/test_tflite.py`` (the reader), ``test_tflite_bounds.py`` (caps,
failures and a fuzz corpus through the adapter).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from pitloom.extract.ai_model._tflite_properties import tflite_properties
from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.formats import tflite as tflite_reader
from pitloom.extract.ai_model.tflite import read_tflite
from pitloom.logging_config import CODE_ATTR
from tests.extract.ai_model.entry_text import (
    from_stated,
    legacy,
    made,
    stated,
    stated_count,
)
from tests.fixtures.tflite_build import (
    Signature,
    buffer,
    model,
    offset_buffer,
    opcode,
    rich,
    shared_buffers,
    subgraph,
    tensor,
    tflite,
    with_metadata,
)

pytestmark = pytest.mark.platform  # a memory map, closed before the file goes

_COUNT_AT = "subgraphs.tensors, buffers"


def _write(tmp_path: Path, data: bytes, name: str = "m.tflite") -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


def test_a_rich_model_maps_every_field(tmp_path: Path) -> None:
    path = _write(tmp_path, rich())
    meta = read_tflite(path)
    info = meta.format_info
    assert (info.model_format, info.format_version) == ("tflite", "3")
    assert info.framework == "tensorflow-lite"
    assert meta.parameter_count == 7844  # buffer 1 once, though two tensors
    assert meta.inputs == [
        {
            "name": "features",
            "dtype": "int8",
            "shape": [1, 49, 40],
            "shape_signature": [-1, 49, 40],
        }
    ]
    assert meta.outputs == [{"name": "scores", "dtype": "int8", "shape": [1, 4]}]
    assert (meta.name, meta.version) == ("Keyword spotter", "1.2.0")
    assert meta.description == "Spots two words in audio features."
    assert (meta.license, meta.originators) == ("Apache-2.0", ["Example Lab"])
    assert meta.type_of_model is None and meta.quantization is None
    props = meta.properties
    assert (props["schema_version"], props["subgraph_count"]) == ("3", "2")
    assert (props["tensor_count"], props["buffer_count"]) == ("5", "5")
    assert props["weight_buffer_count"] == "2"
    assert props["min_runtime_version"] == "2.3.0"
    assert json.loads(props["operator"]) == ["CUSTOM", "FULLY_CONNECTED", "SOFTMAX"]
    assert json.loads(props["custom_operator"]) == ["AudioSpectrogram"]
    assert json.loads(props["tensor_type"]) == {"INT32": 1, "INT8": 4}
    default, tail = json.loads(props["signature_def"])
    assert default == {
        "key": "serving_default",
        "subgraph_index": 0,
        "input": ["features"],
        "output": ["scores"],
    }
    assert (tail["key"], tail["output"]) == ("tail", [])
    assert props["description"] == "MLIR Converted."  # the raw text kept
    assert props["TFLITE_METADATA.min_parser_version"] == "1.0.0"
    assert meta.raw_metadata["tensor_type"] == {"INT32": "1", "INT8": "4"}
    assert meta.raw_metadata_types["tensor_count"] == "integer"
    path.unlink()  # the file is closed: Windows refuses to remove a mapped one


def test_every_value_has_its_claim(tmp_path: Path) -> None:
    meta = read_tflite(_write(tmp_path, rich()))
    label, meta_at = "m.tflite", "TFLITE_METADATA#/"
    assert meta.provenance == {
        "format_version": stated(label, "/version"),
        "property.schema_version": stated(label, "/version"),
        "property.subgraph_count": made(label, "/subgraphs", "element-count"),
        "property.tensor_count": made(label, "subgraphs.tensors", "element-count"),
        "property.buffer_count": stated_count(label, "/buffers"),
        "property.weight_buffer_count": made(
            label, "subgraphs.tensors.buffer", "element-count"
        ),
        "property.min_runtime_version": stated(label, "min_runtime_version"),
        "property.operator": from_stated(
            label, "operator_codes.builtin_code", "code-lookup"
        ),
        "property.custom_operator": stated(label, "operator_codes.custom_code"),
        "property.tensor_type": from_stated(
            label, "subgraphs.tensors.type", "code-lookup"
        ),
        "property.metadata_name": stated(label, "metadata.name"),
        "property.signature_def": stated(label, "/signature_defs"),
        "description": stated(label, meta_at + "description"),
        "property.description": stated(label, "/description"),
        **{
            f"property.TFLITE_METADATA.{key}": stated(label, meta_at + key)
            for key in (
                "name",
                "description",
                "version",
                "author",
                "license",
                "min_parser_version",
            )
        },
        "name": stated(label, meta_at + "name"),
        "version": stated(label, meta_at + "version"),
        "license": legacy(label, meta_at + "license"),
        "author": stated(label, meta_at + "author"),
        "input": stated(label, "/subgraphs/0/inputs"),
        "output": stated(label, "/subgraphs/0/outputs"),
        "parameter_count": from_stated(label, _COUNT_AT, "tensor-element-sum"),
    }


@pytest.mark.parametrize(
    ("data", "count", "buffers"),
    [
        (shared_buffers(), 10, "2"),  # 25 counting every tensor
        (offset_buffer(), 8, "1"),  # the data after the FlatBuffer
        (tflite(model([subgraph([tensor([4], 1)])], [buffer()])), None, "0"),
        (tflite(model([])), None, "0"),
    ],
    ids=["shared", "offset", "no-data", "no-subgraph"],
)
def test_the_count_is_once_per_weight_buffer(
    tmp_path: Path, data: bytes, count: int | None, buffers: str
) -> None:
    meta = read_tflite(_write(tmp_path, data))
    assert meta.parameter_count == count
    assert meta.properties["weight_buffer_count"] == buffers
    assert ("parameter_count" in meta.provenance) is (count is not None)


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
    assert ("property.description" in meta.provenance) is (kept == "property")
    assert ("description" in meta.provenance) is (kept == "description")
    if kept == "description":
        assert meta.provenance["description"] == stated("m.tflite", "/description")


def test_the_model_metadata_states_the_model(tmp_path: Path) -> None:
    meta = read_tflite(_write(tmp_path, with_metadata()))
    assert meta.name == "Tiny classifier"
    assert meta.description == "Sorts inputs into two classes."
    assert meta.version == "v2"
    assert meta.originators == ["Example Team"]
    assert meta.license == "Apache License. Version 2.0"
    assert meta.properties["description"] == "MLIR Converted."
    # The metadata's description wins over a real ``Model.description`` too.
    real = with_metadata().replace(b"MLIR Converted.", b"A tiny model 01")
    meta = read_tflite(_write(tmp_path, real))
    assert meta.description == "Sorts inputs into two classes."
    assert meta.properties["description"] == "A tiny model 01"


@pytest.mark.parametrize(
    ("field", "blank"),
    [("name", b"Tiny classifier"), ("author", b"Example Team")],
)
def test_a_blank_metadata_field_is_absent(
    tmp_path: Path, field: str, blank: bytes
) -> None:
    data = with_metadata().replace(blank, b" " * len(blank))
    meta = read_tflite(_write(tmp_path, data))
    assert field not in meta.provenance
    assert (meta.name, meta.originators)[field == "author"] in (None, [])
    assert f"TFLITE_METADATA.{field}" in meta.properties  # kept as written


def test_a_blank_licence_is_no_licence(tmp_path: Path) -> None:
    data = with_metadata(licence="   ")
    meta = read_tflite(_write(tmp_path, data))
    assert meta.license is None and "license" not in meta.provenance


def test_an_author_with_a_comma_is_one_originator(tmp_path: Path) -> None:
    data = with_metadata().replace(b"Example Team", b"Doe, Jane   ")
    assert read_tflite(_write(tmp_path, data)).originators == ["Doe, Jane"]


def test_an_unknown_tensor_type_has_no_dtype_and_its_number(tmp_path: Path) -> None:
    data = tflite(model([subgraph([tensor([1], dtype=99)], [0])]))
    meta = read_tflite(_write(tmp_path, data))
    assert meta.inputs == [{"shape": [1]}]
    assert json.loads(meta.properties["tensor_type"]) == {"99": 1}


def test_an_unknown_operator_is_named_by_its_number(tmp_path: Path) -> None:
    data = tflite(model([subgraph([])], opcodes=[opcode(0, 250)]))
    meta = read_tflite(_write(tmp_path, data))
    assert json.loads(meta.properties["operator"]) == ["250"]


def test_no_subgraph_has_no_input_or_output(tmp_path: Path) -> None:
    meta = read_tflite(_write(tmp_path, tflite(model([]))))
    assert (meta.inputs, meta.outputs) == ([], [])
    assert "input" not in meta.provenance and "output" not in meta.provenance


def test_a_long_list_is_cut_with_one_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    codes = [opcode(32, 32, f"op{i:04}") for i in range(1001)]
    meta = read_tflite(_write(tmp_path, tflite(model([subgraph([])], opcodes=codes))))
    customs = json.loads(meta.properties["custom_operator"])
    assert len(customs) == 1000 and customs[-1] == "op0999"
    assert meta.provenance["property.custom_operator"] == stated(
        "m.tflite", "operator_codes.custom_code", " | Change: cut"
    )
    assert meta.provenance["property.operator"].endswith("Basis: declared")
    [record] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert "the first 1000 kept in property.custom_operator" in record.getMessage()


_NAMES = [f"in{i:04}" for i in range(1005)]


@pytest.mark.parametrize(
    ("signatures", "kept", "cut"),
    [
        (
            [("a", 0, _NAMES, ["out"]), ("b", 0, ["x"], ["y"])],
            [(1000, 0), (0, 0)],
            "input",
        ),
        (
            [("a", 0, _NAMES[:990], _NAMES), ("b", 0, ["x"], [])],
            [(990, 10), (0, 0)],
            "output",
        ),
        (
            [("a", 0, _NAMES[:500], _NAMES[:500]), ("b", 0, ["x"], [])],
            [(500, 500), (0, 0)],
            "input",
        ),
        (
            [("a", 0, _NAMES[:600], ["o"]), ("b", 0, ["x"], _NAMES[:398])],
            [(600, 1), (1, 398)],
            "",
        ),
    ],
    ids=["inputs", "outputs", "next-signature", "at-the-bound"],
)
def test_signature_names_are_cut_to_one_total_with_one_warning(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    signatures: list[Signature],
    kept: list[tuple[int, int]],
    cut: str,
) -> None:
    """The signatures' input and output names are kept to 1,000 of them all
    together, not per list: the cut said once, naming the list it fell in;
    exactly 1,000 cuts nothing."""
    data = tflite(model([subgraph([])], signatures=signatures))
    meta = read_tflite(_write(tmp_path, data))
    found = json.loads(meta.properties["signature_def"])
    assert [(len(s["input"]), len(s["output"])) for s in found] == kept
    assert found[0]["input"][:2] == list(signatures[0][2][:2])
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    if not cut:
        assert "Change" not in meta.provenance["property.signature_def"]
        assert not warnings
        return
    assert meta.provenance["property.signature_def"].endswith(" | Change: cut")
    [record] = warnings
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert record.getMessage().endswith(
        f"the first 1000 kept in property.signature_def.{cut}"
    )


def test_a_model_of_more_names_is_cut_to_the_total_named_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A model read past the default ``listed`` (here 5,000): every list
    past the total is cut, to none, and each list is named once."""
    signatures: list[Signature] = [
        ("a", 0, _NAMES, []),
        ("b", 0, ["x"], ["y"]),
        ("c", 0, ["z"], []),
    ]
    data = tflite(model([subgraph([])], signatures=signatures))
    found = tflite_reader.read_tflite(data, Limits(), 5000)
    properties, _ = tflite_properties(found, "m.tflite", {}, "m.tflite")
    kept = json.loads(properties["signature_def"])
    assert [(len(s["input"]), len(s["output"])) for s in kept] == [
        (1000, 0),
        (0, 0),
        (0, 0),
    ]
    [record] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert record.getMessage().endswith(
        "the first 1000 kept in property.signature_def.input, "
        "property.signature_def.output"
    )


def test_at_the_entry_bound_nothing_is_cut(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    codes = [opcode(32, 32, f"op{i:04}") for i in range(1000)]
    meta = read_tflite(_write(tmp_path, tflite(model([subgraph([])], opcodes=codes))))
    assert len(json.loads(meta.properties["custom_operator"])) == 1000
    assert "Change" not in meta.provenance["property.custom_operator"]
    assert not [r for r in caplog.records if r.levelno == logging.WARNING]
