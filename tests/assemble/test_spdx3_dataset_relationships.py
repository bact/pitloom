# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``add_datasets_for_model``'s relationship-type mapping, and an
integration test that dataset-profile conformance is declared correctly
during full document assembly.

See also: test_spdx3_dataset_fields.py -- the sibling covering dataset
package fields.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.dataset import (
    ROLE_TO_RELATIONSHIP_V3_0_1,
    add_datasets_for_model,
)
from pitloom.assemble.spdx3.document import build as build_doc
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.creation import CreationMetadata, Creator
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.document import DocumentModel
from pitloom.core.models import _clear_doc_counters, generate_spdx_id
from pitloom.core.project import ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci, _make_meta


def _make_exporter() -> Spdx3JsonExporter:
    return Spdx3JsonExporter()


# ---------------------------------------------------------------------------
# add_datasets_for_model -- relationship types
# ---------------------------------------------------------------------------


def _add(
    ai_spdx_id: str,
    datasets: list[DatasetReference],
    ci: spdx3.CreationInfo,
    exporter: Spdx3JsonExporter,
) -> None:
    add_datasets_for_model(
        ai_spdx_id,
        datasets,
        ci,
        _DOC_NAME,
        _DOC_UUID,
        exporter,
        ai_model=AiModelMetadata(),
    )


#: Role -> (SPDX 3.0.1 type written, comment expected): finetunedOn and
#: pretrainedOn are training, so trainedOn with the role in the comment;
#: validatedOn and an unknown role are ``other`` with a comment.
_ROLE_CASES = {
    "trainedOn": ("trainedOn", None),
    "testedOn": ("testedOn", None),
    "finetunedOn": ("trainedOn", "dataset_role:finetunedOn"),
    "pretrainedOn": ("trainedOn", "dataset_role:pretrainedOn"),
    "validatedOn": ("other", "validatedOn"),
    "someNewRole": ("other", "someNewRole"),
}


@pytest.mark.parametrize("role", list(_ROLE_CASES))
def test_a_dataset_role_is_written_as_its_spdx_3_0_1_type(role: str) -> None:
    _clear_doc_counters(_DOC_UUID)
    exporter = _make_exporter()
    ai_spdx_id = generate_spdx_id("AIPackage", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID)
    _add(
        ai_spdx_id,
        [DatasetReference(role=role, metadata=_make_meta())],
        _make_ci(),
        exporter,
    )
    graph = json.loads(exporter.to_json())["@graph"]
    (rel,) = [e for e in graph if e.get("type") == "Relationship"]
    rel_type, comment = _ROLE_CASES[role]
    assert rel["relationshipType"].rsplit("/", 1)[-1] == rel_type
    if comment is None:
        assert "comment" not in rel
    else:
        assert comment in rel["comment"]


def test_the_role_table_keys_every_role_for_one_spdx_version() -> None:
    """One table, keyed by role, so a later SPDX version switches a role on
    by a table of its own; validatedOn has no 3.0.1 entry (``other``)."""
    assert set(ROLE_TO_RELATIONSHIP_V3_0_1) == {
        "trainedOn",
        "testedOn",
        "finetunedOn",
        "pretrainedOn",
    }


def test_add_datasets_multiple_datasets() -> None:
    _clear_doc_counters(_DOC_UUID)
    exporter = _make_exporter()
    ci = _make_ci()
    ai_spdx_id = generate_spdx_id("AIPackage", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID)

    datasets = [
        DatasetReference(role="trainedOn", metadata=DatasetMetadata(name="Train")),
        DatasetReference(role="testedOn", metadata=DatasetMetadata(name="Test")),
    ]
    _add(ai_spdx_id, datasets, ci, exporter)

    data = json.loads(exporter.to_json())
    graph = data["@graph"]
    rels = [e for e in graph if e.get("type") == "Relationship"]
    assert len(rels) == 2


def test_add_datasets_empty_list_no_elements() -> None:
    _clear_doc_counters(_DOC_UUID)
    exporter = _make_exporter()
    ci = _make_ci()
    ai_spdx_id = generate_spdx_id("AIPackage", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID)

    _add(ai_spdx_id, [], ci, exporter)

    data = json.loads(exporter.to_json())
    graph = data.get("@graph", [])
    assert all(e.get("type") != "Relationship" for e in graph)


def test_add_datasets_skips_relationships_when_build_relationship_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Both the dataset-creator "publishedBy" Relationship and the
    AI-package -> dataset role Relationship must be skipped -- not added --
    when build_relationship() returns None, rather than crashing."""
    monkeypatch.setattr(
        "pitloom.assemble.spdx3.dataset.build_relationship",
        lambda *args, **kwargs: None,
    )
    _clear_doc_counters(_DOC_UUID)
    exporter = _make_exporter()
    ci = _make_ci()
    ai_spdx_id = generate_spdx_id("AIPackage", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID)

    datasets = [
        DatasetReference(
            role="trainedOn", metadata=_make_meta(creator="Dataset Creators Org")
        )
    ]
    _add(ai_spdx_id, datasets, ci, exporter)

    data = json.loads(exporter.to_json())
    graph = data.get("@graph", [])
    assert all(e.get("type") != "Relationship" for e in graph)
    # The dataset package and its creator Agent are still created --
    # only the relationships linking them are skipped.
    assert any(e.get("type") == "dataset_DatasetPackage" for e in graph)
    assert any(e.get("type") == "Agent" for e in graph)


# ---------------------------------------------------------------------------
# Integration: dataset profile conformance in document assembly
# ---------------------------------------------------------------------------


def test_document_has_dataset_profile_when_model_has_datasets() -> None:
    project = ProjectMetadata(name="myproject", version="1.0")
    creation = CreationMetadata(creators=[Creator(name="Test")])
    model = AiModelMetadata(
        name="MyModel",
        format_info=AiModelFormatInfo(model_format=AiModelFormat.ONNX),
        datasets=[
            DatasetReference(role="trainedOn", metadata=DatasetMetadata(name="Wiki"))
        ],
    )
    doc = DocumentModel(project=project, creation_metadata=creation, ai_models=[model])

    exporter = build_doc(doc)
    data = json.loads(exporter.to_json())
    graph = data["@graph"]
    spdx_doc = next(e for e in graph if e.get("type") == "SpdxDocument")
    conformance = spdx_doc.get("profileConformance", [])
    assert any("dataset" in str(c) for c in conformance)
    assert any("ai" in str(c) for c in conformance)


def test_document_no_dataset_profile_when_no_datasets() -> None:
    project = ProjectMetadata(name="myproject2", version="1.0")
    creation = CreationMetadata(creators=[Creator(name="Test")])
    model = AiModelMetadata(
        name="MyModel",
        format_info=AiModelFormatInfo(model_format=AiModelFormat.ONNX),
    )
    doc = DocumentModel(project=project, creation_metadata=creation, ai_models=[model])

    exporter = build_doc(doc)
    data = json.loads(exporter.to_json())
    graph = data["@graph"]
    spdx_doc = next(e for e in graph if e.get("type") == "SpdxDocument")
    conformance = spdx_doc.get("profileConformance", [])
    assert not any("dataset" in str(c) for c in conformance)


# ---------------------------------------------------------------------------
# add_datasets_for_model -- one dataset, several roles
# ---------------------------------------------------------------------------


def _graph(datasets: list[DatasetReference]) -> list[dict[str, object]]:
    _clear_doc_counters(_DOC_UUID)
    exporter = _make_exporter()
    ai_spdx_id = generate_spdx_id("AIPackage", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID)
    _add(ai_spdx_id, datasets, _make_ci(), exporter)
    graph: list[dict[str, object]] = json.loads(exporter.to_json())["@graph"]
    return graph


def test_same_dataset_in_two_roles_is_one_package_with_two_relationships() -> None:
    meta = DatasetMetadata(name="o/d", creator="Org", license="MIT")
    graph = _graph(
        [
            DatasetReference("trainedOn", meta),
            DatasetReference("testedOn", DatasetMetadata(name="O/D", version="2")),
        ]
    )
    packages = [e for e in graph if e.get("type") == "dataset_DatasetPackage"]
    rels = [e for e in graph if e.get("type") == "Relationship"]
    assert [p["name"] for p in packages] == ["o/d"]
    assert packages[0]["software_packageVersion"] == "2"  # filled from the second
    kinds = [str(r["relationshipType"]) for r in rels]
    assert kinds.count("trainedOn") == 1 and kinds.count("testedOn") == 1
    targets = {
        t
        for r in rels
        if str(r["relationshipType"]) in ("trainedOn", "testedOn")
        for t in r["to"]  # type: ignore[attr-defined]
    }
    assert targets == {packages[0]["spdxId"]}
    assert len([e for e in graph if e.get("type") == "Agent"]) == 1


def test_the_same_role_twice_gives_one_relationship() -> None:
    graph = _graph(
        [
            DatasetReference("trainedOn", DatasetMetadata(name="a")),
            DatasetReference("trainedOn", DatasetMetadata(name="a")),
        ]
    )
    assert len([e for e in graph if e.get("type") == "Relationship"]) == 1


@pytest.mark.parametrize(
    ("by_name", "overridden"),
    [
        pytest.param(None, False, id="none"),
        pytest.param((), False, id="empty"),
        pytest.param(("other",), False, id="no-entry-for-it"),
        pytest.param(("other", "a"), True, id="entry-after-a-miss"),
        pytest.param(("a",), True, id="entry"),
    ],
)
def test_a_dataset_takes_the_creation_info_of_the_run_that_made_it(
    by_name: tuple[str, ...] | None, overridden: bool
) -> None:
    document_ci, run_ci = _make_ci(), _make_ci()
    exporter = _make_exporter()
    add_datasets_for_model(
        "urn:ai",
        [DatasetReference("trainedOn", DatasetMetadata(name="a"))],
        document_ci,
        _DOC_NAME,
        _DOC_UUID,
        exporter,
        ai_model=AiModelMetadata(),
        dataset_creation_info=(
            None if by_name is None else dict.fromkeys(by_name, run_ci)
        ),
    )
    (package,) = [
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.dataset_DatasetPackage)
    ]
    assert package.creationInfo is (run_ci if overridden else document_ci)
