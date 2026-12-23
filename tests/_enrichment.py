# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fields an enrichment run adds, made for a test, and those the
``enrichment`` records of an SBOM name."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import Any

from pitloom.enrich._readme_claims import card_claim
from pitloom.enrich.base import EnrichedField, EnrichmentResult

__all__ = ["card_field", "enriched_values", "enrichment_records", "found_fields"]


def card_field(field: str, value: str, pointer: str = "#/x") -> EnrichedField:
    """*value*, added under the key *field* by a ``README.md`` card."""
    claim = card_claim("README.md", pointer, field.partition(".")[0])
    return EnrichedField.of(field, claim, value)


def found_fields(result: EnrichmentResult) -> list[tuple[str, str | None]]:
    """The key and the value of each field *result* holds."""
    return [(found.field, found.claim.value) for found in result.fields]


def enrichment_records(graph: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The statement of each ``enrichment`` annotation of *graph*."""
    statements = [
        json.loads(element["statement"])
        for element in graph
        if element.get("type") == "Annotation" and element.get("statement")
    ]
    return [found for found in statements if found.get("kind") == "enrichment"]


def enriched_values(graph: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The value (a list for several) of each field the ``enrichment``
    records of *graph* name."""
    return {
        field: [one["value"] for one in claims]
        if isinstance(claims, list)
        else claims["value"]
        for record in enrichment_records(graph)
        for field, claims in record["field"].items()
    }
