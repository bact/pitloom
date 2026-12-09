# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""ONNX model metadata extractor.

See also: :mod:`pitloom.extract.ai_model._onnx_properties` (the properties
and the typed claims of the fields read).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    source_metadata,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.core.model_keys import INPUT_KEY, OUTPUT_KEY
from pitloom.core.quote_source import quote_source
from pitloom.extract.ai_model._content_claims import (
    content_source,
    record_looked_up,
    record_model_claim,
)
from pitloom.extract.ai_model._onnx_properties import (
    onnx_properties,
    record_version,
    resolve_onnx_license,
    resolve_onnx_originators,
)
from pitloom.extract.ai_model._stated_text import stated_text
from pitloom.extract.ai_model.parameter_count import derived_parameter_count
from pitloom.extract.ai_model.reader_requirements import missing_library
from pitloom.logging_config import loggable

log = logging.getLogger(__name__)

# graph.name values written by exporters when the user names nothing: they
# identify the tool, not the model, so they are not read as its name.
# Matched whole and case-sensitively, whatever producer_name says: a later
# tool (onnx.quantize) rewrites the producer and keeps the graph name.
_EXPORTER_DEFAULT_GRAPH_NAMES = frozenset(
    {
        "main_graph",  # torch.onnx, seen from PyTorch 2.6.0
        # optimum-onnx merge_decoders(graph_name="merged"),
        # optimum/onnx/graph_transformations.py, commit f1fe36b4e827
        "merged",
        # MXNet mx2onnx, hard-coded in helper.make_graph(),
        # python/mxnet/onnx/mx2onnx/_export_onnx.py, tag 1.9.1
        "mxnet_converted_model",
        # spox Graph without with_name(), src/spox/_graph.py, commit fccdc4f6277e
        "spox_graph",
        "tf2onnx",  # tf2onnx
        "torch-jit-export",  # torch.onnx, seen from PyTorch 1.8
        "torch_jit",  # torch.onnx, seen from PyTorch 1.12.0 and 1.13.1
    }
)

# A graph name that is the writing tool's name, or that name and one of
# these then more, names the tool (spox writes "spox_graph"), not the model.
_PRODUCER_NAME_SEPARATORS = ("_", "-")

# model_version packs SemVer as MAJOR (16 bits), MINOR (16), PATCH (32); zero
# upper 32 bits mark a simple number instead. See "Serializing SemVer version
# numbers in protobuf" in https://onnx.ai/onnx/repo-docs/Versioning.html
_SEMVER_FLAG_SHIFT = 32
_MAJOR_SHIFT = 48
_MINOR_MASK = 0xFFFF
_PATCH_MASK = 0xFFFF_FFFF
_UINT64_MASK = 0xFFFF_FFFF_FFFF_FFFF


# TensorProto element type names that differ from NumPy's dtype name; every
# other name, lowercased, is NumPy's (int64, bool, float16, complex64) or,
# for a type NumPy lacks (bfloat16, string, float8e4m3fn), ONNX's own.
_NUMPY_DTYPE_NAMES = {"FLOAT": "float32", "DOUBLE": "float64"}

# Last IR version whose graph.input lists every initializer too
_LAST_IR_WITH_WEIGHT_INPUTS = 3

# Operator domain of the ONNX-ML operators (trees, linear models, SVMs, ...)
_ONNX_ML_DOMAIN = "ai.onnx.ml"

# The type of model an ONNX-ML operator (a node's op_type) is, by the
# operator's own definition (onnx.defs, domain ai.onnx.ml). Only an
# operator that is a model of one kind is listed: a pre- or post-processing
# one (Scaler, Normalizer, LabelEncoder, ZipMap, ...) gives no type.
ONNX_ML_TYPES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "LinearClassifier": "linear model",
        "LinearRegressor": "linear model",
        "SVMClassifier": "support vector machine",
        "SVMRegressor": "support vector machine",
        "TreeEnsemble": "tree ensemble",
        "TreeEnsembleClassifier": "tree ensemble",
        "TreeEnsembleRegressor": "tree ensemble",
    }
)


def _dtype_name(elem_type: int, type_names: Any) -> str | None:
    """The NumPy-style name of an ONNX ``TensorProto.DataType`` value, from
    the enum's own names (*type_names*: ``TensorProto.DataType``), so the
    same file reads the same under every ``onnx`` version. ``None`` for
    ``UNDEFINED`` or a value the enum does not know."""
    try:
        name = str(type_names.Name(elem_type))
    except ValueError as exc:
        reraise_internal(exc)
        return None
    if name == "UNDEFINED":
        return None
    return _NUMPY_DTYPE_NAMES.get(name, name.lower())


def _onnx_tensor_specs(
    value_infos: Any, type_names: Any, skip: frozenset[str] = frozenset()
) -> list[dict[str, Any]]:
    """Convert ONNX ValueInfoProto list to plain dicts, leaving out the
    names in *skip*."""
    specs = []
    for vi in value_infos:
        if vi.name in skip:
            continue
        spec: dict[str, Any] = {"name": vi.name}
        tensor_type = vi.type.tensor_type
        dtype = _dtype_name(tensor_type.elem_type, type_names)
        if dtype is not None:
            spec["dtype"] = dtype
        # No shape field: an unknown rank, or no tensor (a sequence, a map)
        if tensor_type.HasField("shape"):
            dims = []
            for d in tensor_type.shape.dim:
                if d.HasField("dim_value"):
                    dims.append(d.dim_value)
                elif d.HasField("dim_param"):
                    dims.append(d.dim_param)
                else:
                    dims.append(None)
            spec["shape"] = dims
        specs.append(spec)
    return specs


def _names_the_producer(name: str, producer_name: str) -> bool:
    """Whether *name* is the writing tool's name *producer_name*, or that
    name, a separator and more (casefolded, stripped); never for a blank
    producer."""
    tool = producer_name.strip().casefold()
    if not tool:
        return False
    folded = name.casefold()
    return folded == tool or folded.startswith(
        tuple(tool + sep for sep in _PRODUCER_NAME_SEPARATORS)
    )


def _resolve_onnx_name(
    graph_name: str, producer_name: str, label: str, provenance: dict[str, str]
) -> str | None:
    """Return ``graph.name``, stripped, unless blank, an exporter default or
    a name made from the writing tool's (:func:`_names_the_producer`).

    ``None`` leaves the shown name to
    :meth:`~pitloom.core.ai_metadata.AiModelMetadata.resolve_name`.
    """
    name = graph_name.strip()
    if (
        not name
        or name in _EXPORTER_DEFAULT_GRAPH_NAMES
        or _names_the_producer(name, producer_name)
    ):
        return None
    record_model_claim(provenance, "name", label, "/graph/name")
    return name


def _initializer_names(model: Any) -> frozenset[str]:
    """Names of a graph's weights (dense and sparse initializers) up to IR
    version 3, which lists them in ``graph.input`` too; none from IR 4 on,
    where a name in both is an input the initializer gives a default."""
    if model.ir_version > _LAST_IR_WITH_WEIGHT_INPUTS:
        return frozenset()
    graph = model.graph
    names = {tensor.name for tensor in graph.initializer}
    names.update(sparse.values.name for sparse in graph.sparse_initializer)
    return frozenset(names)


def _onnx_type_of_model(
    model: Any, label: str, provenance: dict[str, str]
) -> str | None:
    """The type the first ``graph.node`` entry (in the file's order) whose
    operator is in :data:`ONNX_ML_TYPES` gives, with its claim: looked up
    from that node's ``op_type``. ``None``, and no claim, for a graph with
    no such node: the file then states no type, and none is guessed from
    its other operators. The opset *import* of the ONNX-ML domain is not
    evidence: exporters such as tf2onnx add it to plain neural networks.
    Nodes of a subgraph or a function are not read."""
    for index, node in enumerate(model.graph.node):
        if node.domain != _ONNX_ML_DOMAIN:
            continue
        type_of_model = ONNX_ML_TYPES.get(node.op_type)
        if type_of_model is not None:
            record_looked_up(
                provenance, "type_of_model", label, f"/graph/node/{index}/op_type"
            )
            return type_of_model
    return None


def _decode_model_version(value: int) -> tuple[str, bool]:
    """Return ``(version, is_semver)`` for an ONNX ``model_version``.

    The int64 is read as its 64 bits, as the packing rule defines it, so a
    negative value has its upper bits set and decodes as SemVer (``-1`` is
    ``65535.65535.4294967295``).
    See https://onnx.ai/onnx/repo-docs/Versioning.html
    """
    packed = value & _UINT64_MASK
    if packed >> _SEMVER_FLAG_SHIFT == 0:
        return str(value), False
    major = packed >> _MAJOR_SHIFT
    minor = (packed >> _SEMVER_FLAG_SHIFT) & _MINOR_MASK
    patch = packed & _PATCH_MASK
    return f"{major}.{minor}.{patch}", True


def _initializer_shapes(model: Any, onnx: Any) -> Iterator[list[int]]:
    """The dimensions of every initializer tensor: dense initializers, sparse
    initializers (their dense ``dims``) and those of the subgraphs a node
    attribute holds (``If``, ``Loop``, ``Scan``), however deeply nested.
    Walked with a stack, never recursion. ``Constant`` node tensors and
    ``model.functions`` are not counted. External tensors count by ``dims``."""
    graphs = [model.graph]
    while graphs:
        graph = graphs.pop()
        for tensor in graph.initializer:
            yield list(tensor.dims)
        for sparse in graph.sparse_initializer:
            yield list(sparse.dims)
        for node in graph.node:
            for attr in node.attribute:
                if attr.type == onnx.AttributeProto.GRAPH:
                    graphs.append(attr.g)
                elif attr.type == onnx.AttributeProto.GRAPHS:
                    graphs.extend(attr.graphs)


# pylint: disable-next=too-many-locals
def read_onnx(model_path: Path) -> AiModelMetadata:
    """Extract metadata from an ONNX model file.

    ``name`` is ``graph.name`` stripped, or ``None`` when it is blank, an
    exporter default (``torch_jit``, ``tf2onnx``, ``merged``, ...) or the
    writing tool's name with a suffix (``spox_graph`` from ``spox``).
    ``license`` is the standard ``model_license`` metadata property.
    ``version`` is ``model_version``, decoded to ``MAJOR.MINOR.PATCH`` when
    its upper 32 bits are non-zero (bit-packed SemVer). ``type_of_model`` is
    set only when a node uses an ``ai.onnx.ml`` operator that names a kind
    of model (:func:`_onnx_type_of_model`), else unset; ``domain`` is kept
    in ``properties`` only. ``inputs`` and
    ``outputs`` give each tensor's NumPy-style ``dtype`` name; ``inputs``
    leaves out the initializers an IR version 3 graph lists as inputs
    (from IR 4 on, such an input is one with a default, and kept). A
    ``shape`` is given only where the file has one: not for an unknown
    rank or a non-tensor value (a sequence).
    ``producer_name`` and ``producer_version`` name the tool that wrote the
    file (``format_info.writing_tool``), never the model's producer.
    ``properties`` holds ``producer_name``, ``producer_version``,
    ``domain``, ``opset.<domain>`` and every ``metadata_props`` entry as
    ``metadata_props.<key>``. ``originators``
    are the comma-separated names of ``model_author``;
    ``parameter_count`` is the element sum of the graph initializers
    (see :func:`_initializer_shapes`), unset when there is none.

    Requires the ``onnx`` package (``pip install onnx``).
    """
    try:
        # pylint: disable-next=import-outside-toplevel
        import onnx
    except Exception as exc:  # a broken install raises more than ImportError
        reraise_internal(exc)
        raise missing_library(AiModelFormat.ONNX, exc) from exc

    try:
        # load_external_data=False avoids loading large external tensor files
        model = onnx.load(str(model_path), load_external_data=False)
    except Exception as exc:
        reraise_internal(exc)
        log.debug(
            "Failed to load ONNX model from %s: %s",
            loggable(str(model_path)),
            loggable(str(exc)),
        )
        raise ValueError(
            f"Failed to load ONNX model from {quote_source(model_path)}: {exc}"
        ) from exc

    label = model_path.name
    provenance: dict[str, str] = {}

    format_version: str | None = None
    if model.ir_version:
        format_version = str(model.ir_version)

    # The exporter or converter that wrote the file (``pytorch``,
    # ``tf2onnx``, ``skl2onnx``): neither the model's producer nor, for a
    # converter, its framework.
    writing_tool = stated_text(model.producer_name)
    if writing_tool:
        record_model_claim(provenance, "writing_tool", label, "/producer_name")
    writing_tool_version = stated_text(model.producer_version)
    if writing_tool_version:
        record_model_claim(
            provenance, "writing_tool_version", label, "/producer_version"
        )

    name = _resolve_onnx_name(model.graph.name, model.producer_name, label, provenance)
    description = stated_text(model.doc_string)
    if description:
        record_model_claim(provenance, "description", label, "/doc_string")

    version: str | None = None
    if model.model_version:
        version, is_semver = _decode_model_version(model.model_version)
        record_version(provenance, label, is_semver=is_semver)

    properties, natives, locations = onnx_properties(model, label, provenance)
    license_expr = resolve_onnx_license(properties, label, provenance, locations)

    type_names = onnx.TensorProto.DataType
    inputs = _onnx_tensor_specs(
        model.graph.input, type_names, _initializer_names(model)
    )
    if inputs:
        record_model_claim(provenance, INPUT_KEY, label, "/graph/input")

    outputs = _onnx_tensor_specs(model.graph.output, type_names)
    if outputs:
        record_model_claim(provenance, OUTPUT_KEY, label, "/graph/output")

    parameter_count = derived_parameter_count(
        _initializer_shapes(model, onnx),
        content_source(model_path.name, "graph.initializer, graph.sparse_initializer"),
        provenance,
        str(model_path),
    )

    return AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name=model_path.name,
            model_format=AiModelFormat.ONNX,
            format_version=format_version,
            writing_tool=writing_tool,
            writing_tool_version=writing_tool_version,
        ),
        name=name,
        description=description,
        version=version,
        license=license_expr,
        originators=resolve_onnx_originators(
            properties, label, provenance, locations, str(model_path)
        ),
        parameter_count=parameter_count,
        # ONNX has no model-type field. ``domain`` is the owner's reverse-DNS
        # namespace (``org.onnx``), not a type; it stays in ``properties``.
        type_of_model=_onnx_type_of_model(model, label, provenance),
        properties=properties,
        **source_metadata(properties, natives),
        inputs=inputs,
        outputs=outputs,
        provenance=provenance,
    )
