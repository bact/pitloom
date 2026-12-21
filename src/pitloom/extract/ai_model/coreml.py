# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Core ML ``.mlmodel`` metadata extractor.

Maps :func:`pitloom.extract.ai_model.formats.coreml.read_coreml` (the
standard-library reader of the protobuf specification) to
:class:`~pitloom.core.ai_metadata.AiModelMetadata`, each value with its
typed claim, the fields as ONNX's reader maps its like ones. The file is
memory mapped, never read whole.

See also: :mod:`pitloom.extract.ai_model._coreml_properties` (the
properties and their claims), :mod:`pitloom.extract.ai_model.formats.coreml`
and :mod:`pitloom.extract.ai_model.formats.coreml_program`.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Final

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.claim.outcome_names import (
    REASON_FORMAT_UNSUPPORTED,
    REASON_SOURCE_MALFORMED,
    REASON_WEIGHTS_UNDECODED,
)
from pitloom.core.legacy_entry import record_claim
from pitloom.core.model_keys import INPUT_KEY, MODEL_FORMAT_VERSION_KEY, OUTPUT_KEY
from pitloom.core.model_originators import ORIGINATORS_PROVENANCE_KEY, originator_names
from pitloom.core.source_metadata import model_cap, source_metadata
from pitloom.extract.ai_model._content_claims import (
    content_source,
    not_measured_count_claim,
    record_format_implied,
    record_licence_claim,
    record_model_claim,
)
from pitloom.extract.ai_model._coreml_properties import (
    COREMLTOOLS_VERSION_KEY,
    WEIGHTLESS_MODEL_TYPES,
    coreml_properties,
    description_location,
    feature_spec,
    metadata_location,
    record_type_of_model,
)
from pitloom.extract.ai_model._mapped_file import mapped
from pitloom.extract.ai_model._stated_text import stated_text
from pitloom.extract.ai_model.formats import FormatError, LimitExceeded, Limits
from pitloom.extract.ai_model.formats.coreml import CoremlModel
from pitloom.extract.ai_model.formats.coreml import read_coreml as read_coreml_file
from pitloom.extract.ai_model.limits import ModelOverCap
from pitloom.extract.ai_model.parameter_count import derived_parameter_count
from pitloom.messages import emit
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.model_fields import (
    BLOB_COUNTS_LINE,
    PARAMETER_COUNT_INVALID,
    PARAMETER_COUNT_SKIPPED,
)

log = logging.getLogger(__name__)

#: The bounds of a Core ML read (the defaults of
#: :class:`~pitloom.extract.ai_model.formats.Limits`).
COREML_LIMITS: Final = Limits()

_FORMAT: Final = AiModelFormat.COREML

#: Each bound as its cap is said (unit and name), and what reaching it
#: leaves out.
_CAPS: Final = {
    "max_coreml_features": ("entry", "Core-ML-features", "later features not read"),
    "max_coreml_user_defined": (
        "entry",
        "Core-ML-userDefined",
        "later userDefined entries not read",
    ),
    "max_coreml_string_bytes": ("byte", "Core-ML-string", "longer strings not read"),
    "max_coreml_total_string_bytes": (
        "byte",
        "Core-ML-strings",
        "later strings not read",
    ),
    "max_coreml_shape_rank": ("entry", "Core-ML-shape-rank", "longer shapes not read"),
    "max_coreml_type_members": (
        "entry",
        "Core-ML-Type-members",
        "later field numbers not listed",
    ),
    "max_coreml_message_parts": (
        "entry",
        "Core-ML-message-parts",
        PARAMETER_COUNT_SKIPPED,
    ),
    "max_coreml_operations": (
        "entry",
        "ML-Program-operations",
        PARAMETER_COUNT_SKIPPED,
    ),
    "max_coreml_functions": ("entry", "ML-Program-functions", PARAMETER_COUNT_SKIPPED),
    "max_coreml_nesting": ("level", "ML-Program-nesting", PARAMETER_COUNT_SKIPPED),
    "max_coreml_name_bytes": ("byte", "ML-Program-name", PARAMETER_COUNT_SKIPPED),
    "max_coreml_weights": ("entry", "ML-Program-weights", PARAMETER_COUNT_SKIPPED),
    # A work budget, not a size: each field and packed element read is 1.
    "max_coreml_work": ("unit", "Core-ML-read", PARAMETER_COUNT_SKIPPED),
}

#: Where the parameter count's shapes come from: the tensor types of the
#: ML Program's constants, as the model file states them; the weight file
#: is never opened.
_COUNT_LOCATION: Final = "/mlProgram/functions"

#: The ``Note`` of a count not made because an ML Program's weights are
#: compressed, and of one a blob stated by two element counts left out.
_COMPRESSED_NOTE: Final = "mlProgram: compressed weights"
_AMBIGUOUS_NOTE: Final = "mlProgram: a weight blob stated with two element counts"


def _cap(bound: str) -> Cap:
    """The cap of :data:`COREML_LIMITS` field *bound*."""
    unit, purpose, _outcome = _CAPS[bound]
    return model_cap(Cap(getattr(COREML_LIMITS, bound), unit, purpose), _FORMAT)


def _load(model_path: Path) -> CoremlModel:
    """The specification of the ``.mlmodel`` at *model_path*, its file
    memory mapped.

    Raises:
        ModelOverCap: The work budget was spent, or a message given in too
            many parts, before the ML Program walk
            (``over-reader-model-limit``).
        ValueError: Not a readable Core ML model, or a file that cannot be
            read or mapped (:func:`~pitloom.extract.ai_model._mapped_file.mapped`).
    """
    try:
        with mapped(model_path, "Core ML") as data:
            return read_coreml_file(data, COREML_LIMITS)
    except LimitExceeded as exc:
        raise ModelOverCap(_cap(exc.bound)) from exc
    except FormatError as exc:
        raise ValueError(f"not a readable Core ML model: {exc.reason}") from exc


def _warn_unread(model: CoremlModel, where: str) -> None:
    """One ``over-cap`` warning per bound that left part of *model* unread;
    a bound that stopped the ML Program walk leaves the parameter count
    out, whatever else it bounds."""
    said = {bound: _CAPS[bound][2] for bound in model.unread}
    if model.ml_program is not None and model.ml_program.unread is not None:
        said[model.ml_program.unread] = PARAMETER_COUNT_SKIPPED
    for bound, outcome in said.items():
        warn_over_cap(log, _cap(bound), where, outcome)


def _member_note(model: CoremlModel) -> str:
    """The ``Type`` member of *model* as a ``Note`` names it."""
    if model.model_type is not None:
        return model.model_type
    return f"Type field {model.model_type_number}"


def _not_counted(
    provenance: dict[str, str], label: str, location: str, reason: str, note: str
) -> None:
    """Record the count ``not-measured`` for *reason*, *note* naming the
    part."""
    source = content_source(label, location)
    record_claim(provenance, not_measured_count_claim(source, reason, note))


def _parameter_count(
    model: CoremlModel, label: str, provenance: dict[str, str], where: str
) -> int | None:
    """An ML Program's count: the elements of its constant tensors, each
    blob once, by the shapes the model file states
    (:func:`~pitloom.extract.ai_model.parameter_count.derived_parameter_count`).

    No count, and no claim, for a file that names no ``Type`` or one that
    stores no weights (:data:`WEIGHTLESS_MODEL_TYPES`). Otherwise no count
    is ``not-measured``: ``format-unsupported`` for a type Pitloom has no
    rule to count, ``weights-undecoded`` for compressed weights,
    ``over-reader-field-limit`` for a walk a bound stopped and
    ``source-malformed`` for a blob stated by two element counts, said in
    one ``parameter-count-invalid`` warning; the scanner gives the first
    two a ``partial`` outcome."""
    program = model.ml_program
    if model.model_type_number is None or model.model_type in WEIGHTLESS_MODEL_TYPES:
        return None
    if program is None:
        member = _member_note(model)
        location = f"/{model.model_type or model.model_type_number}"
        _not_counted(provenance, label, location, REASON_FORMAT_UNSUPPORTED, member)
        return None
    if program.unread is not None:
        source = content_source(label, _COUNT_LOCATION)
        record_claim(provenance, not_measured_count_claim(source))
        return None
    if program.compressed:
        _not_counted(
            provenance,
            label,
            _COUNT_LOCATION,
            REASON_WEIGHTS_UNDECODED,
            _COMPRESSED_NOTE,
        )
        return None
    if program.ambiguous:
        emit(
            log,
            PARAMETER_COUNT_INVALID,
            logging.WARNING,
            line=BLOB_COUNTS_LINE,
            format=_FORMAT,
            file=where,
        )
        _not_counted(
            provenance,
            label,
            _COUNT_LOCATION,
            REASON_SOURCE_MALFORMED,
            _AMBIGUOUS_NOTE,
        )
        return None
    source = content_source(label, _COUNT_LOCATION)
    return derived_parameter_count(program.shapes, source, provenance, where)


def _io(
    model: CoremlModel, label: str, provenance: dict[str, str]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The inputs and outputs, each with its claim: the top-level lists,
    or the default function's."""
    inputs = [feature_spec(f) for f in model.inputs]
    outputs = [feature_spec(f) for f in model.outputs]
    for key, values, field in (
        (INPUT_KEY, inputs, "input"),
        (OUTPUT_KEY, outputs, "output"),
    ):
        if values:
            location = description_location(model, field)
            record_model_claim(provenance, key, label, location)
    return inputs, outputs


def _format_info(
    model: CoremlModel, file_name: str, label: str, provenance: dict[str, str]
) -> AiModelFormatInfo:
    """The format, its specification version (absent when 0, which proto3
    cannot tell from unset, or negative) and the tool that wrote the file:
    ``coremltools``, the tool the ``userDefined`` key
    :data:`~pitloom.extract.ai_model._coreml_properties.COREMLTOOLS_VERSION_KEY`
    names, with the version it states."""
    version = model.specification_version
    format_version = str(version) if version is not None and version > 0 else None
    if format_version is not None:
        record_model_claim(
            provenance, MODEL_FORMAT_VERSION_KEY, label, "/specificationVersion"
        )
    tool_version = stated_text(dict(model.user_defined).get(COREMLTOOLS_VERSION_KEY))
    writing_tool = None
    if tool_version is not None:
        writing_tool = "coremltools"
        location = metadata_location("userDefined", COREMLTOOLS_VERSION_KEY)
        record_format_implied(provenance, "writing_tool", label, location)
        record_model_claim(provenance, "writing_tool_version", label, location)
    return AiModelFormatInfo(
        file_name=file_name,
        model_format=_FORMAT,
        format_version=format_version,
        writing_tool=writing_tool,
        writing_tool_version=tool_version,
    )


def _stated(
    provenance: dict[str, str], label: str, field: str, value: str | None, key: str
) -> str | None:
    """*value* stripped (:func:`stated_text`), its claim under *field* at
    the ``Metadata`` field *key*; ``None`` when absent or blank."""
    text = stated_text(value)
    if text:
        record_model_claim(provenance, field, label, metadata_location(key))
    return text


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
    - ``type_of_model``: for a generalised linear model, a support vector
      machine or a tree ensemble only; the ``Type`` member set is the
      property ``model_type``.
    - ``inputs``, ``outputs``: each feature as
      :func:`~pitloom.extract.ai_model._coreml_properties.feature_spec`
      says; a multi-function model's default function's when the top level
      lists none.
    - ``parameter_count``: an ML Program's constant tensors, each blob
      once, by the shapes the model file states (the weight file is not
      read); see :func:`_parameter_count` for when there is none.
    - ``properties``: as
      :func:`~pitloom.extract.ai_model._coreml_properties.coreml_properties`.

    Raises:
        pitloom.extract.ai_model.limits.ModelOverCap: The read's work
            budget was spent, or a message given in too many parts, before
            the ML Program walk.
        ValueError: The file cannot be read as a Core ML model.
    """
    model = _load(model_path)
    where = str(model_path)
    _warn_unread(model, where)
    label = model_path.name
    provenance: dict[str, str] = {}
    format_info = _format_info(model, label, label, provenance)
    properties, natives = coreml_properties(model, label, provenance)
    type_of_model = record_type_of_model(model, label, properties, provenance)
    license_text = stated_text(model.license)
    if license_text:
        record_licence_claim(provenance, label, metadata_location("license"))
    originators = originator_names(model.author)
    if originators:
        location = metadata_location("author")
        record_model_claim(provenance, ORIGINATORS_PROVENANCE_KEY, label, location)
    inputs, outputs = _io(model, label, provenance)
    return AiModelMetadata(
        format_info=format_info,
        description=_stated(
            provenance,
            label,
            "description",
            model.short_description,
            "shortDescription",
        ),
        version=_stated(
            provenance, label, "version", model.version_string, "versionString"
        ),
        license=license_text,
        originators=originators,
        type_of_model=type_of_model,
        parameter_count=_parameter_count(model, label, provenance, where),
        properties=properties,
        **source_metadata(properties, natives),
        inputs=inputs,
        outputs=outputs,
        provenance=provenance,
    )
