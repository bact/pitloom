# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's or dataset's licence whose origin was not recorded, as a library
caller can give it: declared as ever, the claim of the caller, whose script
is the source. Every reader of Pitloom records the origin."""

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
from tests._claim_entries import words_entry
from tests._root_licence import said

_AT = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
#: What the graph holds for a value that has an element of its own.
_ELEMENT = {
    "NOASSERTION": "expandedlicensing_NoAssertionLicense",
    "NONE": "expandedlicensing_NoneLicense",
}
_HERE = "tests/assemble/test_licence_without_origin.py"
_WORDS = "as its README.md says"
_RECORDED = words_entry("license", _WORDS, _HERE)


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
    found = [
        record[form]["license"]
        for record in held
        for form in ("field", "legacy")
        if "license" in record.get(form, {})
    ]
    return [
        claim for one in found for claim in (one if isinstance(one, list) else [one])
    ]


@pytest.mark.parametrize("route", ["model", "project", "dataset"])
@pytest.mark.parametrize("licence", ["MIT", "Acme Terms", "NOASSERTION", "NONE"])
def test_a_licence_of_no_recorded_origin_is_declared_by_the_caller(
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
        value = _ELEMENT.get(licence, licence)
        concluded = route != "dataset" and licence in ("MIT", "NONE")
        assert (found.declared, found.concluded) == ([value], [value] * concluded)
        claim, *rest = _entries(graph)
        assert len(rest) == len(found.concluded)
        assert (claim["source"], claim["asserter"]) == (_HERE, "sbom-author")
        assert claim.get("note") == (_WORDS if provenance else None)


@pytest.mark.parametrize(
    ("licence", "said_of_it"),
    [
        ("mit", {"change": ["form"]}),
        ("MIT License", {"change": ["respelled"], "written": "MIT License"}),
        ("GPL-2.0", {"superseded": "GPL-2.0 (GPL-2.0-only or GPL-2.0-or-later)"}),
        ("none", {"change": ["form"]}),
    ],
)
def test_what_was_done_to_such_a_licence_is_said(
    licence: str, said_of_it: dict[str, Any]
) -> None:
    claim, concluded = _entries(_graph("model", licence, {}))
    assert concluded["asserter"] == "sbom-tool"
    assert claim.items() >= said_of_it.items()
