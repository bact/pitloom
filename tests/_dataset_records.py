# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""References to one dataset, and the conflict records an SBOM has of it."""

from __future__ import annotations

import json
from typing import Any

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
)
from pitloom.core.claim_entry import claims_entry
from pitloom.core.dataset_metadata import (
    DatasetMetadata,
    DatasetReference,
    FurtherLicences,
    provenance_key,
)
from tests._assembling import build_model
from tests._author_routes import CREATED


def reference(card: str, **fields: Any) -> DatasetReference:
    """A reference to the dataset ``d`` whose *fields* the file *card* states."""
    meta = DatasetMetadata(name="d", **fields)
    for name in fields:
        if name == "further_licenses":
            continue
        key = provenance_key(name)
        source = cm.SourceRef(label=card, kind=cm.KIND_CARD, location=f"#/{name}")
        claim = cm.Claim(
            field=key, source=source, asserter=cm.ORIGINATOR, basis=cm.DECLARED
        )
        meta.provenance[key] = claims_entry(claim)
    return DatasetReference("trainedOn", meta)


def statements(sbom: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The conflict records of the one dataset, and its claims."""
    graph = json.loads(sbom)["@graph"]
    (package,) = [e for e in graph if e["type"] == "dataset_DatasetPackage"]
    found = [
        json.loads(e["statement"])
        for e in graph
        if e["type"] == "Annotation" and e["subject"] == package["spdxId"]
    ]
    claims = [one["field"] for one in found if one["kind"] == "fields"]
    return [o for o in found if o["kind"] == "conflict"], (claims or [{}])[0]


def build(*references: DatasetReference) -> str:
    info = AiModelFormatInfo(model_format=AiModelFormat.GGUF)
    model = AiModelMetadata(name="m", format_info=info, datasets=list(references))
    return build_model(model, CREATED).to_json()


def sides(record: dict[str, Any]) -> list[tuple[str, str, str]]:
    return [(o["value"], o["status"], o["source"]) for o in record["candidate"]]


def listed(first: str, *further: str) -> dict[str, Any]:
    more = FurtherLicences(further, "dataset card") if further else None
    return {"license": first, **({"further_licenses": more} if more else {})}
