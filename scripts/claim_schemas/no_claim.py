# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The schema of each record that holds no claim: the unification record
and the artefact metadata. Neither has a key set in the code: their keys
are listed here, and a test holds them to their writers.

See also: :mod:`scripts.claim_schemas.records` (the other records).
"""

from __future__ import annotations

from typing import Final

from pitloom.assemble.spdx3.provenance import (
    ARTIFACT_METADATA_SCHEMA_URL,
    UNIFICATION_SCHEMA_URL,
)
from scripts.claim_schemas.parts import TEXT, WORD, Schema, closed, texts, word

__all__ = ["artifact_metadata", "unification"]

#: The ``kind`` of each record, as its writer spells it.
_UNIFICATION_KIND: Final = "unification"
_ARTIFACT_METADATA_KIND: Final = "artifact-metadata"


def unification() -> Schema:
    """What a merge unified."""
    properties: Schema = {
        "schema": {"const": UNIFICATION_SCHEMA_URL},
        "kind": {"const": _UNIFICATION_KIND},
        "criterion": TEXT,
        "unified": texts(0),
        "fragment": texts(0),
    }
    return closed(properties, properties)


def artifact_metadata() -> Schema:
    """A model's own metadata as read. Every scalar is text, at any depth;
    ``value_type`` names the type of one that was a number or a boolean.
    ``truncated`` and ``truncated_key_count`` go together, and
    ``truncated_key`` names those of the keys counted that are known by
    name: a schema cannot say that they are no more than the count."""
    collection: Final[Schema] = {"$ref": "#/$defs/metadata"}
    value: Final[Schema] = {"$ref": "#/$defs/value"}
    properties: Schema = {
        "schema": {"const": ARTIFACT_METADATA_SCHEMA_URL},
        "kind": {"const": _ARTIFACT_METADATA_KIND},
        "format": {"type": "string", "minLength": 1},
        "metadata": collection,
        "value_type": {
            "type": "object",
            "minProperties": 1,
            "additionalProperties": word(),
        },
        "truncated": {"const": True},
        "truncated_key_count": {"type": "integer", "minimum": 1},
        "truncated_key": {**texts(), "uniqueItems": True},
    }
    return {
        **closed(properties, ["schema", "kind", "format", "metadata"]),
        "dependentRequired": {
            "truncated": ["truncated_key_count"],
            "truncated_key_count": ["truncated"],
            "truncated_key": ["truncated"],
        },
        "$defs": {
            "metadata": {"type": "object", "additionalProperties": value},
            "value": {"anyOf": [TEXT, {"type": "array", "items": value}, collection]},
            **WORD,
        },
    }
