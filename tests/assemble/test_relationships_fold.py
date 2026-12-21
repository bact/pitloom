# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One relationship per edge
(:mod:`pitloom.assemble.spdx3._relationships_fold`): two relationships
differing in a property of the edge are both kept; the other properties
fold into the one of the lowest id, the same in either input order; a
reference to the one dropped follows. On the fold itself, on a build
(``build()``) and on a merge (``merge_fragments()``,
``generate_merged_sbom()``).

See also: :mod:`tests.assemble.test_fragments_unify` (the fold of one
property).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom
from pitloom.assemble.spdx3._relationships_fold import fold_duplicate_relationships
from pitloom.assemble.spdx3.document import build as build_doc
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.config import FragmentConfig
from pitloom.core.creation import CreationMetadata, Creator
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.document import DocumentModel
from pitloom.core.model_usage import ModelUsage, UsageAccess
from pitloom.core.project import ProjectFile, ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter

_NS = "https://example.org/fold"
_CONFLICT = "fragment-conflict"
_SCOPED = "LifecycleScopedRelationship"

#: Two relationships of one (from, type, to), as (fields of A, fields of B,
#: whether they are one edge). A ``type`` key gives the class.
_CASES: dict[str, tuple[dict[str, Any], dict[str, Any], bool]] = {
    "comment": ({"comment": "first"}, {"comment": "second"}, True),
    "description": ({"description": "d1"}, {"description": "d2"}, True),
    "identical": ({}, {}, True),
    "class": ({}, {"type": _SCOPED, "scope": "build"}, False),
    "scope": (
        {"type": _SCOPED, "scope": "runtime"},
        {"type": _SCOPED, "scope": "development"},
        False,
    ),
    "completeness": (
        {"completeness": "complete"},
        {"completeness": "noAssertion"},
        False,
    ),
    "startTime": (
        {"startTime": "2026-01-01T00:00:00Z"},
        {"startTime": "2026-02-01T00:00:00Z"},
        False,
    ),
    "endTime": (
        {"endTime": "2026-01-01T00:00:00Z"},
        {"endTime": "2026-02-01T00:00:00Z"},
        False,
    ),
}
_IDS = list(_CASES)


def _rel(rel_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    node: dict[str, Any] = {
        "type": "Relationship",
        "spdxId": f"{_NS}#{rel_id}",
        "from": f"{_NS}#Pkg-1",
        "to": [f"{_NS}#Pkg-2"],
        "relationshipType": "dependsOn",
        "creationInfo": "_:ci",
    }
    node.update(fields)
    return node


def _fragment(*nodes: dict[str, Any]) -> dict[str, Any]:
    head = [
        {
            "@id": "_:ci",
            "type": "CreationInfo",
            "specVersion": "3.0.1",
            "created": "2026-01-01T00:00:00Z",
            "createdBy": [f"{_NS}#Agent-1"],
        },
        {"type": "Agent", "spdxId": f"{_NS}#Agent-1", "creationInfo": "_:ci"},
        *(
            {"type": "software_Package", "spdxId": f"{_NS}#Pkg-{n}", "name": f"p{n}"}
            | {"creationInfo": "_:ci"}
            for n in (1, 2)
        ),
    ]
    return {
        "@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld",
        "@graph": [*head, *nodes],
    }


def _relationships(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The relationships of *graph*, less their creation info (a blank node
    whose name differs by run), in id order."""
    return sorted(
        (
            {k: v for k, v in node.items() if k != "creationInfo"}
            for node in graph
            if node["type"] in ("Relationship", _SCOPED)
        ),
        key=lambda node: str(node["spdxId"]),
    )


def _codes(caplog: pytest.LogCaptureFixture) -> list[object]:
    return [getattr(r, "pitloom_code", None) for r in caplog.records]


# ---------------------------------------------------------------------------
# The fold
# ---------------------------------------------------------------------------


def _fold(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """*nodes* read, folded and written again: their relationships."""
    object_set = spdx3.SHACLObjectSet()
    spdx3.JSONLDDeserializer().deserialize_data(_fragment(*nodes), object_set)
    exporter = Spdx3JsonExporter()
    for obj in object_set.objects:
        exporter.object_set.add(obj)
    fold_duplicate_relationships(exporter)
    return _relationships(json.loads(exporter.to_json())["@graph"])


@pytest.mark.parametrize("case", _IDS)
def test_one_edge_folds_and_two_edges_stay_in_either_order(
    caplog: pytest.LogCaptureFixture, case: str
) -> None:
    first, second, one_edge = _CASES[case]
    with caplog.at_level(logging.WARNING):
        forward = _fold([_rel("Rel-A", first), _rel("Rel-B", second)])
        said_forward = [r.getMessage() for r in caplog.records]
        caplog.clear()
        # Each id now states the other's fields: which one was first by id
        # must not matter to what the kept one states.
        backward = _fold([_rel("Rel-A", second), _rel("Rel-B", first)])
        said_backward = [r.getMessage() for r in caplog.records]
    assert said_forward == said_backward
    assert len(forward) == (1 if one_edge else 2)
    if one_edge:
        assert forward == backward
        assert forward[0]["spdxId"] == f"{_NS}#Rel-A"
    else:
        # Two edges: each keeps its own fields under its own id.
        assert [r["spdxId"] for r in forward] == [r["spdxId"] for r in backward]
        assert [r.get(k) for r in forward for k in first | second] != [
            r.get(k) for r in backward for k in first | second
        ]


@pytest.mark.parametrize(
    ("case", "comment"),
    [("comment", "first; second"), ("identical", None)],
    ids=["joined", "none"],
)
def test_a_folded_comment_is_each_comment_once(case: str, comment: str | None) -> None:
    first, second, _ = _CASES[case]
    (kept,) = _fold([_rel("Rel-B", first), _rel("Rel-A", second)])
    assert kept.get("comment") == comment


def test_two_descriptions_keep_the_first_in_content_order_with_a_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        (kept,) = _fold(
            [_rel("Rel-A", {"description": "d2"}), _rel("Rel-B", {"description": "d1"})]
        )
    assert kept["description"] == "d1"
    assert _codes(caplog) == [_CONFLICT]
    assert f"ELEMENT={_NS}#Rel-A: description differs" in caplog.records[0].message


def test_a_list_property_is_united() -> None:
    ids = [
        {"type": "ExternalIdentifier", "externalIdentifierType": "other"}
        | {"identifier": name}
        for name in ("x", "y")
    ]
    (kept,) = _fold(
        [
            _rel("Rel-A", {"externalIdentifier": [ids[0]]}),
            _rel("Rel-B", {"externalIdentifier": [ids[1]]}),
        ]
    )
    assert sorted(e["identifier"] for e in kept["externalIdentifier"]) == ["x", "y"]


def test_the_to_set_is_one_edge_in_any_order() -> None:
    rels = [_rel("Rel-A", {}), _rel("Rel-B", {})]
    rels[0]["to"] = [f"{_NS}#Pkg-1", f"{_NS}#Pkg-2"]
    rels[1]["to"] = [f"{_NS}#Pkg-2", f"{_NS}#Pkg-1"]
    assert len(_fold(rels)) == 1


def test_a_reference_to_a_dropped_relationship_follows_the_kept_one() -> None:
    annotation = {
        "type": "Annotation",
        "spdxId": f"{_NS}#Ann-1",
        "annotationType": "other",
        "subject": f"{_NS}#Rel-B",
        "statement": "about B",
        "creationInfo": "_:ci",
    }
    object_set = spdx3.SHACLObjectSet()
    spdx3.JSONLDDeserializer().deserialize_data(
        _fragment(_rel("Rel-A", {}), _rel("Rel-B", {}), annotation), object_set
    )
    exporter = Spdx3JsonExporter()
    for obj in object_set.objects:
        exporter.object_set.add(obj)
    fold_duplicate_relationships(exporter)
    graph = json.loads(exporter.to_json())["@graph"]
    (ann,) = [n for n in graph if n["type"] == "Annotation"]
    assert ann["subject"] == f"{_NS}#Rel-A"
    assert exporter.object_set.find_by_id(f"{_NS}#Rel-B") is None


# ---------------------------------------------------------------------------
# A build
# ---------------------------------------------------------------------------


def _model(**fields: Any) -> AiModelMetadata:
    return AiModelMetadata(
        name="M",
        format_info=AiModelFormatInfo(
            model_format=AiModelFormat.ONNX, file_path_relative="m.onnx"
        ),
        **fields,
    )


def _built(model: AiModelMetadata) -> list[dict[str, Any]]:
    files = [
        ProjectFile("m.onnx", "m.onnx", digest_sha256="a" * 64),
        ProjectFile("use.py", "use.py", digest_sha256="b" * 64),
    ]
    doc = DocumentModel(
        project=ProjectMetadata(name="fold", version="1.0", files=files),
        creation_metadata=CreationMetadata(creators=[Creator(name="T")]),
        ai_models=[model],
    )
    graph: list[dict[str, Any]] = json.loads(build_doc(doc).to_json())["@graph"]
    return graph


def _roles(first: str, second: str) -> AiModelMetadata:
    return _model(
        datasets=[
            DatasetReference(first, DatasetMetadata(name="d")),
            DatasetReference(second, DatasetMetadata(name="d")),
        ]
    )


def _usages(first: UsageAccess, second: UsageAccess) -> AiModelMetadata:
    return _model(
        usage_files=[ModelUsage("use.py", first), ModelUsage("use.py", second)]
    )


@pytest.mark.parametrize(
    ("make", "first", "second", "rel_type", "said"),
    [
        # Roles no SPDX type or mapping names: both stay "other", whatever
        # role a later SPDX version or mapping gives a known one.
        (_roles, "auditedOn", "curatedOn", "other", ("auditedOn", "curatedOn")),
        (
            _usages,
            UsageAccess.READ,
            UsageAccess.WRITE,
            "hasDataFile",
            ("read access", "write access"),
        ),
    ],
    ids=["dataset-roles", "usage-accesses"],
)
def test_a_build_states_one_edge_the_same_in_either_input_order(
    make: Any, first: Any, second: Any, rel_type: str, said: tuple[str, str]
) -> None:
    forward = _built(make(first, second))
    backward = _built(make(second, first))
    edges = [n for n in _relationships(forward) if n["relationshipType"] == rel_type]
    assert len(edges) == 1
    # Both statements are kept, in one comment.
    assert all(text in edges[0]["comment"] for text in said)
    assert _relationships(forward) == _relationships(backward)


# ---------------------------------------------------------------------------
# A merge
# ---------------------------------------------------------------------------


@pytest.mark.platform
@pytest.mark.parametrize("case", _IDS)
def test_loom_merge_gives_one_output_in_either_fragment_order(
    tmp_path: Path, case: str
) -> None:
    first, second, one_edge = _CASES[case]
    outputs = []
    for names in (("1.json", "2.json"), ("2.json", "1.json")):
        directory = tmp_path / names[0]
        directory.mkdir()
        (directory / names[0]).write_bytes(
            json.dumps(_fragment(_rel("Rel-A", first))).encode()
        )
        (directory / names[1]).write_bytes(
            json.dumps(_fragment(_rel("Rel-B", second))).encode()
        )
        graph = json.loads(generate_merged_sbom(directory, pretty=False))["@graph"]
        outputs.append(_relationships(graph))
    assert outputs[0] == outputs[1]
    assert len(outputs[0]) == (1 if one_edge else 2)


@pytest.mark.platform
def test_a_project_fragment_restating_a_base_model_edge_keeps_its_relation(
    tmp_path: Path,
) -> None:
    doc = DocumentModel(
        project=ProjectMetadata(name="fold", version="1.0"),
        creation_metadata=CreationMetadata(creators=[Creator(name="T")]),
        ai_models=[_model(base_models=["org/base"], base_model_relation="finetune")],
    )
    exporter = build_doc(doc)
    (lineage,) = [
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Relationship)
        and o.relationshipType == spdx3.RelationshipType.descendantOf
    ]
    assert lineage.comment == "base_model_relation:finetune"
    restated = _rel("Rel-1", {"relationshipType": "descendantOf"})
    restated["from"] = lineage.from_
    restated["to"] = list(lineage.to)
    (tmp_path / "f.json").write_bytes(json.dumps(_fragment(restated)).encode())
    merge_fragments(tmp_path, [FragmentConfig(path="f.json")], exporter)
    edges = [
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Relationship)
        and o.relationshipType == spdx3.RelationshipType.descendantOf
    ]
    assert [e.comment for e in edges] == ["base_model_relation:finetune"]
