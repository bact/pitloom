# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the Core ML adapter (``pitloom.extract.ai_model.coreml``),
calling :func:`read_coreml` directly: the reader is not registered yet.

Each fixture against the values the coremltools 9.0 bindings read (the
measurement dumps, copied as literals), the ML Program parameter counts,
``not_measured`` for every other model type, proto3 absence, the sorted
``userDefined`` properties, the provenance strings, the bounds said as
``over-cap``, and the ``coremltools`` writing-tool rule shared with a
compiled model.

See also: formats/test_coreml.py for the reader's own tests.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract.ai_model import coreml
from pitloom.extract.ai_model._coreml_fields import coremltools_version
from pitloom.extract.ai_model.coreml import read_coreml
from pitloom.extract.ai_model.directory_formats import compiled_metadata_facts
from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.limits import ModelOverCap
from pitloom.logging_config import CODE_ATTR
from tests.extract.ai_model.formats.protobuf_builders import (
    COREML_FIXTURES,
    const,
    description,
    entry,
    feature,
    lfield,
    metadata,
    ml_program,
    model,
    multi_array,
    tensor_type,
    vfield,
)
from tests.warning_helpers import logged_warnings

pytestmark = pytest.mark.platform  # files, a memory map

_LOGGER = "pitloom.extract.ai_model.coreml"
_NOT_READ = "Evidence: not_measured | Reason: weight-reader-missing"


def _write(tmp_path: Path, data: bytes, name: str = "m.mlmodel") -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


def _info_codes(caplog: pytest.LogCaptureFixture) -> list[str | None]:
    return [
        getattr(r, CODE_ATTR, None) for r in caplog.records if r.levelno == logging.INFO
    ]


def test_the_silero_ml_program_maps_as_onnx_maps_like_fields() -> None:
    meta = read_coreml(COREML_FIXTURES / "silero-vad-ml-program.mlmodel")
    info = meta.format_info
    assert (info.model_format, info.format_version) == (AiModelFormat.COREML, "6")
    assert (info.writing_tool, info.writing_tool_version) == ("coremltools", "9.0b1")
    assert info.framework is None and meta.name is None
    assert meta.description == "Silero VAD Unified Model (STFT + Encoder + Decoder)"
    assert meta.version == "6.0.0"
    assert meta.license is None
    assert meta.originators == ["Fluid Infernece + Silero Team"]
    assert meta.type_of_model == "neural network"
    assert meta.quantization is None
    # 13 blobs of 309,120 elements and 76 immediate values of 101.
    assert meta.parameter_count == 309_221
    assert meta.inputs == [
        {"name": n, "feature_type": "multiArrayType", "dtype": "float32", "shape": s}
        for n, s in (
            ("audio_input", [1, 576]),
            ("hidden_state", [1, 128]),
            ("cell_state", [1, 128]),
        )
    ]
    assert [o["shape"] for o in meta.outputs] == [[1, 1, 1], [1, 128], [1, 128]]
    tool = "description.metadata.userDefined.com.github.apple.coremltools.version"
    silero = "Source: silero-vad-ml-program.mlmodel"
    assert meta.provenance == {
        "format_version": "Source: silero-vad-ml-program.mlmodel | Field: "
        "specificationVersion",
        "writing_tool": f"{silero} | Field: {tool}",
        "writing_tool_version": f"{silero} | Field: {tool}",
        "description": "Source: silero-vad-ml-program.mlmodel | Field: "
        "description.metadata.shortDescription",
        "version": "Source: silero-vad-ml-program.mlmodel | Field: "
        "description.metadata.versionString",
        "originators": "Source: silero-vad-ml-program.mlmodel | Field: "
        "description.metadata.author",
        "type_of_model": "Source: silero-vad-ml-program.mlmodel | Field: Type | "
        "Method: coreml_model_type",
        "inputs": "Source: silero-vad-ml-program.mlmodel | Field: description.input",
        "outputs": "Source: silero-vad-ml-program.mlmodel | Field: description.output",
        "properties.specification_version": "Source: silero-vad-ml-program.mlmodel "
        "| Field: specificationVersion",
        "properties.model_type": "Source: silero-vad-ml-program.mlmodel | Field: Type",
        **{
            f"properties.user_defined.com.github.apple.coremltools.{key}": (
                "Source: silero-vad-ml-program.mlmodel | Field: "
                f"description.metadata.userDefined.com.github.apple.coremltools.{key}"
            )
            for key in ("conversion_date", "source", "source_dialect", "version")
        },
        "parameter_count": "Source: silero-vad-ml-program.mlmodel | Field: "
        "mlProgram const operations (val), shapes stated in the model file, "
        "weight file not read | "
        "Method: tensor_element_sum",
    }


def test_the_jina_ml_program_counts_each_constant_tensor() -> None:
    """68 blobs of 32,890,368 elements (REPORT and the bindings' dump: the
    Hub's 131,565,888-byte weight.bin is 4 bytes each plus headers) and 101
    immediate values of 249 elements (axes, epsilons, flags: stored tensors,
    counted as ONNX counts every initializer, never dtype-filtered)."""
    meta = read_coreml(
        COREML_FIXTURES / "jina-embeddings-v2-small-en-ml-program.mlmodel"
    )
    assert meta.parameter_count == 32_890_368 + 249
    assert meta.description == "jina-embeddings-v2-small-en-airgap (feature-extraction)"
    assert meta.version is meta.license is None and not meta.originators
    assert meta.format_info.writing_tool_version == "7.0"
    assert meta.inputs[0] == {
        "name": "input_ids",
        "description": "Indices of input sequence tokens in the vocabulary",
        "feature_type": "multiArrayType",
        "dtype": "int32",
        "shape": [1, 128],
    }
    keys = [k for k in meta.properties if k.startswith("user_defined.")]
    assert keys == sorted(keys) and len(keys) == 8
    assert meta.properties["user_defined.transformers_version"] == "4.26.0"
    assert meta.raw_metadata["specification_version"] == "6"
    assert meta.raw_metadata_types == {"specification_version": "integer"}


_GENERATED = {
    "nn-classifier.mlmodel": (
        "neural network classifier",
        "1",
        [
            {
                "name": "x",
                "description": "four features",
                "feature_type": "multiArrayType",
                "dtype": "float64",
                "shape": [4],
            }
        ],
        [
            {"name": "probs", "feature_type": "dictionaryType", "key_dtype": "string"},
            {"name": "label", "feature_type": "stringType", "dtype": "string"},
        ],
        {"predicted_feature_name": "label", "predicted_probabilities_name": "probs"},
    ),
    "glm-classifier.mlmodel": (
        "generalised linear classifier",
        "1",
        [
            {
                "name": "x",
                "feature_type": "multiArrayType",
                "dtype": "float64",
                "shape": [2],
            }
        ],
        [
            {"name": "label", "feature_type": "int64Type", "dtype": "int64"},
            {
                "name": "classProbability",
                "feature_type": "dictionaryType",
                "key_dtype": "int64",
            },
        ],
        {
            "predicted_feature_name": "label",
            "predicted_probabilities_name": "classProbability",
        },
    ),
    "tree-regressor.mlmodel": (
        "tree ensemble regressor",
        "1",
        [
            {"name": "f0", "feature_type": "doubleType", "dtype": "float64"},
            {"name": "f1", "feature_type": "doubleType", "dtype": "float64"},
        ],
        [{"name": "y", "feature_type": "doubleType", "dtype": "float64"}],
        {"predicted_feature_name": "y"},
    ),
    "pipeline-scaler-glm.mlmodel": (
        "pipeline",
        "4",
        [
            {
                "name": "x",
                "feature_type": "multiArrayType",
                "dtype": "float64",
                "shape": [2],
            }
        ],
        [{"name": "y", "feature_type": "doubleType", "dtype": "float64"}],
        {},
    ),
}


@pytest.mark.parametrize("name", sorted(_GENERATED))
def test_a_model_whose_weights_are_not_read_has_no_count(
    name: str, caplog: pytest.LogCaptureFixture
) -> None:
    type_of_model, version, inputs, outputs, predicted = _GENERATED[name]
    path = COREML_FIXTURES / name
    with caplog.at_level(logging.INFO, logger=_LOGGER):
        meta = read_coreml(path)
    assert meta.parameter_count is None
    assert meta.provenance["parameter_count"] == f"Source: {name} | {_NOT_READ}"
    assert caplog.messages == [
        f"FORMAT=coreml FILE={path}: no reader for the weights of this model type; "
        "parameter count not measured"
    ]
    assert _info_codes(caplog) == ["weight-reader-missing"]
    assert meta.type_of_model == type_of_model
    assert meta.format_info.format_version == version
    assert (meta.inputs, meta.outputs) == (inputs, outputs)
    assert meta.description and meta.description.startswith("Pitloom test fixture: ")
    assert (meta.version, meta.license, meta.originators) == (
        "0.0.1",
        "CC0-1.0",
        ["Pitloom test suite"],
    )
    assert (meta.format_info.writing_tool, meta.format_info.writing_tool_version) == (
        "coremltools",
        "9.0",
    )
    assert {k: meta.properties[k] for k in predicted} == predicted
    assert meta.properties["user_defined.com.github.apple.coremltools.source"] == (
        "hand-built"
    )


@pytest.mark.parametrize(
    ("data", "absent"),
    [
        (model(lfield(900, b""), spec=None), "format_version"),
        (model(lfield(900, b""), spec=0), "format_version"),
        (
            model(description(metadata(lfield(1, " "), lfield(2, ""), lfield(4, "")))),
            "description",
        ),
        (model(description(metadata(lfield(3, "  ")))), "originators"),
    ],
    ids=["spec-absent", "spec-0", "blank-strings", "blank-author"],
)
def test_proto3_absence_records_nothing(
    tmp_path: Path, data: bytes, absent: str
) -> None:
    meta = read_coreml(_write(tmp_path, data))
    assert absent not in meta.provenance
    assert meta.format_info.format_version is None or absent != "format_version"
    assert meta.description is meta.version is meta.license is None
    assert not meta.originators


def test_a_negative_specification_version_is_kept_as_a_property_only(
    tmp_path: Path,
) -> None:
    meta = read_coreml(_write(tmp_path, model(spec=-3)))
    assert meta.format_info.format_version is None
    assert meta.properties["specification_version"] == "-3"


def test_user_defined_properties_are_sorted_and_kept_verbatim(tmp_path: Path) -> None:
    entries = (entry(100, "z", " spaced "), entry(100, "a", ""), entry(100, "m|x", "1"))
    meta = read_coreml(_write(tmp_path, model(description(metadata(*entries)))))
    assert list(meta.properties) == [
        "specification_version",
        "user_defined.a",
        "user_defined.m|x",
        "user_defined.z",
    ]
    assert meta.properties["user_defined.z"] == " spaced "
    assert meta.properties["user_defined.a"] == ""
    # A "|" in a key is escaped, never read as a second segment.
    assert meta.provenance["properties.user_defined.m|x"].count(" | ") == 1


def test_writing_tool_rule_agrees_with_a_compiled_models() -> None:
    """Drift guard: the ``.mlmodel`` and the ``metadata.json`` of a compiled
    model give the same writing-tool facts for the same version value."""
    key = "com.github.apple.coremltools.version"
    for value in ("9.0", " 7.0 ", "", "  ", "9.0b1", 7, None, True):
        compiled = [
            (field, stated)
            for field, stated, _key in compiled_metadata_facts(
                json.dumps(
                    [
                        {
                            "metadataOutputVersion": "3.0",
                            "userDefinedMetadata": {key: value},
                        }
                    ]
                ).encode()
            )
            if field.startswith("writing_tool")
        ]
        version = coremltools_version({key: value})
        mine = (
            []
            if version is None
            else [
                ("writing_tool", "coremltools"),
                ("writing_tool_version", version),
            ]
        )
        assert mine == compiled, value


@pytest.mark.parametrize(
    ("member", "label"),
    [
        (500, "neural network"),
        (502, "neural network"),
        (555, None),
        (3000, None),
        (7777, None),
    ],
    ids=["neural-network", "ml-program", "custom-model", "serialized-model", "unknown"],
)
def test_type_of_model_is_the_members_label(
    tmp_path: Path, member: int, label: str | None
) -> None:
    meta = read_coreml(_write(tmp_path, model(lfield(member, b""))))
    assert meta.type_of_model == label
    assert ("type_of_model" in meta.provenance) is (label is not None)
    if member == 7777:
        assert meta.properties["model_type_field"] == "7777"
        assert meta.raw_metadata_types["model_type_field"] == "integer"


def test_several_type_members_and_is_updatable_are_properties(tmp_path: Path) -> None:
    meta = read_coreml(
        _write(tmp_path, model(vfield(10, 1), lfield(400, b""), lfield(500, b"")))
    )
    assert meta.properties["type_members"] == "[400,500]"
    assert meta.properties["model_type"] == "neuralNetwork"
    assert meta.properties["is_updatable"] == "true"
    assert meta.raw_metadata_types["is_updatable"] == "boolean"


def test_a_multi_function_model_takes_its_default_functions_io(tmp_path: Path) -> None:
    function = lfield(
        20,
        lfield(1, "main")
        + lfield(2, feature("x", multi_array([2], 65552)))
        + lfield(3, feature("y", lfield(7, lfield(1, b"")))),
    )
    other = lfield(20, lfield(1, "other"))
    data = model(description(function, other, lfield(21, "main")), ml_program())
    meta = read_coreml(_write(tmp_path, data))
    assert meta.inputs == [
        {
            "name": "x",
            "feature_type": "multiArrayType",
            "dtype": "float16",
            "shape": [2],
        }
    ]
    assert meta.outputs == [
        {"name": "y", "feature_type": "sequenceType", "element_dtype": "int64"}
    ]
    assert meta.provenance["inputs"].endswith("Field: description.functions.input")
    assert meta.properties["functions"] == '["main","other"]'
    assert meta.properties["default_function_name"] == "main"
    assert meta.parameter_count is None and "parameter_count" not in meta.provenance


@pytest.mark.parametrize(
    ("feature_type", "spec"),
    [
        (
            lfield(4, vfield(1, 224) + vfield(2, 224) + vfield(3, 20)),
            {
                "feature_type": "imageType",
                "width": 224,
                "height": 224,
                "color_space": "RGB",
            },
        ),
        (lfield(4, vfield(3, 99)), {"feature_type": "imageType"}),
        (multi_array([3], 999), {"feature_type": "multiArrayType", "shape": [3]}),
        (lfield(9, b""), {"feature_type_field": 9}),
        (
            lfield(1, b"") + vfield(1000, 1),
            {"feature_type": "int64Type", "dtype": "int64", "optional": True},
        ),
        (b"", {}),
    ],
    ids=[
        "image",
        "unknown-colour-space",
        "unknown-dtype",
        "unknown-member",
        "optional",
        "no-type",
    ],
)
def test_a_feature_is_described_as_its_member_states(
    tmp_path: Path, feature_type: bytes, spec: dict[str, Any]
) -> None:
    data = model(description(lfield(1, feature("f", feature_type))))
    assert read_coreml(_write(tmp_path, data)).inputs == [{"name": "f", **spec}]


def test_an_unreadable_file_is_a_value_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not a readable Core ML model: .*wire type 3"):
        read_coreml(_write(tmp_path, b"\x0b"))
    with pytest.raises(ValueError, match="Failed to read Core ML file"):
        read_coreml(tmp_path)


@pytest.mark.parametrize(
    "data",
    [b"", (COREML_FIXTURES / "tiny.mlmodel").read_bytes()],
    ids=["empty", "tiny-fixture"],
)
def test_a_file_that_names_no_model_type_has_no_count_silently(
    tmp_path: Path, data: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    """No ``Type`` member: the file stores no weights, so no count and no
    ``not_measured`` entry or line (absent source data is not a deviation)."""
    with caplog.at_level(logging.INFO, logger=_LOGGER):
        meta = read_coreml(_write(tmp_path, data))
    assert meta.format_info.model_format is AiModelFormat.COREML
    assert meta.parameter_count is None
    assert "parameter_count" not in meta.provenance
    assert not caplog.records


def test_a_type_the_reader_does_not_know_still_says_its_weights_are_not_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A ``Type`` member of an unknown number stores weights the reader
    cannot read: ``weight-reader-missing``, as a known classical type."""
    with caplog.at_level(logging.INFO, logger=_LOGGER):
        meta = read_coreml(_write(tmp_path, model(lfield(7777, b""))))
    assert meta.parameter_count is None
    assert meta.provenance["parameter_count"] == f"Source: m.mlmodel | {_NOT_READ}"
    assert _info_codes(caplog) == ["weight-reader-missing"]


@pytest.mark.parametrize(
    ("limits", "data", "warning"),
    [
        (
            Limits(max_coreml_features=1),
            model(description(lfield(1, b""), lfield(1, b""))),
            "larger than the 1-entry Core-ML-feature cap; the rest of the list "
            "not read",
        ),
        (
            Limits(max_coreml_user_defined=1),
            model(description(metadata(entry(100, "a", "1"), entry(100, "b", "2")))),
            "larger than the 1-entry Core-ML-userDefined cap; the rest of userDefined "
            "not read",
        ),
        (
            Limits(max_coreml_string_bytes=2),
            model(description(metadata(lfield(1, "abc")))),
            "larger than the 2-byte Core-ML-string cap; longer strings not read",
        ),
        (
            Limits(max_coreml_shape_rank=1),
            model(description(lfield(1, feature("x", multi_array([1, 2]))))),
            "larger than the 1-element Core-ML-shape cap; longer shapes not read",
        ),
    ],
    ids=["features", "user-defined", "string", "shape-rank"],
)
def test_a_bound_reached_is_said_once_as_over_cap(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    tmp_path: Path,
    limits: Limits,
    data: bytes,
    warning: str,
) -> None:
    monkeypatch.setattr(coreml, "COREML_LIMITS", limits)
    path = _write(tmp_path, data)
    read_coreml(path)
    assert logged_warnings(caplog) == [f"FORMAT=coreml FILE={path}: {warning}"]


def test_an_ml_program_walk_stopped_by_a_bound_is_not_measured(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, tmp_path: Path
) -> None:
    monkeypatch.setattr(coreml, "COREML_LIMITS", Limits(max_coreml_operations=1))
    path = _write(
        tmp_path, model(ml_program(const(tensor_type(4)), const(tensor_type(4))))
    )
    meta = read_coreml(path)
    assert meta.parameter_count is None
    assert meta.provenance["parameter_count"] == (
        "Source: m.mlmodel | Evidence: not_measured | Reason: over-cap"
    )
    assert logged_warnings(caplog) == [
        f"FORMAT=coreml FILE={path}: larger than the 1-item ML-Program-operation cap; "
        "parameter count not recorded"
    ]


def test_a_string_bound_that_stops_the_walk_says_the_count_is_left_out(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, tmp_path: Path
) -> None:
    limits = Limits(max_coreml_string_bytes=4, max_coreml_name_bytes=4)
    monkeypatch.setattr(coreml, "COREML_LIMITS", limits)
    blob = const(tensor_type(4), blob=("weights.bin", 0))
    data = model(description(metadata(lfield(1, "abcde"))), ml_program(blob))
    path = _write(tmp_path, data)
    read_coreml(path)
    shown = f"FORMAT=coreml FILE={path}: larger than the 4-byte"
    assert logged_warnings(caplog) == [
        f"{shown} Core-ML-string cap; longer strings not read",
        f"{shown} ML-Program-name cap; parameter count not recorded",
    ]


def test_the_work_budget_spent_before_the_walk_is_a_model_over_its_cap(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(coreml, "COREML_LIMITS", Limits(max_coreml_work=3))
    with pytest.raises(ModelOverCap) as caught:
        read_coreml(_write(tmp_path, model(description(*[lfield(1, b"")] * 5))))
    assert (caught.value.cap.limit, caught.value.cap.purpose) == (3, "Core-ML-read")
    assert caught.value.cap.model_format is None  # the scanner names the format


def test_an_ml_program_with_an_unknown_dimension_warns_and_has_no_count(
    caplog: pytest.LogCaptureFixture, tmp_path: Path
) -> None:
    path = _write(tmp_path, model(ml_program(const(tensor_type(2, None)))))
    assert read_coreml(path).parameter_count is None
    (message,) = logged_warnings(caplog)
    assert "None" in message and "parameter count not recorded" in message
