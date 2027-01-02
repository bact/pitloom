# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The files an ONNX model keeps tensors in, outside its own.

See also: :mod:`pitloom.extract.ai_model.onnx` (the reader, which loads none
of them).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from pitloom.core.internal_error import reraise_internal
from pitloom.extract.ai_model._onnx_bounds import load_onnx

__all__ = ["external_data_files"]


def _tensors(model: Any) -> Iterator[Any]:
    """Every tensor of *model*: of its graphs, their subgraphs and nodes, and
    its functions. Walked with a stack, never recursion."""
    training = [t for info in model.training_info for t in _graphs_of(info)]
    held = [model.graph, *model.functions, *training]
    while held:
        part = held.pop()
        sparse = list(getattr(part, "sparse_initializer", ()))
        yield from getattr(part, "initializer", ())
        attributes = [attr for node in part.node for attr in node.attribute]
        attributes += getattr(part, "attribute_proto", ())
        for attr in attributes:
            yield from attr.tensors
            sparse += attr.sparse_tensors
            held += attr.graphs
            # A field that is not set is made by reading it.
            if attr.HasField("t"):
                yield attr.t
            if attr.HasField("sparse_tensor"):
                sparse.append(attr.sparse_tensor)
            if attr.HasField("g"):
                held.append(attr.g)
        for tensor in sparse:
            yield from (tensor.values, tensor.indices)


def _graphs_of(info: Any) -> tuple[Any, Any]:
    return info.initialization, info.algorithm


def external_data_files(model_path: Path) -> list[str] | None:
    """The ``location`` of each file that the ONNX model at *model_path* states
    external data in, sorted: as stated, so perhaps no path in the model's
    folder; ``""`` for data with no location. ``None`` when that is not known:
    the model does not parse or is over a bound, or the ``onnx`` package does
    not import, as its reader says."""
    try:
        # pylint: disable-next=import-outside-toplevel
        import onnx

        model = load_onnx(onnx, model_path)
    except Exception as exc:  # pylint: disable=broad-exception-caught
        reraise_internal(exc)
        return None
    external = onnx.TensorProto.EXTERNAL
    found = set()
    for tensor in _tensors(model):
        if tensor.data_location == external:
            stated = {entry.key: entry.value for entry in tensor.external_data}
            found.add(str(stated.get("location", "")))
    return sorted(found)
