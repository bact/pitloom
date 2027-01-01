# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""CRFsuite model metadata extractor.

Maps :func:`pitloom.extract.ai_model.formats.crfsuite.read_crfsuite` (the
pure-Python header-and-label reader) to
:class:`~pitloom.core.ai_metadata.AiModelMetadata`.

See also: :mod:`pitloom.extract.ai_model.formats.crfsuite`.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim.technique_names import TECHNIQUE_LABEL_SUMMARY
from pitloom.core.claim_entry import record_claim
from pitloom.core.masked_cut import masked_start
from pitloom.core.model_keys import (
    LABEL_PROPERTY,
    MODEL_FORMAT_VERSION_KEY,
    OUTPUT_KEY,
    property_key,
)
from pitloom.core.quote_source import quote_source
from pitloom.core.source_metadata import (
    MAX_MODEL_ENTRIES,
    record_scalar_property,
    source_metadata,
)
from pitloom.extract.ai_model._content_claims import (
    content_source,
    feature_count_claim,
    inferred_claim,
    record_format_implied,
    record_looked_up,
    record_model_claim,
)
from pitloom.extract.ai_model.coined_words import CONDITIONAL_RANDOM_FIELD
from pitloom.extract.ai_model.formats import FormatError, Limits
from pitloom.extract.ai_model.formats.crfsuite import (
    read_crfsuite as read_crfsuite_header,
)
from pitloom.extract.ai_model.limits import NO_LABEL, recordable_labels
from pitloom.messages.files import (
    Cap,
    warn_over_cap,
)

log = logging.getLogger(__name__)

_LIMITS = Limits(max_crfsuite_labels=MAX_MODEL_ENTRIES)

#: Labels named in the generated description; the rest are counted.
_DESCRIPTION_LABELS = 20

#: Characters of one label shown in the description (a label can be 4 KiB).
_SHOWN_LABEL_CHARS = 64

#: The model type in the header (version 100, the one read: the type is
#: bytes 8-11 after the magic and the file size, crf1d_model.c header_t).
_TYPE_AT = "header/type[bytes 8-11]"
#: The format version in the header, after the model type.
_VERSION_AT = "header/version[bytes 12-15]"
# Where each property comes from in the file: its claim's location (a
# header field at fixed bytes, a chunk's field, the labels chunk; a chunk
# lies at an offset the header states, so its field has no fixed bytes).
# Written by hand: the generic helper would cite ``num_features``, the
# header field that is always 0.
_PROPERTY_FIELDS = {
    LABEL_PROPERTY: "labels",
    "model_type": _TYPE_AT,
    "attribute_count": "header/num_attrs[bytes 24-27]",
    "feature_count": "FEAT/num",
    "num_labels": "header/num_labels[bytes 20-23]",
}


def _shown(label: str) -> str:
    """*label* cut to :data:`_SHOWN_LABEL_CHARS` characters, not inside a
    credential (:func:`~pitloom.core.masked_cut.masked_start`)."""
    if len(label) <= _SHOWN_LABEL_CHARS:
        return label
    return masked_start(label, _SHOWN_LABEL_CHARS - 3) + "..."


def _description(labels: tuple[str, ...]) -> str | None:
    """A one-line description naming the first labels, or ``None`` without."""
    if not labels:
        return None
    shown = ", ".join(_shown(label) for label in labels[:_DESCRIPTION_LABELS])
    more = len(labels) - _DESCRIPTION_LABELS
    suffix = f", ... ({more} more)" if more > 0 else ""
    noun = "label" if len(labels) == 1 else "labels"
    return f"CRFsuite model with {len(labels)} {noun}: {shown}{suffix}"


def _labels_cap(bound: str) -> Cap:
    """The cap of :data:`_LIMITS` field *bound*, a labels bound."""
    if bound == "max_crfsuite_labels":
        return Cap(_LIMITS.max_crfsuite_labels, "label", "label-count")
    return Cap(_LIMITS.max_crfsuite_labels_chunk_bytes, "byte", "labels-chunk")


def read_crfsuite(model_path: Path) -> AiModelMetadata:
    """Extract metadata from a CRFsuite model file.

    Reads the header and the label strings only: never the feature weights
    or the attribute strings (training-text features). The file carries no
    name, version or licence. A model over a labels bound (count, chunk
    size, one label's length) keeps its counts but records no label, with
    one warning.

    ``outputs`` is one ``label_sequence`` of symbolic length
    ``sequence_length``: a tagger emits one label per input item.
    ``parameter_count`` is the ``FEAT`` chunk's feature count: each feature
    stores one weight (unset for a model of no feature).

    Args:
        model_path: Path to a CRFsuite model (``.crfsuite``, or ``.model``).

    Returns:
        AiModelMetadata with available fields populated.

    Raises:
        ValueError: The file cannot be read as a CRFsuite model.
    """
    try:
        with model_path.open("rb") as handle:
            model = read_crfsuite_header(handle, _LIMITS)
    except FormatError as exc:
        raise ValueError(f"not a readable CRFsuite model: {exc.reason}") from exc
    except OSError as exc:
        raise ValueError(
            f"Failed to read CRFsuite file {quote_source(model_path)}: {exc}"
        ) from exc

    label = model_path.name
    count = model.num_labels
    labels: tuple[str, ...] = ()
    if model.labels_unread is not None:
        cap = _labels_cap(model.labels_unread)
        warn_over_cap(log, cap, str(model_path), NO_LABEL)
    else:
        labels = recordable_labels(model.labels or (), _LIMITS, str(model_path))
    properties: dict[str, str] = {}
    natives: dict[str, Any] = {}
    if model.labels is not None and len(labels) == count:  # none skipped
        properties[LABEL_PROPERTY] = canonical_json(list(labels))
        natives[LABEL_PROPERTY] = labels
    properties["model_type"] = model.model_type
    for key, value in (
        ("attribute_count", model.num_attributes),
        ("feature_count", model.num_features),
        ("num_labels", count),
    ):
        record_scalar_property(properties, natives, key, value)
    provenance: dict[str, str] = {}
    record_looked_up(provenance, "type_of_model", label, _TYPE_AT)
    for key, where in _PROPERTY_FIELDS.items():
        if key in properties:
            record_model_claim(provenance, property_key(key), label, where)

    # Each feature the FEAT chunk lists carries one weight (crf1d_model.c
    # crf1dmw_put_feature); a trained model keeps only the non-zero ones.
    parameter_count = model.num_features or None
    if parameter_count:
        record_claim(
            provenance,
            feature_count_claim(content_source(model_path.name, "FEAT.num")),
        )

    outputs: list[dict[str, Any]] = []
    if labels:
        record_claim(
            provenance,
            inferred_claim(
                "description", content_source(label, "labels"), TECHNIQUE_LABEL_SUMMARY
            ),
        )
    if count:
        # One label per input item: the length is the input's, not the
        # label count (that is properties.num_labels).
        record_format_implied(provenance, OUTPUT_KEY, label, _TYPE_AT)
        outputs = [{"name": "label_sequence", "shape": ["sequence_length"]}]

    record_model_claim(provenance, MODEL_FORMAT_VERSION_KEY, label, _VERSION_AT)
    return AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name=model_path.name,
            model_format=AiModelFormat.CRFSUITE,
            format_version=str(model.version),
            framework="crfsuite",
        ),
        description=_description(labels),
        type_of_model=CONDITIONAL_RANDOM_FIELD,
        parameter_count=parameter_count,
        properties=properties,
        **source_metadata(properties, natives),
        outputs=outputs,
        provenance=provenance,
    )
