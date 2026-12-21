# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A relationship stated twice, beyond the two-edge case: a root or another
relationship naming the folded one, a statement made three times, one
restated under its own id, and one build stating a relationship twice.

See also: tests/assemble/test_fragments_relationships.py (the rule on two
statements, every surface) and
:mod:`pitloom.assemble.spdx3._fragments_relationships`.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_relationships import amend_relationships
from pitloom.assemble.spdx3.document import build as build_doc
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.creation import CreationMetadata, Creator
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.document import DocumentModel
from pitloom.core.model_usage import ModelUsage, UsageAccess
from pitloom.core.project import ProjectFile, ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._license_graph import fragment_graph
from tests.assemble.test_fragments_relationships import (
    _BASE,
    _FRAG,
    _KEPT,
    _OTHER,
    _base,
    _coded,
    _edge,
    _merged,
    _relationships,
    _same,
)

pytestmark = pytest.mark.platform

_ON_EDGE = "other"


def _on(spdx_id: str, end: str, **extra: Any) -> dict[str, Any]:
    """A relationship from the model to the relationship *end*."""
    return {
        "type": "Relationship",
        "spdxId": spdx_id,
        "from": f"{_BASE}#model",
        "to": [end],
        "relationshipType": _ON_EDGE,
    } | extra


@pytest.fixture(autouse=True, name="_pinned")
def pinned_fixture(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")


def test_an_envelope_rooting_the_restated_edge_roots_the_one_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    envelope = {
        "type": "SpdxDocument",
        "spdxId": f"{_FRAG}#doc",
        "rootElement": [_OTHER],
    }
    fragment = fragment_graph([_edge(_OTHER, comment="c"), envelope], _FRAG)
    sbom = _same(_merged(tmp_path, _base(_edge(_KEPT)), fragment, monkeypatch))
    (doc,) = [e for e in json.loads(sbom)["@graph"] if e["type"] == "SpdxDocument"]
    assert _OTHER not in doc["rootElement"]
    assert _KEPT in doc["rootElement"]


def test_a_relationship_on_a_folded_one_folds_once_re_pointed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = _base(_edge(_KEPT), _on(f"{_BASE}#Relationship-2", _KEPT, comment="a"))
    fragment = fragment_graph(
        [_edge(_OTHER), _on(f"{_FRAG}#Relationship-8", _OTHER, comment="b")], _FRAG
    )
    got = _relationships(_same(_merged(tmp_path, base, fragment, monkeypatch)))
    assert [(e["spdxId"], e["to"], e.get("comment")) for e in got] == [
        (_KEPT, [f"{_BASE}#base"], None),
        (f"{_BASE}#Relationship-2", [_KEPT], "a; b"),
    ]


def test_a_root_on_a_relationship_folded_twice_names_the_last_one_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    on_kept = f"{_BASE}#Relationship-2"
    first, second = f"{_FRAG}#Relationship-6", f"{_FRAG}#Relationship-7"
    envelope = {"type": "SpdxDocument", "spdxId": f"{_FRAG}#doc"}
    fragment = fragment_graph(
        [
            _edge(_OTHER),
            # One statement now (both on _OTHER), then, once _OTHER is
            # folded, the base's on _KEPT.
            _on(first, _OTHER),
            _on(second, _OTHER),
            envelope | {"rootElement": [second]},
        ],
        _FRAG,
    )
    base = _base(_edge(_KEPT), _on(on_kept, _KEPT))
    sbom = _same(_merged(tmp_path, base, fragment, monkeypatch))
    assert [e["spdxId"] for e in _relationships(sbom)] == [_KEPT, on_kept]
    (doc,) = [e for e in json.loads(sbom)["@graph"] if e["type"] == "SpdxDocument"]
    assert on_kept in doc["rootElement"]


def test_a_list_naming_two_folded_ids_names_the_kept_one_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    on_both = _on(f"{_FRAG}#Relationship-8", _KEPT) | {"to": [_KEPT, _OTHER]}
    fragment = fragment_graph([_edge(_OTHER), on_both], _FRAG)
    got = _relationships(
        _same(_merged(tmp_path, _base(_edge(_KEPT)), fragment, monkeypatch))
    )
    assert [e["to"] for e in got if e["relationshipType"] == _ON_EDGE] == [[_KEPT]]


def test_a_comment_stated_again_is_not_joined_or_said_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    base = _base(_edge(_KEPT, comment="one"))
    fragment = fragment_graph(
        [
            _edge(f"{_FRAG}#Relationship-8", comment="two"),
            _edge(_OTHER, comment="one"),
        ],
        _FRAG,
    )
    with caplog.at_level(logging.INFO):
        outputs = _merged(tmp_path, base, fragment, monkeypatch)
    got = _relationships(_same(outputs))
    assert [(e["spdxId"], e["comment"]) for e in got] == [(_KEPT, "one; two")]
    assert len(_coded(caplog)) == 2  # "two" joined, once per input order


@pytest.mark.parametrize(
    ("extras", "kept", "warned"),
    [
        pytest.param(
            ({"completeness": "noAssertion"}, {"completeness": "complete"}),
            {"completeness": "complete"},
            False,
            id="no-assertion-yields",
        ),
        pytest.param(
            ({"completeness": "complete"}, {"completeness": "noAssertion"}),
            {"completeness": "complete"},
            False,
            id="no-assertion-yields-later",
        ),
        pytest.param(
            ({"completeness": "complete"}, {"completeness": "incomplete"}),
            {"completeness": "complete"},
            True,
            id="two-values",
        ),
        pytest.param(
            ({"comment": "one"}, {"comment": "two"}),
            {"comment": "one; two"},
            False,
            id="comments-joined",
        ),
    ],
)
def test_a_restatement_under_the_same_id_is_one_element(
    extras: tuple[dict[str, Any], dict[str, Any]],
    kept: dict[str, Any],
    warned: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    base_extra, frag_extra = extras
    fragment = fragment_graph([_edge(_KEPT, **frag_extra)], _FRAG)
    base = _base(_edge(_KEPT, **base_extra))
    with caplog.at_level(logging.INFO):
        # The base file first: under one id the earlier file's value is kept.
        outputs = _merged(tmp_path, base, fragment, monkeypatch)
    (edge,) = _relationships(outputs["ab"])
    assert {k: edge[k] for k in kept} == kept
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count("fragment-conflict") == (2 if warned else 0)
    assert "relationship-conflict" not in codes


# One build stating a relationship twice.


def _model(**fields: Any) -> AiModelMetadata:
    return AiModelMetadata(
        name="M",
        format_info=AiModelFormatInfo(
            model_format=AiModelFormat.ONNX, file_path_relative="m.onnx"
        ),
        **fields,
    )


def _build(model: AiModelMetadata) -> Spdx3JsonExporter:
    files = [
        ProjectFile("m.onnx", "m.onnx", digest_sha256="a" * 64),
        ProjectFile("use.py", "use.py", digest_sha256="b" * 64),
    ]
    doc = DocumentModel(
        project=ProjectMetadata(name="fold", version="1.0", files=files),
        creation_metadata=CreationMetadata(creators=[Creator(name="T")]),
        ai_models=[model],
    )
    return build_doc(doc)


@pytest.mark.parametrize(
    ("model", "rel_type", "said"),
    [
        pytest.param(
            _model(
                usage_files=[
                    ModelUsage("use.py", UsageAccess.READ),
                    ModelUsage("use.py", UsageAccess.WRITE),
                ]
            ),
            spdx3.RelationshipType.hasDataFile,
            ("read access", "write access"),
            id="usage-accesses",
        ),
        pytest.param(
            _model(
                datasets=[
                    DatasetReference("auditedOn", DatasetMetadata(name="d")),
                    DatasetReference("curatedOn", DatasetMetadata(name="d")),
                ]
            ),
            spdx3.RelationshipType.other,
            ("auditedOn", "curatedOn"),
            id="dataset-roles",
        ),
    ],
)
def test_one_build_states_a_relationship_once(
    model: AiModelMetadata,
    rel_type: str,
    said: tuple[str, str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        exporter = _build(model)
    objects = exporter.object_set.objects
    (edge,) = [
        o
        for o in objects
        if isinstance(o, spdx3.Relationship) and o.relationshipType == rel_type
    ]
    assert all(text in str(edge.comment) for text in said)
    assert len(_coded(caplog)) == 1
    # The index holds no folded id.
    held = {getattr(o, "spdxId", None) for o in objects}
    assert set(exporter.object_set.obj_by_id) == held - {None}
    # A project build's merge with no fragment then folds nothing more.
    assert amend_relationships(exporter) == {}
