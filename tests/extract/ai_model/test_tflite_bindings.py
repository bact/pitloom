# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard: the stdlib TensorFlow Lite reader against the ``tflite``
bindings (generated from the schema by ``flatc``), on each vendored real
file, for every field the bindings report as stored. Runs only where the
bindings are installed (``pip install tflite``); not a dependency.

``OperatorCode.BuiltinCode()`` is left out: the bindings (2.18.0) return
``DeprecatedBuiltinCode()`` in its place when the stored value is under
127, so it is not the stored field (measured 2026-11-30); the stored
``deprecated_builtin_code`` is compared instead.

See also: :mod:`pitloom.extract.ai_model.formats.tflite`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pytest

from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.formats.tflite import read_tflite

tflite = pytest.importorskip("tflite")

_DIR = Path(__file__).parents[2] / "fixtures" / "aimodels" / "tflite"
_REAL = sorted(p.name for p in _DIR.glob("*.tflite") if p.name != "tiny.tflite")


def _text(value: Any) -> str | None:
    return None if value is None else value.decode("utf-8")


def _tensor(graph: Any, index: int) -> tuple[Any, ...]:
    found = graph.Tensors(index)
    signature = (
        tuple(found.ShapeSignatureAsNumpy().tolist())
        if found.ShapeSignatureLength()
        else None
    )
    return (
        index,
        _text(found.Name()),
        found.Type(),
        tuple(found.ShapeAsNumpy().tolist()) if found.ShapeLength() else (),
        signature,
    )


def _elements(bound: Any) -> int:
    """Elements of the buffers holding data, each once, by the bindings."""
    seen: dict[int, int] = {}
    for g in range(bound.SubgraphsLength()):
        graph = bound.Subgraphs(g)
        for t in range(graph.TensorsLength()):
            found = graph.Tensors(t)
            index = found.Buffer()
            if index == 0 or index in seen:
                continue
            data = bound.Buffers(index)
            offset_valid = data.Offset() > 1 and data.Size()
            if data.DataLength() or offset_valid:
                shape = found.ShapeAsNumpy().tolist() if found.ShapeLength() else []
                seen[index] = math.prod(shape)
    return sum(seen.values())


@pytest.mark.parametrize("name", _REAL)
def test_the_reader_agrees_with_the_bindings(name: str) -> None:
    data = (_DIR / name).read_bytes()
    bound = tflite.Model.GetRootAsModel(data, 0)
    mine = read_tflite(data, Limits())
    assert mine.version == bound.Version()
    assert mine.description == _text(bound.Description())
    assert mine.buffer_count == bound.BuffersLength()
    assert len(mine.subgraphs) == bound.SubgraphsLength()
    for index, sub in enumerate(mine.subgraphs):
        graph = bound.Subgraphs(index)
        assert sub.name == _text(graph.Name())
        assert sub.tensor_count == graph.TensorsLength()
        assert sub.operator_count == graph.OperatorsLength()
        inputs = graph.InputsAsNumpy().tolist() if graph.InputsLength() else []
        outputs = graph.OutputsAsNumpy().tolist() if graph.OutputsLength() else []
        assert [tuple(t) for t in sub.inputs] == [_tensor(graph, i) for i in inputs]
        assert [tuple(t) for t in sub.outputs] == [_tensor(graph, i) for i in outputs]
    codes = [bound.OperatorCodes(i) for i in range(bound.OperatorCodesLength())]
    assert [
        (c.deprecated_builtin_code, c.custom_code, c.version)
        for c in mine.operator_codes
    ] == [
        (c.DeprecatedBuiltinCode(), _text(c.CustomCode()), c.Version()) for c in codes
    ]
    assert list(mine.metadata_names) == [
        _text(bound.Metadata(i).Name()) for i in range(bound.MetadataLength())
    ]
    assert [s.key for s in mine.signatures] == [
        _text(bound.SignatureDefs(i).SignatureKey())
        for i in range(bound.SignatureDefsLength())
    ]
    assert sum(math.prod(w.shape) for w in mine.weights) == _elements(bound)
