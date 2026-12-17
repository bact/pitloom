# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Integration tests for the ONNX metadata extractor against real ONNX
model fixtures (encoder-model-q4f16, gpt2-tiny-decoder, light-inception-v2,
resnet-tiny-beans, squeezenet1.1-7).

See also: test_onnx_mocked.py for the mocked onnx.ModelProto unit tests.
"""

# pylint: disable=missing-function-docstring
# pylint: disable=redefined-outer-name
# pylint: disable=use-implicit-booleaness-not-comparison

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.extract.ai_model.onnx import read_onnx
from tests.extract.ai_model.entry_text import from_stated, stated

_ONNX = Path(__file__).parent.parent.parent / "fixtures" / "aimodels" / "onnx"

_ONNX_FLOAT = "float32"  # TensorProto.FLOAT, by its NumPy name


# ---------------------------------------------------------------------------
# Integration tests -- real ONNX file (encoder-model-q4f16.onnx)
# Source: onnx-community/whisper-tiny-ONNX (~6.3 MB)
# Whisper tiny speech encoder, quantised Q4F16, two opset domains
# Require: onnx installed AND
#          tests/fixtures/aimodels/onnx/encoder-model-q4f16.onnx present
# ---------------------------------------------------------------------------

WHISPER_ENCODER_FIXTURE = _ONNX / "encoder-model-q4f16.onnx"


@pytest.fixture(scope="module")
def whisper_encoder_metadata() -> AiModelMetadata:
    """Extract metadata from the encoder-model-q4f16.onnx fixture once per session."""
    pytest.importorskip("onnx")
    if not WHISPER_ENCODER_FIXTURE.exists():
        pytest.skip(f"Fixture file not found: {WHISPER_ENCODER_FIXTURE}")
    return read_onnx(WHISPER_ENCODER_FIXTURE)


def test_whisper_encoder_format(whisper_encoder_metadata: AiModelMetadata) -> None:
    assert whisper_encoder_metadata.format_info.model_format == AiModelFormat.ONNX


def test_whisper_encoder_name(whisper_encoder_metadata: AiModelMetadata) -> None:
    # graph.name "main_graph" is an exporter default, not the model's name
    assert whisper_encoder_metadata.name is None
    assert "name" not in whisper_encoder_metadata.provenance


def test_whisper_encoder_opsets(whisper_encoder_metadata: AiModelMetadata) -> None:
    # Uses both the standard ai.onnx opset and com.microsoft extensions
    props = whisper_encoder_metadata.properties
    assert props.get("opset.ai.onnx") == "14"
    assert props.get("opset.com.microsoft") == "1"


def test_whisper_encoder_input(whisper_encoder_metadata: AiModelMetadata) -> None:
    inputs = whisper_encoder_metadata.inputs
    assert len(inputs) > 0
    inp = inputs[0]
    assert inp["name"] == "input_features"
    assert inp["dtype"] == _ONNX_FLOAT
    # Shape: [batch_size, 80, 3000]  (batch is dynamic)
    assert inp["shape"][1] == 80
    assert inp["shape"][2] == 3000


def test_whisper_encoder_output(whisper_encoder_metadata: AiModelMetadata) -> None:
    outputs = whisper_encoder_metadata.outputs
    assert len(outputs) > 0
    out = outputs[0]
    assert out["name"] == "last_hidden_state"
    assert out["dtype"] == _ONNX_FLOAT
    # Shape: [batch_size, 1500, 384]
    assert out["shape"][1] == 1500
    assert out["shape"][2] == 384


def test_whisper_encoder_provenance(whisper_encoder_metadata: AiModelMetadata) -> None:
    assert "input" in whisper_encoder_metadata.provenance
    assert "output" in whisper_encoder_metadata.provenance


# ---------------------------------------------------------------------------
# Integration tests -- real ONNX file (gpt2-tiny-decoder.onnx)
# Source: fxmarty/gpt2-tiny-onnx (~1.0 MB)
# GPT-2 causal LM decoder with KV-cache outputs; opset 13
# Require: onnx installed AND
#          tests/fixtures/aimodels/onnx/gpt2-tiny-decoder.onnx present
# ---------------------------------------------------------------------------

GPT2_DECODER_FIXTURE = _ONNX / "gpt2-tiny-decoder.onnx"


@pytest.fixture(scope="module")
def gpt2_decoder_metadata() -> AiModelMetadata:
    """Extract metadata from the gpt2-tiny-decoder.onnx fixture once per session."""
    pytest.importorskip("onnx")
    if not GPT2_DECODER_FIXTURE.exists():
        pytest.skip(f"Fixture file not found: {GPT2_DECODER_FIXTURE}")
    return read_onnx(GPT2_DECODER_FIXTURE)


def test_gpt2_decoder_format(gpt2_decoder_metadata: AiModelMetadata) -> None:
    assert gpt2_decoder_metadata.format_info.model_format == AiModelFormat.ONNX


def test_gpt2_decoder_name(gpt2_decoder_metadata: AiModelMetadata) -> None:
    assert gpt2_decoder_metadata.name is None  # graph.name "torch_jit"


def test_gpt2_decoder_opset(gpt2_decoder_metadata: AiModelMetadata) -> None:
    assert gpt2_decoder_metadata.properties.get("opset.ai.onnx") == "13"


def test_gpt2_decoder_inputs(gpt2_decoder_metadata: AiModelMetadata) -> None:
    input_names = {i["name"] for i in gpt2_decoder_metadata.inputs}
    assert "input_ids" in input_names
    assert "attention_mask" in input_names


def test_gpt2_decoder_logits_output(gpt2_decoder_metadata: AiModelMetadata) -> None:
    output_names = {o["name"] for o in gpt2_decoder_metadata.outputs}
    assert "logits" in output_names


def test_gpt2_decoder_kv_cache_outputs(gpt2_decoder_metadata: AiModelMetadata) -> None:
    # Decoder produces past key/value tensors for each transformer layer
    output_names = {o["name"] for o in gpt2_decoder_metadata.outputs}
    assert "present.0.key" in output_names
    assert "present.0.value" in output_names


def test_gpt2_decoder_provenance(gpt2_decoder_metadata: AiModelMetadata) -> None:
    assert "input" in gpt2_decoder_metadata.provenance
    assert "output" in gpt2_decoder_metadata.provenance


# ---------------------------------------------------------------------------
# Integration tests -- real ONNX file (light-inception-v2.onnx)
# Source: onnx/onnx GitHub (onnx/backend/test/data/light/light_inception_v2.onnx)
# Lightweight InceptionV2, opset 9; weight initializers listed as graph inputs
# Require: onnx installed AND
#          tests/fixtures/aimodels/onnx/light-inception-v2.onnx present
# ---------------------------------------------------------------------------

INCEPTION_V2_FIXTURE = _ONNX / "light-inception-v2.onnx"


@pytest.fixture(scope="module")
def inception_v2_metadata() -> AiModelMetadata:
    """Extract metadata from the light-inception-v2.onnx fixture once per session."""
    pytest.importorskip("onnx")
    if not INCEPTION_V2_FIXTURE.exists():
        pytest.skip(f"Fixture file not found: {INCEPTION_V2_FIXTURE}")
    return read_onnx(INCEPTION_V2_FIXTURE)


def test_inception_v2_format(inception_v2_metadata: AiModelMetadata) -> None:
    assert inception_v2_metadata.format_info.model_format == AiModelFormat.ONNX


def test_inception_v2_name(inception_v2_metadata: AiModelMetadata) -> None:
    assert inception_v2_metadata.name == "inception_v2"
    assert inception_v2_metadata.provenance["name"] == stated(
        "light-inception-v2.onnx", "/graph/name"
    )


def test_inception_v2_type_of_model(inception_v2_metadata: AiModelMetadata) -> None:
    # ONNX has no model-type field, and no node uses an ONNX-ML operator
    assert inception_v2_metadata.type_of_model is None
    assert "type_of_model" not in inception_v2_metadata.provenance


def test_inception_v2_opset(inception_v2_metadata: AiModelMetadata) -> None:
    # Opset 9 -- oldest opset in the test fixtures
    assert inception_v2_metadata.properties.get("opset.ai.onnx") == "9"


def test_inception_v2_data_input(inception_v2_metadata: AiModelMetadata) -> None:
    # IR version 3 lists the 486 weight initializers in graph.input too;
    # they are not inputs
    inputs = inception_v2_metadata.inputs
    assert len(inputs) == 1
    data_in = inputs[0]
    assert data_in["name"] == "data_0"
    assert data_in["dtype"] == _ONNX_FLOAT
    assert data_in["shape"] == [1, 3, 224, 224]


def test_inception_v2_output(inception_v2_metadata: AiModelMetadata) -> None:
    outputs = inception_v2_metadata.outputs
    assert len(outputs) == 1
    out = outputs[0]
    assert out["name"] == "prob_1"
    assert out["dtype"] == _ONNX_FLOAT
    assert out["shape"] == [1, 1000]


def test_inception_v2_provenance(inception_v2_metadata: AiModelMetadata) -> None:
    assert "input" in inception_v2_metadata.provenance
    assert "output" in inception_v2_metadata.provenance


# ---------------------------------------------------------------------------
# Integration tests -- real ONNX file (resnet-tiny-beans.onnx)
# Source: fxmarty/resnet-tiny-beans (~761 KB)
# ResNet fine-tuned for 3-class bean disease classification; opset 11
# Require: onnx installed AND
#          tests/fixtures/aimodels/onnx/resnet-tiny-beans.onnx present
# ---------------------------------------------------------------------------

RESNET_BEANS_FIXTURE = _ONNX / "resnet-tiny-beans.onnx"


@pytest.fixture(scope="module")
def resnet_beans_metadata() -> AiModelMetadata:
    """Extract metadata from the resnet-tiny-beans.onnx fixture once per session."""
    pytest.importorskip("onnx")
    if not RESNET_BEANS_FIXTURE.exists():
        pytest.skip(f"Fixture file not found: {RESNET_BEANS_FIXTURE}")
    return read_onnx(RESNET_BEANS_FIXTURE)


def test_resnet_beans_format(resnet_beans_metadata: AiModelMetadata) -> None:
    assert resnet_beans_metadata.format_info.model_format == AiModelFormat.ONNX


def test_resnet_beans_name(resnet_beans_metadata: AiModelMetadata) -> None:
    assert resnet_beans_metadata.name is None  # graph.name "torch_jit"


def test_resnet_beans_opset(resnet_beans_metadata: AiModelMetadata) -> None:
    assert resnet_beans_metadata.properties.get("opset.ai.onnx") == "11"


def test_resnet_beans_input(resnet_beans_metadata: AiModelMetadata) -> None:
    inputs = resnet_beans_metadata.inputs
    assert len(inputs) > 0
    inp = inputs[0]
    assert inp["name"] == "pixel_values"
    assert inp["dtype"] == _ONNX_FLOAT
    # Spatial dimensions 224x224 are fixed; batch and channels are dynamic
    assert inp["shape"][2] == 224
    assert inp["shape"][3] == 224


def test_resnet_beans_output(resnet_beans_metadata: AiModelMetadata) -> None:
    outputs = resnet_beans_metadata.outputs
    assert len(outputs) == 1
    assert outputs[0]["name"] == "logits"
    assert outputs[0]["dtype"] == _ONNX_FLOAT


def test_resnet_beans_provenance(resnet_beans_metadata: AiModelMetadata) -> None:
    assert "input" in resnet_beans_metadata.provenance
    assert "output" in resnet_beans_metadata.provenance


# ---------------------------------------------------------------------------
# Integration tests -- real ONNX file (squeezenet1.1-7.onnx)
# Require: onnx installed AND
#          tests/fixtures/aimodels/onnx/squeezenet1.1-7.onnx present
# ---------------------------------------------------------------------------

SQUEEZENET_FIXTURE = _ONNX / "squeezenet1.1-7.onnx"


@pytest.fixture(scope="module")
def squeezenet_metadata() -> AiModelMetadata:
    """Extract metadata from the squeezenet1.1-7.onnx fixture once per session."""
    pytest.importorskip("onnx")
    if not SQUEEZENET_FIXTURE.exists():
        pytest.skip(f"Fixture file not found: {SQUEEZENET_FIXTURE}")
    return read_onnx(SQUEEZENET_FIXTURE)


def test_onnx_integration_format(squeezenet_metadata: AiModelMetadata) -> None:
    assert squeezenet_metadata.format_info.model_format == AiModelFormat.ONNX


def test_onnx_integration_name(squeezenet_metadata: AiModelMetadata) -> None:
    # squeezenet1.1-7.onnx graph name is 'main'
    assert squeezenet_metadata.name == "main"
    assert squeezenet_metadata.provenance["name"] == stated(
        "squeezenet1.1-7.onnx", "/graph/name"
    )


def test_onnx_integration_no_description(squeezenet_metadata: AiModelMetadata) -> None:
    # The model has an empty doc_string
    assert squeezenet_metadata.description is None


def test_onnx_integration_no_version(squeezenet_metadata: AiModelMetadata) -> None:
    # model_version is 0 (not set)
    assert squeezenet_metadata.version is None


def test_onnx_integration_type_of_model(squeezenet_metadata: AiModelMetadata) -> None:
    # ONNX has no model-type field, and no node uses an ONNX-ML operator
    assert squeezenet_metadata.type_of_model is None
    assert "type_of_model" not in squeezenet_metadata.provenance


def test_onnx_integration_opset(squeezenet_metadata: AiModelMetadata) -> None:
    # Opset domain '' is normalised to 'ai.onnx'; version 7
    assert squeezenet_metadata.properties.get("opset.ai.onnx") == "7"


def test_onnx_integration_no_domain_property(
    squeezenet_metadata: AiModelMetadata,
) -> None:
    # Empty domain string is not stored as a property
    assert "domain" not in squeezenet_metadata.properties


def test_onnx_integration_inputs(squeezenet_metadata: AiModelMetadata) -> None:
    # First input is the image tensor 'data' with shape [1, 3, 224, 224]
    inputs = squeezenet_metadata.inputs
    assert len(inputs) == 1  # the 53 initializers in graph.input are left out
    data_input = inputs[0]
    assert data_input["name"] == "data"
    assert data_input["dtype"] == _ONNX_FLOAT
    assert data_input["shape"] == [1, 3, 224, 224]


def test_onnx_integration_outputs(squeezenet_metadata: AiModelMetadata) -> None:
    # Single output with shape [1, 1000] (1000 ImageNet classes)
    outputs = squeezenet_metadata.outputs
    assert len(outputs) == 1
    assert outputs[0]["name"] == "squeezenet0_flatten0_reshape0"
    assert outputs[0]["dtype"] == _ONNX_FLOAT
    assert outputs[0]["shape"] == [1, 1000]


def test_onnx_integration_provenance_fields(
    squeezenet_metadata: AiModelMetadata,
) -> None:
    assert "input" in squeezenet_metadata.provenance
    assert "output" in squeezenet_metadata.provenance


@pytest.mark.parametrize(
    ("fixture", "ir_version"),
    [
        (WHISPER_ENCODER_FIXTURE, "7"),
        (GPT2_DECODER_FIXTURE, "7"),
        (INCEPTION_V2_FIXTURE, "3"),
        (RESNET_BEANS_FIXTURE, "6"),
        (SQUEEZENET_FIXTURE, "3"),
    ],
    ids=lambda value: value.stem if isinstance(value, Path) else value,
)
def test_onnx_fixture_ir_version(fixture: Path, ir_version: str) -> None:
    """The IR versions tests/fixtures/aimodels/details/onnx.md documents."""
    pytest.importorskip("onnx")
    assert read_onnx(fixture).format_info.format_version == ir_version


def _stamped_model(path: Path, *props: tuple[str, str]) -> None:
    """Write a one-node ONNX model stamped the way PyThaiNLP stamps its
    models: exporter-default graph name, packed SemVer, metadata_props."""
    onnx = pytest.importorskip("onnx")
    helper = onnx.helper
    tensor = helper.make_tensor_value_info("x", onnx.TensorProto.FLOAT, [1])
    graph = helper.make_graph(
        [helper.make_node("Identity", ["x"], ["y"])],
        "torch_jit",
        [tensor],
        [helper.make_tensor_value_info("y", onnx.TensorProto.FLOAT, [1])],
    )
    model = helper.make_model(graph)
    model.domain = "org.example"
    model.model_version = (1 << 48) | (2 << 32) | 3
    for key, value in props:
        entry = model.metadata_props.add()
        entry.key, entry.value = key, value
    onnx.save(model, str(path))


def test_onnx_real_stamped_model(tmp_path: Path) -> None:
    """The mocked reader tests' fields, end to end through a real file."""
    path = tmp_path / "deepcut.onnx"
    _stamped_model(path, ("model_license", " Apache-2.0 "), ("model_author", "A, B"))
    meta = read_onnx(path)
    assert meta.name is None
    assert meta.resolve_name()[0] == "deepcut"
    assert meta.version == "1.2.3"
    assert meta.provenance["version"] == from_stated(
        "deepcut.onnx", "/model_version", "packed-version"
    )
    assert meta.license == "Apache-2.0"
    assert meta.type_of_model is None
    assert meta.properties["domain"] == "org.example"
    assert meta.properties["metadata_props.model_author"] == "A, B"


def test_onnx_real_repeated_key_keeps_last(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A real file with a repeated metadata_props key (which the ONNX checker
    rejects, but onnx.save writes) keeps the last value, with one warning."""
    path = tmp_path / "dup.onnx"
    _stamped_model(path, ("model_license", "MIT"), ("model_license", "Apache-2.0"))
    onnx = pytest.importorskip("onnx")
    assert len(onnx.load(str(path)).metadata_props) == 2  # the file repeats it
    with caplog.at_level(logging.WARNING, logger="pitloom.extract.ai_model.onnx"):
        meta = read_onnx(path)
    assert meta.license == "Apache-2.0"
    [record] = caplog.records
    assert record.name == "pitloom.extract.ai_model.onnx"
    assert "more than once" in record.getMessage()


@pytest.mark.parametrize(
    ("graph_name", "producer"),
    [
        ("merged", "onnx.quantize"),  # a merged decoder, quantised after
        ("mxnet_converted_model", ""),  # MXNet writes no producer
        ("spox_graph", "spox"),
    ],
)
def test_onnx_real_tool_default_graph_name_falls_back_to_the_stem(
    tmp_path: Path, graph_name: str, producer: str
) -> None:
    onnx = pytest.importorskip("onnx")
    graph = onnx.helper.make_graph([], graph_name, [], [])
    model = onnx.helper.make_model(graph, producer_name=producer)
    path = tmp_path / "decoder_model_merged.onnx"
    onnx.save(model, str(path))
    assert onnx.load(str(path)).graph.name == graph_name  # the file says it
    meta = read_onnx(path)
    assert meta.name is None
    assert "name" not in meta.provenance
    assert meta.resolve_name()[0] == "decoder_model_merged"
