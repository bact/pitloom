# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Core ML ``.mlmodel`` metadata extractor.

Maps :func:`pitloom.extract.ai_model.formats.coreml.read_coreml` (the
stdlib reader of the protobuf specification) to
:class:`~pitloom.core.ai_metadata.AiModelMetadata`, the fields as ONNX's
reader maps its like ones (``working-docs/implementation/
model-format-mapping-parity.md``).

See also: :mod:`pitloom.extract.ai_model.formats.coreml` and
:mod:`pitloom.extract.ai_model._coreml_fields` (the field tables).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Final

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    model_cap,
    source_metadata,
)
from pitloom.core.evidence import OVER_CAP, WEIGHT_READER_MISSING, Fact, record_fact
from pitloom.core.model_originators import ORIGINATORS_PROVENANCE_KEY, originator_names
from pitloom.core.model_parameters import PARAMETER_COUNT_PROVENANCE_KEY
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.extract.ai_model._coreml_fields import (
    COREMLTOOLS_VERSION_KEY,
    MODEL_TYPE_LABELS,
    PROPERTY_FIELDS,
    USER_DEFINED_FIELD,
    USER_DEFINED_PREFIX,
    WEIGHTLESS_MODEL_TYPES,
    coremltools_version,
    feature_spec,
    model_properties,
    states_field,
)
from pitloom.extract.ai_model._mapped_file import mapped
from pitloom.extract.ai_model._stated_text import stated_text
from pitloom.extract.ai_model.formats import FormatError, LimitExceeded, Limits
from pitloom.extract.ai_model.formats.coreml import CoremlModel
from pitloom.extract.ai_model.formats.coreml import read_coreml as read_coreml_file
from pitloom.extract.ai_model.limits import ModelOverCap
from pitloom.extract.ai_model.parameter_count import derived_parameter_count
from pitloom.messages import Line, emit
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.model_fields import PARAMETER_COUNT_SKIPPED
from pitloom.messages.model_formats import (
    WEIGHT_READER_MISSING as WEIGHT_READER_MISSING_MESSAGE,
)
from pitloom.messages.model_formats import (
    WEIGHT_READER_MISSING_COMPRESSED_LINE,
    WEIGHT_READER_MISSING_LINE,
)

log = logging.getLogger(__name__)

#: The bounds of a Core ML read (the defaults of
#: :class:`~pitloom.extract.ai_model.formats.Limits`).
COREML_LIMITS: Final = Limits()

_FORMAT: Final = AiModelFormat.COREML

#: The cap each bound is said as (unit and name), and what a bound reached
#: leaves out.
_CAPS: Final = {
    "max_coreml_features": (
        "entry",
        "Core-ML-feature",
        "the rest of the list not read",
    ),
    "max_coreml_user_defined": (
        "entry",
        "Core-ML-userDefined",
        "the rest of userDefined not read",
    ),
    "max_coreml_string_bytes": ("byte", "Core-ML-string", "longer strings not read"),
    "max_coreml_total_string_bytes": (
        "byte",
        "Core-ML-strings",
        "later strings not read",
    ),
    "max_coreml_shape_rank": ("element", "Core-ML-shape", "longer shapes not read"),
    "max_coreml_operations": ("item", "ML-Program-operation", PARAMETER_COUNT_SKIPPED),
    "max_coreml_functions": ("item", "ML-Program-function", PARAMETER_COUNT_SKIPPED),
    "max_coreml_nesting": ("level", "ML-Program-nesting", PARAMETER_COUNT_SKIPPED),
    "max_coreml_name_bytes": ("byte", "ML-Program-name", PARAMETER_COUNT_SKIPPED),
    "max_coreml_type_members": (
        "entry",
        "Core-ML-Type-member",
        "later field numbers not listed",
    ),
    "max_coreml_work": ("unit", "Core-ML-read", PARAMETER_COUNT_SKIPPED),
}

#: Where the parameter count's shapes come from: the dimensions the model
#: file states for its constants; the weight file is never opened.
_COUNT_FIELD: Final = (
    "mlProgram const operations (val), shapes stated in the model file, "
    "weight file not read"
)


def _cap(bound: str) -> Cap:
    """The cap of :data:`COREML_LIMITS` field *bound*, naming no format."""
    unit, purpose, _outcome = _CAPS[bound]
    return Cap(getattr(COREML_LIMITS, bound), unit, purpose)


def _load(model_path: Path) -> CoremlModel:
    """The specification of the ``.mlmodel`` at *model_path*, read through
    a memory map (closed before this returns).

    Raises:
        ModelOverCap: The read's work budget was spent outside the ML
            Program walk.
        ValueError: Not a readable Core ML model, or the file cannot be
            read or mapped (:func:`~pitloom.extract.ai_model._mapped_file.
            mapped`).
    """
    try:
        with mapped(model_path, "Core ML") as data:
            return read_coreml_file(data, COREML_LIMITS)
    except LimitExceeded as exc:
        raise ModelOverCap(_cap(exc.bound)) from exc
    except FormatError as exc:
        raise ValueError(f"not a readable Core ML model: {exc.reason}") from exc


def _warn_unread(model: CoremlModel, where: str) -> None:
    """One ``over-cap`` warning per bound that left part of *model* unread,
    the ML Program walk's included: a bound that stopped the walk leaves the
    parameter count out, whatever else it bounds."""
    said = [(bound, _CAPS[bound][2]) for bound in model.unread]
    if model.ml_program is not None and model.ml_program.unread is not None:
        said.append((model.ml_program.unread, PARAMETER_COUNT_SKIPPED))
    for bound, outcome in said:
        warn_over_cap(log, model_cap(_cap(bound), _FORMAT), where, outcome)


def _weights_not_read(model_path: Path, provenance: dict[str, str], line: Line) -> None:
    """Record the count ``not_measured``, reason ``weight-reader-missing``,
    and say so in one ``INFO:`` *line*."""
    record_fact(
        provenance,
        PARAMETER_COUNT_PROVENANCE_KEY,
        Fact[int].not_measured(model_path.name, WEIGHT_READER_MISSING),
    )
    emit(
        log,
        WEIGHT_READER_MISSING_MESSAGE,
        logging.INFO,
        line=line,
        format=_FORMAT,
        file=str(model_path),
    )


def _parameter_count(
    model: CoremlModel, model_path: Path, provenance: dict[str, str]
) -> int | None:
    """An ML Program's count: the elements of its constant tensors, each
    blob once (:func:`derived_parameter_count`), from the shapes the model
    file states. Any other model type's count is ``not_measured``, reason
    ``weight-reader-missing``, said in one ``INFO:`` line, and so is an ML
    Program's whose weights are compressed (its own line); a walk a bound
    stopped is ``over-cap``. A file that names no model type (no ``Type``
    member), or a type that stores no weights
    (:data:`~pitloom.extract.ai_model._coreml_fields.WEIGHTLESS_MODEL_TYPES`),
    has no count, silently, as for any source without the fact."""
    program = model.ml_program
    if model.model_type_number is None or model.model_type in WEIGHTLESS_MODEL_TYPES:
        return None
    if program is None:
        _weights_not_read(model_path, provenance, WEIGHT_READER_MISSING_LINE)
        return None
    if program.weights_outside_const:
        _weights_not_read(model_path, provenance, WEIGHT_READER_MISSING_COMPRESSED_LINE)
        return None
    if program.unread is not None:
        record_fact(
            provenance,
            PARAMETER_COUNT_PROVENANCE_KEY,
            Fact[int].not_measured(model_path.name, OVER_CAP),
        )
        return None
    return derived_parameter_count(
        (*program.blob_shapes, *program.immediate_shapes),
        _COUNT_FIELD,
        provenance_source(model_path.name),
        provenance,
        str(model_path),
    )


def _writing_tool(
    model: CoremlModel, source: str, provenance: dict[str, str]
) -> tuple[str | None, str | None]:
    """``("coremltools", <version>)`` when ``userDefined`` states the
    version that wrote the file, as a compiled model's ``metadata.json``
    does (:func:`~pitloom.extract.ai_model._coreml_fields.coremltools_version`)."""
    version = coremltools_version(dict(model.user_defined))
    if version is None:
        return None, None
    entry = provenance_segment(
        source, "Field", USER_DEFINED_FIELD + COREMLTOOLS_VERSION_KEY
    )
    provenance["writing_tool"] = provenance["writing_tool_version"] = entry
    return "coremltools", version


def _stated(
    value: str | None, field: str, key: str, source: str, provenance: dict[str, str]
) -> str | None:
    """*value* stripped (:func:`stated_text`), its provenance under *key*
    the file's *field*; ``None`` when blank."""
    text = stated_text(value)
    if text is not None:
        provenance[key] = provenance_segment(source, "Field", field)
    return text


def _record_properties(
    model: CoremlModel, source: str, provenance: dict[str, str]
) -> tuple[dict[str, str], dict[str, object]]:
    """:func:`model_properties` with each one's provenance."""
    properties, natives = model_properties(model)
    for key in properties:
        if key.startswith(USER_DEFINED_PREFIX):
            field = USER_DEFINED_FIELD + key[len(USER_DEFINED_PREFIX) :]
        elif key == "states":
            field = states_field(model)
        else:
            field = PROPERTY_FIELDS[key]
        provenance[f"properties.{key}"] = provenance_segment(source, "Field", field)
    return properties, natives


def _io(
    model: CoremlModel, source: str, provenance: dict[str, str]
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """The inputs and outputs, with their provenance: the top-level lists,
    or the default function's."""
    where = "description" if model.io_function is None else "description.functions"
    inputs = [feature_spec(f) for f in model.inputs]
    outputs = [feature_spec(f) for f in model.outputs]
    if inputs:
        provenance["inputs"] = provenance_segment(source, "Field", f"{where}.input")
    if outputs:
        provenance["outputs"] = provenance_segment(source, "Field", f"{where}.output")
    return inputs, outputs


def _type_of_model(
    model: CoremlModel, source: str, provenance: dict[str, str]
) -> str | None:
    """The type of model the ``Type`` member is (:data:`MODEL_TYPE_LABELS`)."""
    label = MODEL_TYPE_LABELS.get(model.model_type or "")
    if label is not None:
        provenance["type_of_model"] = provenance_segment(
            provenance_segment(source, "Field", "Type"), "Method", "coreml_model_type"
        )
    return label


def _format_info(
    model: CoremlModel, file_name: str, source: str, provenance: dict[str, str]
) -> AiModelFormatInfo:
    """The format, its specification version (a stored fact; absent when
    0, which proto3 cannot tell from unset, or negative) and the tool that
    wrote the file."""
    format_version: str | None = None
    if model.specification_version is not None and model.specification_version > 0:
        format_version = str(model.specification_version)
        provenance["format_version"] = provenance_segment(
            source, "Field", "specificationVersion"
        )
    writing_tool, writing_tool_version = _writing_tool(model, source, provenance)
    return AiModelFormatInfo(
        file_name=file_name,
        model_format=_FORMAT,
        format_version=format_version,
        writing_tool=writing_tool,
        writing_tool_version=writing_tool_version,
    )


def read_coreml(model_path: Path) -> AiModelMetadata:
    """Extract metadata from a Core ML ``.mlmodel`` file.

    Reads the specification (``specificationVersion``, the model's type,
    its description and metadata), never the weights of a neural network,
    a pipeline or a classical model, nor an ``.mlpackage``'s weight file.

    - ``format_info``: ``format_version`` is ``specificationVersion``;
      ``writing_tool`` is ``coremltools`` with its version when
      ``userDefined`` states ``com.github.apple.coremltools.version``.
    - ``name``: none (the format has no name field).
    - ``description``, ``version``, ``license``: ``metadata``'s
      ``shortDescription``, ``versionString`` and ``license`` (free text).
    - ``originators``: ``metadata.author``, one name.
    - ``type_of_model``: the ``Type`` member's label
      (:data:`~pitloom.extract.ai_model._coreml_fields.MODEL_TYPE_LABELS`).
    - ``inputs``, ``outputs``: each feature as
      :func:`~pitloom.extract.ai_model._coreml_fields.feature_spec` says.
    - ``parameter_count``: an ML Program's constant tensors, each blob once,
      by the shapes the model file states (the weight file is not read);
      ``not_measured`` (``weight-reader-missing``) for an ML Program with
      compressed weights and every other type; none, silently, when the file
      names no type or one that stores no weights.
    - ``properties``: as
      :func:`~pitloom.extract.ai_model._coreml_fields.model_properties`.

    Args:
        model_path: Path to a ``.mlmodel`` file.

    Raises:
        ValueError: The file cannot be read as a Core ML model.
        pitloom.extract.ai_model.limits.ModelOverCap: The read's work
            budget was spent before the ML Program walk.
    """
    model = _load(model_path)
    _warn_unread(model, str(model_path))
    source = provenance_source(model_path.name)
    provenance: dict[str, str] = {}
    format_info = _format_info(model, model_path.name, source, provenance)
    metadata = "description.metadata."
    texts = {
        key: _stated(value, metadata + field, key, source, provenance)
        for key, value, field in (
            ("description", model.short_description, "shortDescription"),
            ("version", model.version_string, "versionString"),
            ("license", model.license, "license"),
        )
    }
    originators = originator_names(model.author)
    if originators:
        provenance[ORIGINATORS_PROVENANCE_KEY] = provenance_segment(
            source, "Field", metadata + "author"
        )
    inputs, outputs = _io(model, source, provenance)
    properties, natives = _record_properties(model, source, provenance)
    return AiModelMetadata(
        format_info=format_info,
        description=texts["description"],
        version=texts["version"],
        license=texts["license"],
        originators=originators,
        type_of_model=_type_of_model(model, source, provenance),
        parameter_count=_parameter_count(model, model_path, provenance),
        properties=properties,
        **source_metadata(properties, natives),
        inputs=inputs,
        outputs=outputs,
        provenance=provenance,
    )
