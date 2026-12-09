# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: CC0-1.0
"""Generate the ONNX-ML test fixture ``linear-classifier-ml.onnx``.

A two-node graph of ``ai.onnx.ml`` operators built with ``onnx.helper``
from the literal numbers below: a ``Scaler`` (pre-processing, which names
no kind of model) then a ``LinearClassifier``. No training data, nothing
downloaded. Every field that could vary with the ``onnx`` release
(``ir_version``, the opset, the producer) is set here and the message is
serialised deterministically, so two runs write the same bytes
(``tests/extract/ai_model/test_onnx_ml_fixture.py`` holds the committed
file to that). Run from the repository root:

    python tests/fixtures/aimodels/onnx/generate_fixtures.py
"""

from __future__ import annotations

from pathlib import Path

import onnx
from onnx import TensorProto, helper

HERE = Path(__file__).parent
FIXTURE = HERE / "linear-classifier-ml.onnx"

ML_DOMAIN = "ai.onnx.ml"
IR_VERSION = 8
ML_OPSET = 1
GRAPH_NAME = "linear-classifier-example"
PRODUCER = "pitloom-fixture-generator"
# Two features, two classes: one row of coefficients per class.
OFFSET = [0.5, 1.5]
SCALE = [2.0, 0.25]
COEFFICIENTS = [1.0, -1.0, -1.0, 1.0]
INTERCEPTS = [0.25, -0.25]
CLASS_LABELS = [0, 1]


def build() -> bytes:
    """The fixture's bytes."""
    scaler = helper.make_node(
        "Scaler", ["x"], ["scaled"], domain=ML_DOMAIN, offset=OFFSET, scale=SCALE
    )
    classifier = helper.make_node(
        "LinearClassifier",
        ["scaled"],
        ["label", "scores"],
        domain=ML_DOMAIN,
        coefficients=COEFFICIENTS,
        intercepts=INTERCEPTS,
        classlabels_ints=CLASS_LABELS,
    )
    graph = helper.make_graph(
        [scaler, classifier],
        GRAPH_NAME,
        [helper.make_tensor_value_info("x", TensorProto.FLOAT, ["N", 2])],
        [
            helper.make_tensor_value_info("label", TensorProto.INT64, ["N"]),
            helper.make_tensor_value_info("scores", TensorProto.FLOAT, ["N", 2]),
        ],
    )
    model = helper.make_model(
        graph,
        opset_imports=[helper.make_opsetid(ML_DOMAIN, ML_OPSET)],
        producer_name=PRODUCER,
        producer_version="1",
        ir_version=IR_VERSION,
    )
    onnx.checker.check_model(model)
    return model.SerializeToString(deterministic=True)


if __name__ == "__main__":
    FIXTURE.write_bytes(build())
