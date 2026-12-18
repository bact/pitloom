# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""TensorFlow Lite model metadata extractor.

Maps :func:`pitloom.extract.ai_model.formats.tflite.read_tflite` (the
standard-library FlatBuffer walk) to
:class:`~pitloom.core.ai_metadata.AiModelMetadata`, each value with its
typed claim. The file is memory mapped, never read whole: a TensorFlow Lite
file is built back to front, so its description and subgraph tables can
sit near the end of a file of hundreds of megabytes, and a model of over
2 GB keeps its weights after the FlatBuffer.

See also: :mod:`pitloom.extract.ai_model._tflite_properties` (the
properties and their claims), :mod:`pitloom.extract.ai_model.formats.tflite`
and :mod:`pitloom.extract.ai_model.formats.flatbuffers`.
"""

from __future__ import annotations

import logging
import os
from mmap import ACCESS_READ, mmap
from pathlib import Path
from typing import Any, Final

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    model_cap,
    source_metadata,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import record_claim
from pitloom.core.model_keys import INPUT_KEY, OUTPUT_KEY
from pitloom.core.model_originators import ORIGINATORS_PROVENANCE_KEY, originator_names
from pitloom.core.quote_source import quote_source
from pitloom.extract.ai_model._content_claims import (
    content_source,
    not_measured_count_claim,
    record_licence_claim,
    record_model_claim,
)
from pitloom.extract.ai_model._stated_text import stated_text
from pitloom.extract.ai_model._tflite_properties import (
    MODEL_METADATA_KEYS,
    metadata_location,
    record_property,
    tflite_properties,
)
from pitloom.extract.ai_model.formats import FormatError, LimitExceeded, Limits
from pitloom.extract.ai_model.formats.tflite import (
    MODEL_METADATA,
    TfliteModel,
    TfliteTensor,
)
from pitloom.extract.ai_model.formats.tflite import (
    read_tflite as read_tflite_flatbuffer,
)
from pitloom.extract.ai_model.formats.tflite_tables import TENSOR_TYPES
from pitloom.extract.ai_model.limits import ModelOverCap
from pitloom.extract.ai_model.parameter_count import derived_parameter_count
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.model_fields import PARAMETER_COUNT_SKIPPED

log = logging.getLogger(__name__)

#: The bounds of a TensorFlow Lite read (the defaults of
#: :class:`~pitloom.extract.ai_model.formats.Limits`).
TFLITE_LIMITS: Final = Limits()

#: Each bound as its cap is said: unit and name.
_CAPS: Final = {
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
_CONVERTER_DESCRIPTIONS: Final = frozenset({"MLIR Converted.", "TOCO Converted."})

#: The tables the parameter count is summed from: every subgraph's tensors
#: (their shapes) and the buffers that say which of them hold data.
_WEIGHT_TABLES: Final = "subgraphs.tensors, buffers"


def _cap(bound: str) -> Cap:
    """The cap of :data:`TFLITE_LIMITS` field *bound*."""
    unit, purpose = _CAPS[bound]
    return model_cap(Cap(getattr(TFLITE_LIMITS, bound), unit, purpose), "tflite")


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
        ModelOverCap: Over a bound (``over-reader-model-limit``).
        ValueError: Not a readable TensorFlow Lite model (its cause a
            :class:`~pitloom.extract.ai_model.formats.UnsupportedVersion`
            for a schema version other than 3), or a file that cannot be
            read or mapped.
    """
    try:
        with model_path.open("rb") as handle:
            if not os.fstat(handle.fileno()).st_size:
                return read_tflite_flatbuffer(b"", TFLITE_LIMITS)
            with _map(handle.fileno(), model_path) as data:
                return read_tflite_flatbuffer(data, TFLITE_LIMITS)
    except LimitExceeded as exc:
        raise ModelOverCap(_cap(exc.bound)) from exc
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


class _Stated:
    """The fields the model states, each with its claim."""

    def __init__(self, label: str, provenance: dict[str, str]) -> None:
        self.label = label
        self.provenance = provenance

    def text(self, field: str, value: str | None, location: str) -> str | None:
        """*value* stripped, its claim at *location*; ``None`` when absent
        or blank."""
        text = stated_text(value)
        if text:
            record_model_claim(self.provenance, field, self.label, location)
        return text

    def metadata(self, field: str, value: str | None) -> str | None:
        """The Model Metadata's *field* (:meth:`text`)."""
        return self.text(field, value, metadata_location(field))


def _description(
    model: TfliteModel, stated: _Stated, properties: dict[str, str]
) -> str | None:
    """The Model Metadata's description, else ``Model.description`` unless
    it is a converter's note; the raw ``Model.description`` is kept in
    *properties*, as written, when it is not the one used and is not blank."""
    meta = model.model_metadata
    found = stated.metadata("description", None if meta is None else meta.description)
    raw = stated_text(model.description)
    if found is None and raw and not _is_converter_text(raw, model):
        return stated.text("description", raw, "/description")
    if raw and model.description is not None:
        properties["description"] = model.description
        record_property(stated.provenance, "description", stated.label)
    return found


def _model_metadata_properties(
    model: TfliteModel, properties: dict[str, str], stated: _Stated
) -> None:
    """The ``TFLITE_METADATA`` fields, verbatim, as properties."""
    meta = model.model_metadata
    if meta is None:
        return
    for key, value in zip(MODEL_METADATA_KEYS, meta, strict=True):
        if value is not None:
            name = f"{MODEL_METADATA}.{key}"
            properties[name] = value
            record_property(stated.provenance, name, stated.label)


def _io(
    model: TfliteModel, stated: _Stated
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The first subgraph's inputs and outputs (the schema: "the 0th is
    assumed to be the main model")."""
    if not model.subgraphs:
        return [], []
    main = model.subgraphs[0]
    inputs = [_spec(tensor) for tensor in main.inputs]
    outputs = [_spec(tensor) for tensor in main.outputs]
    for field, values, key in (
        (INPUT_KEY, inputs, "inputs"),
        (OUTPUT_KEY, outputs, "outputs"),
    ):
        if values:
            location = f"/subgraphs/0/{key}"
            record_model_claim(stated.provenance, field, stated.label, location)
    return inputs, outputs


def _parameter_count(
    model: TfliteModel, label: str, provenance: dict[str, str], where: str
) -> int | None:
    """The element sum over the stored weight buffers, each once by the
    shape of its first tensor; when there are more weight buffers than the
    reader records, no count: one ``over-cap`` warning and the claim
    ``not-measured``, ``over-reader-field-limit``."""
    source = content_source(label, _WEIGHT_TABLES)
    if model.weights is None:
        warn_over_cap(log, _cap("max_tflite_weights"), where, PARAMETER_COUNT_SKIPPED)
        record_claim(provenance, not_measured_count_claim(source))
        return None
    # One shape of one dimension per weight: its element count (a negative
    # one, the first negative dimension of its tensor's shape, is rejected
    # as that dimension).
    shapes = [(weight.elements,) for weight in model.weights]
    return derived_parameter_count(shapes, source, provenance, where)


def read_tflite(model_path: Path) -> AiModelMetadata:
    """Extract metadata from a TensorFlow Lite model file.

    ``format_version`` is the schema version (``Model.version``, 3), never
    the model's. ``inputs`` and ``outputs`` are the first subgraph's, each
    with its NumPy-style ``dtype`` and ``shape``, and its
    ``shape_signature`` where the file stores one. ``parameter_count`` is
    the element sum over the buffers that hold data, each counted once by
    the shape of the first tensor that uses it (a LiteRT LLM shares one
    buffer among many tensors), buffer 0 never; a sparse tensor counts by
    its dense shape, a tensor whose data is in a file outside the model by
    its shape, once per external buffer. ``description`` is the Model
    Metadata's (``TFLITE_METADATA``), else ``Model.description`` unless a
    converter wrote it (``MLIR Converted.``, ``TOCO Converted.``, a
    subgraph's name), which is kept as ``properties.description``.
    ``name``, ``version``, the one originator (``author``, not split) and
    the licence (free text, as written) come from the Model Metadata only.
    ``type_of_model`` is left unset: a TensorFlow Lite graph may be no
    neural network (a signal processing graph such as tflite-micro's audio
    preprocessor). No ``quantization``: the per-tensor quantisation
    parameters are not read.

    Raises:
        pitloom.extract.ai_model.limits.ModelOverCap: Over a
            :class:`~pitloom.extract.ai_model.formats.Limits` bound but
            :attr:`~pitloom.extract.ai_model.formats.Limits.max_tflite_weights`.
        ValueError: The file cannot be read as a TensorFlow Lite model.
    """
    model = _load(model_path)
    where = str(model_path)
    label = model_path.name
    provenance: dict[str, str] = {}
    stated = _Stated(label, provenance)
    properties, natives = tflite_properties(model, label, provenance, where)
    description = _description(model, stated, properties)
    _model_metadata_properties(model, properties, stated)
    meta = model.model_metadata
    name = version = license_text = None
    originators: list[str] = []
    if meta is not None:
        name = stated.metadata("name", meta.name)
        version = stated.metadata("version", meta.version)
        license_text = stated_text(meta.license)
        if license_text:
            record_licence_claim(provenance, label, metadata_location("license"))
        originators = originator_names(meta.author)
        if originators:
            record_model_claim(
                provenance,
                ORIGINATORS_PROVENANCE_KEY,
                label,
                metadata_location("author"),
            )
    inputs, outputs = _io(model, stated)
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
        parameter_count=_parameter_count(model, label, provenance, where),
        properties=properties,
        **source_metadata(properties, natives),
        inputs=inputs,
        outputs=outputs,
        provenance=provenance,
    )
