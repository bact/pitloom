# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: CC0-1.0
"""Generate the four small Core ML test fixtures (coremltools 9.0).

Not imported by tests; the committed files are the reference. Bytes are
reproducible: no clock, fixed weights, and ``SerializeToString(
deterministic=True)``, because coremltools' own ``save_spec`` writes the
``userDefined`` map in an order that changes per process. Run from the
repository root, in a throwaway venv that is never a Pitloom dependency
(the coremltools native library need not load: only its generated protobuf
classes and pure-Python builders are used):

    python -m venv .coreml-venv
    .coreml-venv/bin/pip install coremltools==9.0 numpy
    .coreml-venv/bin/python \
        tests/fixtures/aimodels/details/coreml-reader-files/generate_fixtures.py

Writes ``nn-classifier.mlmodel``, ``tree-regressor.mlmodel``,
``glm-classifier.mlmodel`` and ``pipeline-scaler-glm.mlmodel`` beside this
script. The files stay in this folder, which no format discovery reads,
until the Core ML reader is registered; they then move to ``coreml/``
(``details/coreml-reader.md``).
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
)
from coremltools.models.tree_ensemble import (  # pyrefly: ignore[missing-import]
    TreeEnsembleRegressor,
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


if __name__ == "__main__":
    nn_classifier()
    tree_regressor()
    glm_classifier()
    pipeline_scaler_glm()
