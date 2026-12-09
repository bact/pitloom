# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""ONNX inputs, outputs and type of model on small graphs built with
``onnx.helper``: dtype names, initializers listed as inputs, no type
without an operator that names one.

See also: test_onnx_integration.py (the real fixtures),
test_onnx_mocked.py (a mocked ``onnx.ModelProto``) and
test_onnx_ml_type.py (the type an ONNX-ML operator gives).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pitloom.extract.ai_model.onnx import read_onnx
from tests.extract.ai_model.entry_text import stated

onnx = pytest.importorskip("onnx")
helper = onnx.helper
TensorProto = onnx.TensorProto


# pylint: disable-next=too-many-arguments
def _save(
    path: Path,
    graph_inputs: list[Any],
    *,
    initializers: tuple[str, ...] = (),
    sparse: tuple[str, ...] = (),
    opsets: tuple[tuple[str, int], ...] = (("", 13),),
    node_domain: str = "",
    out_type: int = TensorProto.FLOAT,
) -> Path:
    """An Identity graph from the first input, *initializers* (dense) and
    *sparse* (sparse) weights named as given, IR version 3 so weights may
    also be listed as inputs."""
    first = graph_inputs[0].name
    weights = [
        helper.make_tensor(name, TensorProto.FLOAT, [1], [1.0]) for name in initializers
    ]
    sparse_weights = [
        helper.make_sparse_tensor(
            helper.make_tensor(name, TensorProto.FLOAT, [1], [1.0]),
            helper.make_tensor(name + "_i", TensorProto.INT64, [1], [0]),
            [1],
        )
        for name in sparse
    ]
    graph = helper.make_graph(
        [helper.make_node("Identity", [first], ["y"], domain=node_domain)],
        "main",
        graph_inputs,
        [helper.make_tensor_value_info("y", out_type, ["N"])],
        weights,
        sparse_initializer=sparse_weights,
    )
    model = helper.make_model(
        graph, opset_imports=[helper.make_opsetid(d, v) for d, v in opsets]
    )
    model.ir_version = 3
    onnx.save(model, str(path))
    return path


def _value_info(name: str, elem_type: int = TensorProto.FLOAT) -> Any:
    return helper.make_tensor_value_info(name, elem_type, ["N"])


def test_every_element_type_is_a_name_never_its_number(tmp_path: Path) -> None:
    """dtype is NumPy's name where NumPy has the type, else ONNX's own,
    lowercased (not the raw TensorProto enum)."""
    values = [v for _, v in TensorProto.DataType.items() if v]
    inputs = [_value_info(f"x{v}", v) for v in values]
    meta = read_onnx(_save(tmp_path / "m.onnx", inputs))
    dtypes = {spec["name"]: spec["dtype"] for spec in meta.inputs}
    assert len(dtypes) == len(values)
    for value in values:
        dtype = dtypes[f"x{value}"]
        assert isinstance(dtype, str)
        numpy_dtype = helper.tensor_dtype_to_np_dtype(value)
        # NumPy's own type (not ml_dtypes' bfloat16, float8, ...; not object)
        if numpy_dtype.type.__module__ == "numpy" and numpy_dtype.kind != "O":
            assert dtype == numpy_dtype.name
        else:
            assert dtype == TensorProto.DataType.Name(value).lower()
    assert dtypes[f"x{TensorProto.FLOAT}"] == "float32"
    assert dtypes[f"x{TensorProto.STRING}"] == "string"
    assert dtypes[f"x{TensorProto.BFLOAT16}"] == "bfloat16"
    assert meta.outputs == [{"name": "y", "dtype": "float32", "shape": ["N"]}]


@pytest.mark.parametrize(
    ("ir_version", "names"),
    [(3, ["x"]), (4, ["x", "w", "s"]), (8, ["x", "w", "s"])],
    ids=["ir3", "ir4", "ir8"],
)
def test_initializers_listed_as_inputs_are_inputs_from_ir4(
    tmp_path: Path, ir_version: int, names: list[str]
) -> None:
    """An IR version 3 graph lists its weights in graph.input; from IR 4 on, a
    name in both is an input its initializer defaults."""
    inputs = [_value_info("x"), _value_info("w"), _value_info("s")]
    path = _save(tmp_path / "m.onnx", inputs, initializers=("w",), sparse=("s",))
    model = onnx.load(str(path))
    model.ir_version = ir_version
    onnx.save(model, str(path))
    meta = read_onnx(path)
    assert [spec["name"] for spec in meta.inputs] == names
    assert meta.inputs[0] == {"name": "x", "dtype": "float32", "shape": ["N"]}
    assert meta.provenance["input"] == stated("m.onnx", "/graph/input")


@pytest.mark.parametrize(
    ("value_info", "expected"),
    [
        (helper.make_tensor_value_info("v", TensorProto.FLOAT, None), {}),
        (helper.make_tensor_value_info("v", TensorProto.FLOAT, []), {"shape": []}),
        (
            helper.make_tensor_sequence_value_info("v", TensorProto.FLOAT, None),
            {},
        ),
    ],
    ids=["unknown-rank", "scalar", "sequence"],
)
def test_a_shape_is_given_only_when_the_file_has_one(
    tmp_path: Path, value_info: Any, expected: dict[str, Any]
) -> None:
    """An unknown rank and a sequence are not read as a scalar's ``[]`` (``if
    shape`` on a protobuf message is always true)."""
    meta = read_onnx(_save(tmp_path / "m.onnx", [_value_info("x"), value_info]))
    spec = meta.inputs[1]
    assert {k: v for k, v in spec.items() if k == "shape"} == expected


@pytest.mark.parametrize(
    ("opsets", "node_domain"),
    [
        ((("", 13),), ""),
        ((("", 13), ("com.microsoft", 1)), ""),
        # tf2onnx adds the ML opset import to plain networks (PyThaiNLP's
        # deepcut.onnx: Conv/Relu only): an import is not evidence
        ((("", 13), ("ai.onnx.ml", 3)), ""),
        # an ML-domain node whose operator (Identity) names no kind of model
        ((("", 13), ("ai.onnx.ml", 3)), "ai.onnx.ml"),
        ((("ai.onnx.ml", 3),), "ai.onnx.ml"),
    ],
    ids=["onnx", "contrib", "ml-import-only", "ml-node", "ml-only"],
)
def test_a_graph_that_names_no_kind_of_model_has_no_type_of_model(
    tmp_path: Path, opsets: tuple[tuple[str, int], ...], node_domain: str
) -> None:
    """The type is written only when observed: no constant for a plain
    graph, none for an ONNX-ML opset import, none for an ONNX-ML node whose
    operator is not one that names a kind of model; and no entry either.
    The operators that give a type: test_onnx_ml_type.py."""
    meta = read_onnx(
        _save(
            tmp_path / "m.onnx",
            [_value_info("x")],
            opsets=opsets,
            node_domain=node_domain,
        )
    )
    assert meta.type_of_model is None
    assert "type_of_model" not in meta.provenance
    assert meta.name == "main"  # a user's graph name, not an exporter default
