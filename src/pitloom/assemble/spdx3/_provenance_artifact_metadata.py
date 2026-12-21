# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Build the SPDX 3 Annotation that embeds a model's verbatim metadata (P1).

P1 is a use case of
``working-docs/implementation/provenance/use-case-catalog.md``.

See Also:
    :mod:`pitloom.assemble.spdx3.provenance` for the other provenance
    Annotations.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any, NamedTuple, cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.provenance import build_json_annotation
from pitloom.core.canonical_json import (
    canonical_json,
    canonical_json_bytes,
    json_safe,
)
from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.models import generate_spdx_id
from pitloom.core.provenance import require_max_source_metadata_bytes
from pitloom.core.source_metadata import MAX_MODEL_ENTRIES
from pitloom.messages.config import Parameter
from pitloom.messages.files import Cap, warn_metadata_budget

log = logging.getLogger(__name__)

_BUDGET = "max-source-metadata-bytes"


class KeysLeftOut(NamedTuple):
    """The metadata keys of a file a reader left out of ``raw_metadata``,
    counted, not named: *capped* over
    :data:`~pitloom.core.source_metadata.MAX_MODEL_ENTRIES`
    (``AiModelMetadata.raw_metadata_dropped``), *unread* not reached by a
    read in part (``AiModelMetadata.raw_metadata_unread``)."""

    capped: int = 0
    unread: int = 0


#: No key left out.
NONE_LEFT_OUT = KeysLeftOut()


#: Statement-schema URL for a preserved verbatim artifact-metadata blob (P1).
#: A scalar is its :func:`~pitloom.core.scalar_text.scalar_text`;
#: ``valueTypes`` names the type of each non-string scalar.
ARTIFACT_METADATA_SCHEMA_URL = SCHEMA_BASE + "artifact-metadata/2"

__all__ = [
    "ARTIFACT_METADATA_SCHEMA_URL",
    "NONE_LEFT_OUT",
    "KeysLeftOut",
    "build_source_metadata_annotation",
]


def _artifact_metadata_envelope(
    source_format: str,
    kept_metadata: dict[str, Any],
    dropped_keys: list[str],
    max_metadata_bytes: int,
    value_types: Mapping[str, str],
    left_out: KeysLeftOut,
) -> dict[str, Any]:
    """Build the artifact-metadata ``statement`` envelope (P1).

    ``valueTypes`` holds the *value_types* of the kept keys, and is left out
    when there are none. ``truncatedKeyCount`` counts the *dropped_keys*
    (named in ``truncatedKeys``, cut to ``maxMetadataBytes``) and the keys
    *left_out* by the reader, over ``maxEntries`` or unread (unnamed:
    listing them would cost what the cap saves).
    """
    statement: dict[str, Any] = {
        "schema": ARTIFACT_METADATA_SCHEMA_URL,
        "kind": "artifact-metadata",
        "format": source_format,
        "metadata": kept_metadata,
    }
    kept_types = {k: v for k, v in value_types.items() if k in kept_metadata}
    if kept_types:
        statement["valueTypes"] = kept_types  # RFC 8785 sorts the keys
    left_out_count = left_out.capped + left_out.unread
    if dropped_keys or left_out_count:
        statement["truncated"] = True
        statement["truncatedKeyCount"] = len(dropped_keys) + left_out_count
    if dropped_keys:
        # Canonical: RFC 8785 doesn't reorder JSON arrays -- this sort is
        # load-bearing.
        statement["truncatedKeys"] = sorted(dropped_keys)
        statement["maxMetadataBytes"] = max_metadata_bytes
    if left_out.capped:
        statement["maxEntries"] = MAX_MODEL_ENTRIES
    return statement


def _truncate_metadata_for_budget(
    metadata: dict[str, Any],
    source_format: str,
    max_metadata_bytes: int,
    value_types: Mapping[str, str],
    left_out: KeysLeftOut,
) -> tuple[dict[str, Any], list[str]] | None:
    """Drop the largest metadata entries first until the artifact-metadata
    envelope's serialised size fits ``max_metadata_bytes``. A dropped key
    takes its ``valueTypes`` entry with it.

    Returns ``(kept_metadata, dropped_keys)`` -- ``dropped_keys`` is empty
    when nothing needed dropping. Returns ``None`` if even an empty
    ``metadata: {}`` (plus the marker fields) wouldn't fit the budget.

    Re-checks the real serialised size of the candidate envelope at every
    step rather than approximating it -- the realistic key count here (a
    single AI model's metadata table) is small enough (dozens of keys, not
    thousands) that this stays cheap even though it isn't asymptotically
    optimal.
    """
    sanitized = cast(dict[str, Any], json_safe(metadata))

    def envelope_bytes(kept: dict[str, Any], dropped: list[str]) -> int:
        envelope = _artifact_metadata_envelope(
            source_format,
            kept,
            dropped,
            max_metadata_bytes,
            value_types,
            left_out,
        )
        return len(canonical_json_bytes(envelope))

    if envelope_bytes(sanitized, []) <= max_metadata_bytes:
        return sanitized, []

    entry_bytes = {
        key: len(canonical_json_bytes(key)) + 1 + len(canonical_json_bytes(value))
        for key, value in sanitized.items()
    }
    # Canonical: this order (largest entry first, key as tiebreak) decides
    # *which* keys get dropped when the budget is tight, not just their
    # order -- content-affecting, not cosmetic. Final truncatedKeys order
    # is re-sorted alphabetically above regardless.
    drop_order = sorted(sanitized, key=lambda key: (-entry_bytes[key], key))

    kept = dict(sanitized)
    dropped: list[str] = []
    for key in drop_order:
        del kept[key]
        dropped.append(key)
        if envelope_bytes(kept, dropped) <= max_metadata_bytes:
            return kept, dropped

    return None


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def build_source_metadata_annotation(
    subject_spdx_id: str,
    source_format: str,
    metadata: dict[str, Any],
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    max_metadata_bytes: int = 0,
    value_types: Mapping[str, str] | None = None,
    left_out: KeysLeftOut = NONE_LEFT_OUT,
    where: str | None = None,
) -> spdx3.Annotation | None:
    """Return an Annotation embedding verbatim original metadata (P1).

    *value_types* (``AiModelMetadata.raw_metadata_types``) becomes the
    envelope's ``valueTypes``, cut to the keys kept.

    *left_out* (:class:`KeysLeftOut`), the keys the reader left out, marks
    the result ``truncated`` with that ``truncatedKeyCount``, without naming
    the keys; ``maxEntries`` when some are over the entry cap.

    *where* names the model in the ``over-cap`` line (``FILE=``); by
    default the subject's spdxId.

    ``max_metadata_bytes`` (0 = unlimited, the default) caps the serialised
    Annotation's size: when exceeded, the largest metadata entries are
    dropped first and the result is marked with
    ``truncated``/``truncatedKeys``/``truncatedKeyCount``/
    ``maxMetadataBytes`` so the reduction is visible rather than silent.
    If even an empty ``metadata: {}`` plus the marker fields wouldn't fit
    the budget, no Annotation is emitted at all.
    """
    if not metadata:
        return None

    max_metadata_bytes = require_max_source_metadata_bytes(
        max_metadata_bytes, Parameter("max_metadata_bytes")
    )
    types = value_types or {}
    dropped_keys: list[str] = []
    kept_metadata = metadata
    if max_metadata_bytes:
        cap = Cap.of_model(max_metadata_bytes, "byte", _BUDGET, source_format)
        where = subject_spdx_id if where is None else where
        result = _truncate_metadata_for_budget(
            metadata, source_format, max_metadata_bytes, types, left_out
        )
        if result is None:
            warn_metadata_budget(log, cap, where, None)
            return None
        kept_metadata, dropped_keys = result
        if dropped_keys and not kept_metadata:
            warn_metadata_budget(log, cap, where, len(dropped_keys))

    statement = _artifact_metadata_envelope(
        source_format,
        kept_metadata,
        dropped_keys,
        max_metadata_bytes,
        types,
        left_out,
    )
    annotation_spdx_id = generate_spdx_id(
        "Annotation", doc_name=doc_name, doc_uuid=doc_uuid
    )
    return build_json_annotation(
        subject_spdx_id, canonical_json(statement), creation_info, annotation_spdx_id
    )
