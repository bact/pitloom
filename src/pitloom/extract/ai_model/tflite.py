# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""TensorFlow Lite model metadata extractor.

Maps :func:`pitloom.extract.ai_model.formats.tflite.read_tflite` (the
pure-Python FlatBuffer reader) to
:class:`~pitloom.core.ai_metadata.AiModelMetadata`. The file is memory
mapped, never read whole: a TensorFlow Lite file is built back to front, so
its description and subgraph tables can sit near the end of a file of
hundreds of megabytes, and a model of over 2 GB keeps its weights after the
FlatBuffer.

See also: :mod:`pitloom.extract.ai_model.formats.tflite` and
:mod:`pitloom.extract.ai_model.formats.flatbuffers`.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterable, Sequence
from mmap import ACCESS_READ, mmap
from pathlib import Path
from typing import Any

from pitloom.core.ai_metadata import (
    MAX_MODEL_ENTRIES,
    MODEL_ENTRIES_CAP,
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    model_cap,
    record_scalar_property,
    source_metadata,
)
from pitloom.core.canonical_json import canonical_json
from pitloom.core.internal_error import reraise_internal
from pitloom.core.model_originators import ORIGINATORS_PROVENANCE_KEY, originator_names
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.core.quote_source import quote_source
from pitloom.extract.ai_model._stated_text import stated_text
from pitloom.extract.ai_model.formats import FormatError, LimitExceeded, Limits
from pitloom.extract.ai_model.formats.flatbuffers import DeclaredBeyondFile
from pitloom.extract.ai_model.formats.tflite import (
    CUSTOM,
    MODEL_METADATA,
    BufferBeyondFile,
    TfliteModel,
    TfliteTensor,
)
from pitloom.extract.ai_model.formats.tflite import (
    read_tflite as read_tflite_flatbuffer,
)
from pitloom.extract.ai_model.formats.tflite_tables import TENSOR_TYPES
from pitloom.extract.ai_model.limits import ModelLimitExceeded, ModelOverCap
from pitloom.extract.ai_model.parameter_count import derived_parameter_count
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.models import LIMIT_TFLITE_BUFFER, LIMIT_TFLITE_VECTOR

log = logging.getLogger(__name__)

#: The bounds of a TensorFlow Lite read (the defaults of
#: :class:`~pitloom.extract.ai_model.formats.Limits`).
TFLITE_LIMITS = Limits()

#: Each bound as its cap is said: unit and name.
_CAPS = {
    # A work budget, not a size: each byte looked at is 1, a table opened 16
    # more (GGUF's header budget is said in units too).
    "max_tflite_read_bytes": ("unit", "TFLite-read"),
    "max_tflite_subgraphs": ("entry", "TFLite-subgraphs"),
    "max_tflite_tensors": ("entry", "TFLite-tensors"),
    "max_tflite_buffers": ("entry", "TFLite-buffers"),
    "max_tflite_operator_codes": ("entry", "TFLite-operator-codes"),
    "max_tflite_metadata": ("entry", "TFLite-metadata"),
    "max_tflite_signatures": ("entry", "TFLite-signatures"),
    "max_tflite_string_bytes": ("byte", "TFLite-string"),
    "max_tflite_shape_rank": ("entry", "TFLite-shape-rank"),
    "max_tflite_weights": ("entry", "TFLite-weights"),
}

#: ``Model.description`` texts the converters write when the model has
#: none: notes about the tool, not the model (measured on tflite-micro,
#: TensorFlow test data and MediaPipe files, 2026-11-30). A description
#: equal to a subgraph's name is one too (MediaPipe BlazeFace).
_CONVERTER_DESCRIPTIONS = frozenset({"MLIR Converted.", "TOCO Converted."})

#: The parameter count's field: one count per stored buffer.
_WEIGHTS_FIELD = "buffers holding data, each once by the shape of its first tensor"

#: Where each property comes from in the file.
_PROPERTY_FIELDS = {
    "buffer_count": "buffers",
    "custom_operators": "operator_codes.custom_code",
    "description": "description",
    "metadata_names": "metadata.name",
    "min_runtime_version": "metadata min_runtime_version",
    "operators": "operator_codes",
    "schema_version": "version",
    "signature_defs": "signature_defs",
    "subgraph_count": "subgraphs",
    "tensor_count": "subgraphs.tensors",
    "tensor_types": "subgraphs.tensors.type",
    "weight_buffer_count": "subgraphs.tensors.buffer",
}

#: The ``TFLITE_METADATA`` fields kept as properties, under its name.
_MODEL_METADATA_KEYS = (
    "name",
    "description",
    "version",
    "author",
    "license",
    "min_parser_version",
)


def _cap(error: LimitExceeded) -> Cap:
    """The cap of :data:`TFLITE_LIMITS` field *error.bound*."""
    unit, purpose = _CAPS[error.bound]
    return model_cap(Cap(getattr(TFLITE_LIMITS, error.bound), unit, purpose), "tflite")


def _read_failure(shown: str, exc: Exception) -> ValueError:
    """The error of a file (*shown*, quoted) that could not be read or
    mapped (*exc*)."""
    return ValueError(f"Failed to read TensorFlow Lite file {shown}: {exc}")


def _map(fileno: int, model_path: Path) -> mmap:
    """The file open as *fileno* (at *model_path*), memory mapped for reading.

    Raises:
        ValueError: It cannot be mapped: larger than the address space (a
            file over 2 GB on a 32-bit Python: ``OverflowError``), or empty
            since its size was looked at (``ValueError``).
    """
    try:
        return mmap(fileno, 0, access=ACCESS_READ)
    except (OverflowError, ValueError) as exc:
        reraise_internal(exc)
        raise _read_failure(quote_source(model_path), exc) from exc


def _load(model_path: Path) -> TfliteModel:
    """The model at *model_path*, its file memory mapped.

    Raises:
        ModelOverCap: Over a bound.
        ModelLimitExceeded: A vector or a buffer declared past the end of
            the file.
        ValueError: Not a readable TensorFlow Lite model, or a file that
            cannot be read or mapped.
    """
    try:
        with model_path.open("rb") as handle:
            if not os.fstat(handle.fileno()).st_size:
                return read_tflite_flatbuffer(b"", TFLITE_LIMITS)
            with _map(handle.fileno(), model_path) as data:
                return read_tflite_flatbuffer(data, TFLITE_LIMITS)
    except LimitExceeded as exc:
        raise ModelOverCap(_cap(exc)) from exc
    except DeclaredBeyondFile as exc:
        raise ModelLimitExceeded(LIMIT_TFLITE_VECTOR % exc.count) from exc
    except BufferBeyondFile as exc:
        raise ModelLimitExceeded(LIMIT_TFLITE_BUFFER % exc.size) from exc
    except FormatError as exc:
        raise ValueError(f"not a readable TensorFlow Lite model: {exc.reason}") from exc
    except OSError as exc:
        raise _read_failure(quote_source(model_path), exc) from exc


def _spec(tensor: TfliteTensor) -> dict[str, Any]:
    """An input or output as the other readers write one; its
    ``shape_signature`` (a dimension known at run time only is -1) where
    the file stores one. Its ``dtype`` is named as ONNX names element types:
    the schema's name in lower case (``float32``, ``int8``); none for a
    number the schema does not know."""
    spec: dict[str, Any] = {}
    if tensor.name:
        spec["name"] = tensor.name
    if 0 <= tensor.dtype < len(TENSOR_TYPES):
        spec["dtype"] = TENSOR_TYPES[tensor.dtype].lower()
    spec["shape"] = list(tensor.shape)
    if tensor.shape_signature is not None:
        spec["shape_signature"] = list(tensor.shape_signature)
    return spec


def _is_converter_text(text: str, model: TfliteModel) -> bool:
    """Whether the description *text* is a converter's note, not the
    model's: a known one, or a subgraph's name."""
    return text in _CONVERTER_DESCRIPTIONS or any(
        text == subgraph.name for subgraph in model.subgraphs
    )


def _first_entries(values: Iterable[Any], key: str, cut: list[str]) -> list[Any]:
    """The first :data:`MAX_MODEL_ENTRIES` of *values*; *key* added to
    *cut* (once) when some are left out."""
    kept = list(values)
    if len(kept) > MAX_MODEL_ENTRIES:
        del kept[MAX_MODEL_ENTRIES:]
        field = f"properties.{key}"
        if field not in cut:
            cut.append(field)
    return kept


def _operator_names(model: TfliteModel, cut: list[str]) -> tuple[list[str], list[str]]:
    """The built-in operators the model uses (by name, a number the schema
    does not know as its number) and its custom operators' names, each
    sorted, once."""
    builtins = {code.builtin_name or str(code.builtin) for code in model.operator_codes}
    customs = {
        code.custom_code
        for code in model.operator_codes
        if code.builtin == CUSTOM and code.custom_code
    }
    return (
        _first_entries(sorted(builtins), "operators", cut),
        _first_entries(sorted(customs), "custom_operators", cut),
    )


def _signatures(model: TfliteModel, cut: list[str]) -> list[dict[str, Any]]:
    """The signature definitions: key, subgraph and the names of its
    inputs and outputs, each list cut as the other lists are."""
    return [
        {
            "key": signature.key,
            "subgraph_index": signature.subgraph_index,
            "inputs": _first_entries(signature.inputs, "signature_defs.inputs", cut),
            "outputs": _first_entries(signature.outputs, "signature_defs.outputs", cut),
        }
        for signature in _first_entries(model.signatures, "signature_defs", cut)
    ]


def _properties(
    model: TfliteModel, where: str
) -> tuple[dict[str, str], dict[str, Any]]:
    """The model's properties (as text) and their native values; one
    ``over-cap`` warning naming *where* for every list cut short."""
    properties: dict[str, str] = {}
    natives: dict[str, Any] = {}
    cut: list[str] = []
    for key, value in (
        ("schema_version", model.version),
        ("subgraph_count", len(model.subgraphs)),
        ("tensor_count", model.tensor_count),
        ("buffer_count", model.buffer_count),
        ("weight_buffer_count", len(model.weights)),
    ):
        record_scalar_property(properties, natives, key, value)
    if model.min_runtime_version is not None:
        properties["min_runtime_version"] = model.min_runtime_version
    operators, customs = _operator_names(model, cut)
    lists: dict[str, Any] = {
        "operators": operators,
        "custom_operators": customs,
        "tensor_types": {_type_key(n): count for n, count in model.tensor_types},
        "metadata_names": _first_entries(
            (name or "" for name in model.metadata_names), "metadata_names", cut
        ),
        "signature_defs": _signatures(model, cut),
    }
    for key, value in lists.items():
        if value:
            natives[key] = value
            properties[key] = canonical_json(value)
    if cut:
        outcome = f"the first {MAX_MODEL_ENTRIES} kept in {', '.join(cut)}"
        warn_over_cap(log, MODEL_ENTRIES_CAP, where, outcome)
    return properties, natives


def _type_key(number: int) -> str:
    """A ``TensorType`` as a key of the type histogram: the schema's name,
    a number it does not know as its number."""
    return TENSOR_TYPES[number] if 0 <= number < len(TENSOR_TYPES) else str(number)


# pylint: disable-next=too-few-public-methods
class _Stated:
    """The fields the model states, with their provenance."""

    def __init__(self, source: str, provenance: dict[str, str]) -> None:
        self.source = source
        self.provenance = provenance

    def text(self, field: str, value: str | None, location: str) -> str | None:
        """*value* stripped, its provenance set to *location*; ``None``
        when absent or blank."""
        text = stated_text(value)
        if text:
            self.provenance[field] = provenance_segment(self.source, "Field", location)
        return text


def _description(
    model: TfliteModel, stated: _Stated, properties: dict[str, str]
) -> str | None:
    """The Model Metadata's description, else ``Model.description`` unless
    it is a converter's note; the raw ``Model.description`` is kept in
    *properties*, as written, when it is not the one used and is not blank."""
    meta = model.model_metadata
    found = stated.text(
        "description",
        None if meta is None else meta.description,
        f"{MODEL_METADATA}.description",
    )
    raw = stated_text(model.description)
    if found is None and raw and not _is_converter_text(raw, model):
        return stated.text("description", raw, "description")
    if raw and model.description is not None:
        properties["description"] = model.description
    return found


def _model_metadata_properties(model: TfliteModel, properties: dict[str, str]) -> None:
    """The ``TFLITE_METADATA`` fields, verbatim, as properties."""
    meta = model.model_metadata
    if meta is None:
        return
    for key, value in zip(_MODEL_METADATA_KEYS, meta, strict=True):
        if value is not None:
            properties[f"{MODEL_METADATA}.{key}"] = value


def _provenance_of_properties(
    properties: dict[str, str], source: str, provenance: dict[str, str]
) -> None:
    """Each property's field in the file."""
    for key in properties:
        location = _PROPERTY_FIELDS.get(key, key)
        provenance[f"properties.{key}"] = provenance_segment(source, "Field", location)


def _io(
    model: TfliteModel, source: str, provenance: dict[str, str]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The first subgraph's inputs and outputs (the schema: "the 0th is
    assumed to be the main model")."""
    if not model.subgraphs:
        return [], []
    main = model.subgraphs[0]
    inputs = [_spec(tensor) for tensor in main.inputs]
    outputs = [_spec(tensor) for tensor in main.outputs]
    for key, values in (("inputs", inputs), ("outputs", outputs)):
        if values:
            provenance[key] = provenance_segment(source, "Field", f"subgraphs[0].{key}")
    return inputs, outputs


def _shapes(model: TfliteModel) -> Sequence[tuple[int, ...]]:
    """One shape per stored weight buffer: its element count as a shape of
    one dimension (a negative one, the first negative dimension of its
    tensor's shape, is rejected as that dimension)."""
    return [(weight.elements,) for weight in model.weights]


def read_tflite(model_path: Path) -> AiModelMetadata:
    """Extract metadata from a TensorFlow Lite model file.

    ``format_version`` is the schema version (``Model.version``, 3), never
    the model's. ``inputs`` and ``outputs`` are the first subgraph's, each
    with its NumPy-style ``dtype`` and ``shape``, and its
    ``shape_signature`` where the file stores one. ``parameter_count`` is
    the element sum over the buffers that hold data, each counted once by
    the shape of the first tensor that uses it (a LiteRT LLM shares one
    buffer among many tensors), buffer 0 never; a sparse tensor counts by
    its dense shape. ``description`` is the Model Metadata's
    (``TFLITE_METADATA``), else ``Model.description`` unless a converter
    wrote it (``MLIR Converted.``, ``TOCO Converted.``, a subgraph's name),
    which is kept as ``properties.description``. ``name``, ``version``, the
    one originator (``author``, not split) and the licence (free text, as
    written) come from the Model Metadata only. ``type_of_model`` is left
    unset: a TensorFlow Lite graph may be no neural network (a signal
    processing graph such as tflite-micro's audio preprocessor). No
    ``quantization``: the per-tensor quantisation parameters are not read.

    Raises:
        ModelOverCap: Over a :class:`~pitloom.extract.ai_model.formats.Limits`
            bound.
        ModelLimitExceeded: A vector or a buffer declared past the end of
            the file.
        ValueError: The file cannot be read as a TensorFlow Lite model.
    """
    model = _load(model_path)
    where = str(model_path)
    source = provenance_source(model_path.name)
    provenance: dict[str, str] = {
        "format_version": provenance_segment(source, "Field", "version"),
        "framework": provenance_segment(source, "Field", "file identifier"),
    }
    stated = _Stated(source, provenance)
    properties, natives = _properties(model, where)
    description = _description(model, stated, properties)
    _model_metadata_properties(model, properties)
    meta = model.model_metadata
    name = version = license_text = None
    originators: list[str] = []
    if meta is not None:
        name = stated.text("name", meta.name, f"{MODEL_METADATA}.name")
        version = stated.text("version", meta.version, f"{MODEL_METADATA}.version")
        license_text = stated.text("license", meta.license, f"{MODEL_METADATA}.license")
        originators = originator_names(meta.author)
        if originators:
            provenance[ORIGINATORS_PROVENANCE_KEY] = provenance_segment(
                source, "Field", f"{MODEL_METADATA}.author"
            )
    _provenance_of_properties(properties, source, provenance)
    inputs, outputs = _io(model, source, provenance)
    return AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name=model_path.name,
            model_format=AiModelFormat.TFLITE,
            format_version=str(model.version),
            framework="tensorflow-lite",
        ),
        name=name,
        description=description,
        version=version,
        license=license_text,
        originators=originators,
        parameter_count=derived_parameter_count(
            _shapes(model), _WEIGHTS_FIELD, source, provenance, where
        ),
        properties=properties,
        **source_metadata(properties, natives),
        inputs=inputs,
        outputs=outputs,
        provenance=provenance,
    )
