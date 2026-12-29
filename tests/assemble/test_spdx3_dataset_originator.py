# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dataset's creator as its ``originatedBy``: its claim, the enrichment
that added it, and what a merge keeps of two SBOMs.

See also: tests/assemble/test_ai_originators.py (one Agent per name) and
tests/assemble/test_loom_dataset_agents.py (the ``loom.run`` route).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._agents import add_originated_by
from pitloom.assemble.spdx3.creation_info import build_enrichment_creation_info
from pitloom.assemble.spdx3.dataset import add_datasets_for_model
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
)
from pitloom.core.config import FragmentConfig
from pitloom.core.creation import CreationMetadata
from pitloom.core.dataset_metadata import (
    DATASET_CREATOR_KEY,
    DatasetMetadata,
    DatasetReference,
    provenance_key,
)
from pitloom.core.model_name_cap import (
    MAX_MODEL_NAME_CHARS,
    cap_model_name,
)
from pitloom.core.models import _clear_doc_counters
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._assembling import build_model
from tests._claim_entries import file_entry
from tests.warning_helpers import logged_warnings

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

_AI = "https://example.org/model"


def _graph(exporter: Spdx3JsonExporter) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(exporter.to_json())["@graph"]
    return graph


def _build(
    creator: str | None, *, enriched: bool = False
) -> tuple[Spdx3JsonExporter, str]:
    """An exporter holding the dataset ``d`` with *creator*, and the id of
    the creation info of its enrichment run (``""``: not *enriched*)."""
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    infos = {}
    by = ""
    if enriched:
        info, tool = build_enrichment_creation_info(
            "pitloom.enrich.readme", ci, _DOC_NAME, _DOC_UUID
        )
        exporter.object_set.add(tool)
        infos["d"] = info
        by = str(tool.spdxId)
    meta = DatasetMetadata(
        name="d",
        creator=creator,
        provenance={DATASET_CREATOR_KEY: file_entry("card")} if creator else {},
    )
    add_datasets_for_model(
        _AI,
        [DatasetReference(relationship_type="trainedOn", metadata=meta)],
        ci,
        _DOC_NAME,
        _DOC_UUID,
        exporter,
        ai_model=AiModelMetadata(),
        dataset_creation_info=infos,
    )
    return exporter, by


def _of_type(graph: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    return [e for e in graph if e["type"] == kind]


def _names(graph: list[dict[str, Any]], ids: list[str]) -> list[str]:
    names = {e["spdxId"]: e.get("name", "") for e in graph if "spdxId" in e}
    return [names[i] for i in ids]


def test_the_claim_of_a_creator_has_the_key_of_the_property() -> None:
    assert provenance_key("creator") == DATASET_CREATOR_KEY == "originated_by"
    graph = _graph(_build("Alice")[0])
    (note,) = _of_type(graph, "Annotation")
    assert "originated_by" in json.loads(note["statement"])["field"]


def test_a_creator_an_enrichment_added_says_who_added_it() -> None:
    """The property has no creation info of its own: the dataset package and
    the claim of the creator carry the enrichment run's, its Agent the
    document's."""
    exporter, tool = _build("Alice", enriched=True)
    graph = _graph(exporter)
    infos = {e.get("@id"): e for e in _of_type(graph, "CreationInfo")}
    (package,) = _of_type(graph, "dataset_DatasetPackage")
    (note,) = _of_type(graph, "Annotation")
    (agent,) = _of_type(graph, "Agent")
    assert note["subject"] == package["spdxId"]
    assert package["originatedBy"] == [agent["spdxId"]]

    def used(element: dict[str, Any]) -> list[str]:
        info = element["creationInfo"]
        found = infos[info] if isinstance(info, str) else info
        return list(found.get("createdUsing", []))

    assert used(package) == used(note) == [tool]
    assert tool not in used(agent)


def test_a_long_creator_name_is_cut_on_the_model_route(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = _sbom("c" * 5000)
    (agent,) = _of_type(graph, "Agent")
    assert agent["name"] == cap_model_name("c" * 5000)
    assert len(agent["name"]) == MAX_MODEL_NAME_CHARS
    assert [m for m in logged_warnings(caplog) if "dataset creator name cut" in m]


def test_originated_by_is_one_list_without_doubles_in_stable_order() -> None:
    exporter, _ = _build("Alice")
    (package,) = [
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.dataset_DatasetPackage)
    ]
    add_originated_by(package, ["urn:x:b", "urn:x:c", "urn:x:b"])
    add_originated_by(package, ["urn:x:c"])
    first = list(package.originatedBy)
    assert len(first) == 3 and first[1:] == ["urn:x:b", "urn:x:c"]


def _sbom(creator: str) -> list[dict[str, Any]]:
    """The graph of one model's SBOM, its dataset ``d`` made by *creator*,
    without the record of its run, which names the document."""
    model = AiModelMetadata(
        name="m",
        format_info=AiModelFormatInfo(model_format=AiModelFormat.ONNX),
        datasets=[
            DatasetReference(
                relationship_type="trainedOn",
                metadata=DatasetMetadata(name="d", creator=creator),
            )
        ],
    )
    created = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
    graph = _graph(build_model(model, created))
    return [e for e in graph if not str(e.get("spdxId", "")).endswith("-run-1")]


def _merged(tmp_path: Path, *documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The graph of *documents* merged into an empty document."""
    fragments = []
    for index, graph in enumerate(documents):
        path = tmp_path / f"{index}.spdx3.json"
        path.write_text(
            json.dumps(
                {
                    "@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld",
                    "@graph": graph,
                }
            ),
            encoding="utf-8",
        )
        fragments.append(FragmentConfig(path=path.name))
    exporter = Spdx3JsonExporter()
    assert merge_fragments(tmp_path, fragments, exporter) == len(documents)
    return _graph(exporter)


@pytest.mark.parametrize(
    "creators", [["Alice", "Bob"], ["Bob", "Alice"]], ids=["a-b", "b-a"]
)
def test_two_creators_of_one_dataset_are_both_kept(
    tmp_path: Path, creators: list[str]
) -> None:
    graph = _merged(tmp_path, *(_sbom(c) for c in creators))
    (package,) = _of_type(graph, "dataset_DatasetPackage")
    assert sorted(_names(graph, package["originatedBy"])) == ["Alice", "Bob"]


def test_one_creator_in_two_sboms_is_listed_once(tmp_path: Path) -> None:
    graph = _merged(tmp_path, _sbom("Alice"), _sbom("Alice"))
    (package,) = _of_type(graph, "dataset_DatasetPackage")
    assert _names(graph, package["originatedBy"]) == ["Alice"]
    assert len(_of_type(graph, "Agent")) == 1


def test_one_creator_under_another_iri_is_one_agent_listed_once(
    tmp_path: Path,
) -> None:
    other = _sbom("Alice")
    (agent,) = _of_type(other, "Agent")
    (package,) = _of_type(other, "dataset_DatasetPackage")
    iri = "https://example.org/other#Agent-9"
    assert agent["spdxId"] != iri
    agent["spdxId"] = iri
    package["originatedBy"] = [iri]
    graph = _merged(tmp_path, _sbom("Alice"), other)
    (kept,) = _of_type(graph, "Agent")
    (merged,) = _of_type(graph, "dataset_DatasetPackage")
    assert merged["originatedBy"] == [kept["spdxId"]]


@pytest.mark.parametrize("old_first", [True, False], ids=["old-first", "new-first"])
def test_an_older_published_by_stands_beside_originated_by(
    tmp_path: Path, old_first: bool
) -> None:
    """Nothing of an older SBOM is rewritten or lost."""
    new = _sbom("Alice")
    old = _sbom("Bob")
    (package,) = _of_type(old, "dataset_DatasetPackage")
    old.append(
        {
            "type": "Relationship",
            "spdxId": package["spdxId"] + "-published",
            "creationInfo": package["creationInfo"],
            "from": package["spdxId"],
            "to": package.pop("originatedBy"),
            "relationshipType": "publishedBy",
        }
    )
    graph = _merged(tmp_path, *((old, new) if old_first else (new, old)))
    (merged,) = _of_type(graph, "dataset_DatasetPackage")
    assert _names(graph, merged["originatedBy"]) == ["Alice"]
    (published,) = [e for e in graph if e.get("relationshipType") == "publishedBy"]
    assert published["from"] == merged["spdxId"]
    assert _names(graph, published["to"]) == ["Bob"]


@pytest.mark.parametrize("old_first", [True, False], ids=["old-first", "new-first"])
def test_an_older_has_input_stands_beside_descendant_of(
    tmp_path: Path, old_first: bool
) -> None:
    """Both relationships stay, also when the two SBOMs gave them one id."""
    new, old = _sbom("Alice"), _sbom("Alice")
    (package,) = _of_type(new, "dataset_DatasetPackage")
    for graph, kind in ((new, "descendantOf"), (old, "hasInput")):
        graph.append(
            {
                "type": "Relationship",
                "spdxId": package["spdxId"] + "-lineage",
                "creationInfo": package["creationInfo"],
                "from": package["spdxId"],
                "to": [package["spdxId"] + "-source"],
                "relationshipType": kind,
            }
        )
        graph.append({**package, "spdxId": package["spdxId"] + "-source"})
    graph = _merged(tmp_path, *((old, new) if old_first else (new, old)))
    lineage = [e for e in graph if str(e.get("to", "")).endswith("-source']")]
    assert sorted(e["relationshipType"] for e in lineage) == [
        "descendantOf",
        "hasInput",
    ]
