# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: CC0-1.0
"""Generate the nine small Core ML test fixtures (coremltools 9.0).

Not imported by tests; the committed files are the reference. The script
uses no clock, fixed weights, and ``SerializeToString(deterministic=True)``,
because coremltools' own ``save_spec`` writes the ``userDefined`` map in an
order that changes per process. Two runs with coremltools 9.0, numpy 2.5.5
and protobuf 7.36.2 on Python 3.13 (Linux) gave the nine committed files
byte for byte (2026-12-01); other versions and platforms were not tried.
Run from the repository root, in a throwaway venv that is never a Pitloom
dependency (the coremltools native library need not load: only its
generated protobuf classes and pure-Python builders are used):

    python -m venv .coreml-venv
    .coreml-venv/bin/pip install coremltools==9.0 numpy==2.5.5
    .coreml-venv/bin/python \
        tests/fixtures/aimodels/coreml/generate_fixtures.py

Writes ``nn-classifier.mlmodel``, ``tree-regressor.mlmodel``,
``glm-classifier.mlmodel``, ``pipeline-scaler-glm.mlmodel`` and three ML
Programs of one linear layer (128 x 64 weights and 128 biases: 8,320
parameters) beside this script (``details/coreml-reader.md``): plain
(``linear-ml-program.mlmodel``), palettised to 4 bits for iOS 16 (the
compressed weight held in a ``constexpr_lut_to_dense`` operation's
attributes) and linearly quantised for iOS 18 (a
``constexpr_blockwise_shift_scale`` operation whose data are inline input
bindings). Only each package's ``model.mlmodel`` is kept: the count needs no
weight file. coremltools stamps a conversion date; it is set to a fixed one.
Two more cover the description fields of those kinds of model: a stateful ML
Program for iOS 18 (``stateful-ml-program.mlmodel``: one ``state``, an
accumulator) and an updatable neural network
(``updatable-nn.mlmodel``: ``isUpdatable``, two ``trainingInput``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

# pyright: reportMissingImports=false
import coremltools as ct  # pyrefly: ignore[missing-import]
import numpy as np
from coremltools.models import datatypes  # pyrefly: ignore[missing-import]
from coremltools.models.neural_network import (  # pyrefly: ignore[missing-import]
    NeuralNetworkBuilder,
    SgdParams,
)
from coremltools.models.tree_ensemble import (  # pyrefly: ignore[missing-import]
    TreeEnsembleRegressor,
)
from coremltools.converters.mil import (  # pyrefly: ignore[missing-import]
    Builder as mb,
)
from coremltools.proto import Model_pb2  # pyrefly: ignore[missing-import]

HERE = Path(__file__).parent


def save_spec(spec: Any, name: str) -> None:
    """Write *spec* to *name* beside this script, map keys sorted."""
    (HERE / name).write_bytes(spec.SerializeToString(deterministic=True))


def describe(spec: Any, what: str) -> None:
    """Fill the metadata every fixture carries."""
    meta = spec.description.metadata
    meta.shortDescription = f"Pitloom test fixture: {what}"
    meta.author = "Pitloom test suite"
    meta.license = "CC0-1.0"
    meta.versionString = "0.0.1"
    meta.userDefined["com.github.apple.coremltools.version"] = ct.__version__
    meta.userDefined["com.github.apple.coremltools.source"] = "hand-built"


def nn_classifier() -> None:
    """A neural network classifier: inner product 4 -> 3, softmax, labels."""
    builder = NeuralNetworkBuilder(
        [("x", datatypes.Array(4))], [("probs", datatypes.Array(3))], mode="classifier"
    )
    weights = np.arange(12, dtype=np.float32).reshape(3, 4) / 10.0
    builder.add_inner_product(
        "ip",
        W=weights,
        b=np.zeros(3, np.float32),
        input_channels=4,
        output_channels=3,
        has_bias=True,
        input_name="x",
        output_name="ip_out",
    )
    builder.add_softmax("sm", input_name="ip_out", output_name="probs")
    builder.set_class_labels(
        ["a", "b", "c"], predicted_feature_name="label", prediction_blob="probs"
    )
    spec = builder.spec
    describe(spec, "neural network classifier")
    spec.description.input[0].shortDescription = "four features"
    save_spec(spec, "nn-classifier.mlmodel")


def tree_regressor() -> None:
    """A tree ensemble regressor of one branch and two leaves."""
    tree = TreeEnsembleRegressor(
        features=[("f0", datatypes.Double()), ("f1", datatypes.Double())], target="y"
    )
    tree.add_branch_node(0, 0, 0, 0.5, "BranchOnValueLessThanEqual", 1, 2)
    tree.add_leaf_node(0, 1, 1.0)
    tree.add_leaf_node(0, 2, 2.0)
    describe(tree.spec, "tree ensemble regressor")
    save_spec(tree.spec, "tree-regressor.mlmodel")


def glm_classifier() -> None:
    """A GLM classifier, built from the generated protobuf classes."""
    model = Model_pb2.Model()
    model.specificationVersion = 1
    inp = model.description.input.add()
    inp.name = "x"
    inp.type.multiArrayType.shape.append(2)
    inp.type.multiArrayType.dataType = Model_pb2.ArrayFeatureType.DOUBLE
    label = model.description.output.add()
    label.name = "label"
    label.type.int64Type.SetInParent()
    probability = model.description.output.add()
    probability.name = "classProbability"
    probability.type.dictionaryType.int64KeyType.SetInParent()
    model.description.predictedFeatureName = "label"
    model.description.predictedProbabilitiesName = "classProbability"
    glm = model.glmClassifier
    glm.weights.add().value.extend([0.25, -0.5])
    glm.offset.append(0.125)
    glm.postEvaluationTransform = glm.Logit
    glm.classEncoding = glm.ReferenceClass
    glm.int64ClassLabels.vector.extend([0, 1])
    describe(model, "GLM classifier")
    save_spec(model, "glm-classifier.mlmodel")


def pipeline_scaler_glm() -> None:
    """A pipeline: a scaler, then a GLM regressor."""
    pipeline = Model_pb2.Model()
    pipeline.specificationVersion = 4
    inp = pipeline.description.input.add()
    inp.name = "x"
    inp.type.multiArrayType.shape.append(2)
    inp.type.multiArrayType.dataType = Model_pb2.ArrayFeatureType.DOUBLE
    out = pipeline.description.output.add()
    out.name = "y"
    out.type.doubleType.SetInParent()
    scaler = pipeline.pipeline.models.add()
    scaler.specificationVersion = 1
    scaler.description.input.add().CopyFrom(inp)
    scaled = scaler.description.output.add()
    scaled.name = "xs"
    scaled.type.multiArrayType.CopyFrom(inp.type.multiArrayType)
    scaler.scaler.shiftValue.extend([0.0, 1.0])
    scaler.scaler.scaleValue.extend([1.0, 0.5])
    regressor = pipeline.pipeline.models.add()
    regressor.specificationVersion = 1
    regressor.description.input.add().CopyFrom(scaled)
    regressor.description.output.add().CopyFrom(out)
    regressor.glmRegressor.weights.add().value.extend([1.5, 2.5])
    regressor.glmRegressor.offset.append(0.0)
    describe(pipeline, "pipeline (scaler then GLM regressor)")
    save_spec(pipeline, "pipeline-scaler-glm.mlmodel")


#: The date coremltools stamps on a conversion, fixed so the bytes repeat.
CONVERSION_DATE = "2026-11-30"


def linear_program(target: Any) -> Any:
    """An ML Program of one linear layer, fixed float32 weights, for the
    deployment *target*."""

    @mb.program(input_specs=[mb.TensorSpec(shape=(1, 64))], opset_version=target)
    def prog(x: Any) -> Any:
        weight = np.random.RandomState(0).rand(128, 64).astype(np.float32)
        return mb.linear(x=x, weight=weight, bias=np.zeros(128, dtype=np.float32))

    return ct.convert(
        prog,
        convert_to="mlprogram",
        minimum_deployment_target=target,
        compute_precision=ct.precision.FLOAT32,
        skip_model_load=True,
    )


def save_program(model: Any, name: str, what: str) -> None:
    """Write *model*'s ``model.mlmodel`` to *name*, its conversion date
    fixed and the fixtures' texts set (coremltools' own ``userDefined``
    keys kept)."""
    spec = model.get_spec()
    meta = spec.description.metadata
    meta.shortDescription = f"Pitloom test fixture: {what}"
    meta.author = "Pitloom test suite"
    meta.license = "CC0-1.0"
    meta.versionString = "0.0.1"
    meta.userDefined["com.github.apple.coremltools.conversion_date"] = (
        CONVERSION_DATE
    )
    save_spec(spec, name)


def ml_programs() -> None:
    """A plain ML Program and two with compressed weights."""
    # pylint: disable-next=import-outside-toplevel
    import coremltools.optimize.coreml as cto  # pyrefly: ignore[missing-import]

    plain = linear_program(ct.target.iOS16)
    save_program(plain, "linear-ml-program.mlmodel", "ML Program, plain")
    palettised = cto.palettize_weights(
        plain,
        cto.OptimizationConfig(
            global_config=cto.OpPalettizerConfig(
                nbits=4, mode="uniform", weight_threshold=1
            )
        ),
    )
    save_program(
        palettised,
        "linear-ml-program-palettised.mlmodel",
        "ML Program, 4-bit palettised weights",
    )
    quantised = cto.linear_quantize_weights(
        linear_program(ct.target.iOS18),
        cto.OptimizationConfig(
            global_config=cto.OpLinearQuantizerConfig(
                mode="linear_symmetric", weight_threshold=1
            )
        ),
    )
    save_program(
        quantised,
        "linear-ml-program-quantised-ios18.mlmodel",
        "ML Program, linearly quantised weights (iOS 18)",
    )


def stateful_program() -> None:
    """An ML Program with one state: it adds its input to an accumulator."""
    fp16 = ct.converters.mil.mil.types.fp16

    @mb.program(
        input_specs=[
            mb.StateTensorSpec((1, 4), dtype=fp16),
            mb.TensorSpec((1, 4), dtype=fp16),
        ],
        opset_version=ct.target.iOS18,
    )
    def prog(acc: Any, x: Any) -> Any:
        total = mb.add(x=mb.read_state(input=acc), y=x)
        mb.coreml_update_state(state=acc, value=total)
        return total

    model = ct.convert(
        prog,
        convert_to="mlprogram",
        minimum_deployment_target=ct.target.iOS18,
        skip_model_load=True,
    )
    save_program(model, "stateful-ml-program.mlmodel", "ML Program with a state")


def updatable_network() -> None:
    """An updatable neural network: inner product 4 -> 3, trained by SGD
    against a mean squared error."""
    builder = NeuralNetworkBuilder(
        [("x", datatypes.Array(4))],
        [("y", datatypes.Array(3))],
        disable_rank5_shape_mapping=True,
    )
    builder.add_inner_product(
        "ip",
        W=np.ones((3, 4), np.float32),
        b=np.zeros(3, np.float32),
        input_channels=4,
        output_channels=3,
        has_bias=True,
        input_name="x",
        output_name="y",
    )
    builder.make_updatable(["ip"])
    builder.set_mean_squared_error_loss(
        name="loss", input_feature=("y", datatypes.Array(3))
    )
    builder.set_sgd_optimizer(SgdParams(lr=0.01, batch=1))
    builder.set_epochs(1)
    describe(builder.spec, "updatable neural network")
    save_spec(builder.spec, "updatable-nn.mlmodel")


if __name__ == "__main__":
    nn_classifier()
    tree_regressor()
    glm_classifier()
    pipeline_scaler_glm()
    ml_programs()
    stateful_program()
    updatable_network()
