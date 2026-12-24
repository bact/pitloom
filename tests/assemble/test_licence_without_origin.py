# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's or dataset's licence whose origin was not recorded, as a library
caller can give it: declared as ever, with no made-up source entry. Every
reader of Pitloom records the origin."""

from __future__ import annotations

import json
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.creation import CreationMetadata
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.document import DocumentModel
from pitloom.core.project import ProjectMetadata
from tests._assembling import build, build_model
from tests._root_licence import said

_AT = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
#: What the graph holds for a value that has an element of its own.
_ELEMENT = {
    "NOASSERTION": "expandedlicensing_NoAssertionLicense",
    "NONE": "expandedlicensing_NoneLicense",
}
_RECORDED = "Source: README.md | Field: license"


def _graph(route: str, licence: str, provenance: dict[str, str]) -> list[Any]:
    model = AiModelMetadata(name="thing", license=licence, provenance=provenance)
    if route == "dataset":
        held = DatasetMetadata("thing", license=licence, provenance=provenance)
        model = AiModelMetadata(
            name="m", datasets=[DatasetReference("trainedOn", held)]
        )
    if route == "project":
        project = ProjectMetadata(name="demo", version="1")
        document = DocumentModel(project=project, ai_models=[model])
        exporter = build(document)
    else:
        exporter = build_model(model, _AT)
    graph: list[Any] = json.loads(exporter.to_json())["@graph"]
    return graph


def _entries(graph: list[Any]) -> list[dict[str, Any]]:
    """The provenance recorded for a licence, in either form."""
    held = [json.loads(e["statement"]) for e in graph if "statement" in e]
    return [
        record[form]["license"]
        for record in held
        for form in ("field", "legacy")
        if "license" in record.get(form, {})
    ]


@pytest.mark.parametrize("route", ["model", "project", "dataset"])
@pytest.mark.parametrize("licence", ["MIT", "Acme Terms", "NOASSERTION", "NONE"])
def test_a_licence_of_no_recorded_origin_is_declared_with_no_source(
    route: str, licence: str
) -> None:
    for provenance in ({}, {"license": _RECORDED}):
        graph = _graph(route, licence, provenance)
        (package,) = (
            e["spdxId"]
            for e in graph
            if e.get("name") == "thing" and e["type"].endswith("Package")
        )
        found = said(graph, package)
        assert (found.declared, found.concluded) == (
            [_ELEMENT.get(licence, licence)],
            [],
        )
        sources = {entry.get("source") for entry in _entries(graph)}
        assert sources == ({"README.md"} if provenance else set())


@pytest.mark.parametrize(
    ("licence", "text"),
    [
        ("mit", "license: Normalized-From: mit | Tool: "),
        ("GPL-2.0", "license: Deprecated-License-Id: GPL-2.0 ("),
        ("none", "license: Normalized-From: none"),
    ],
)
def test_the_comment_starts_with_what_was_done(licence: str, text: str) -> None:
    graph = _graph("model", licence, {})
    comments = [e["comment"] for e in graph if "license: " in e.get("comment", "")]
    assert comments and all(f"Metadata provenance: {text}" in c for c in comments)


def test_what_was_done_to_such_a_licence_is_still_said() -> None:
    (entry,) = _entries(_graph("model", "MIT License", {}))
    assert entry["normalized-from"] == "MIT License"
    assert "source" not in entry
