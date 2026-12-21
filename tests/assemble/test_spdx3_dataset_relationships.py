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
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import cast

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.dataset import add_datasets_for_model
from pitloom.assemble.spdx3.document import build as build_doc
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.creation import CreationMetadata, Creator
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.document import DocumentModel
from pitloom.core.models import _clear_doc_counters, generate_spdx_id
from pitloom.core.project import ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._spdx3_validate import assert_spdx3_valid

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


def test_add_datasets_multiple_datasets() -> None:
    _clear_doc_counters(_DOC_UUID)
    exporter = _make_exporter()
    ci = _make_ci()
    ai_spdx_id = generate_spdx_id("AIPackage", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID)

    datasets = [
        DatasetReference(
            relationship_type="trainedOn", metadata=DatasetMetadata(name="Train")
        ),
        DatasetReference(
            relationship_type="testedOn", metadata=DatasetMetadata(name="Test")
        ),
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
            relationship_type="trainedOn",
            metadata=_make_meta(creator="Dataset Creators Org"),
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
            DatasetReference(
                relationship_type="trainedOn", metadata=DatasetMetadata(name="Wiki")
            )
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


# ---------------------------------------------------------------------------
# add_datasets_for_model -- a role to its SPDX 3.0.1 type
# ---------------------------------------------------------------------------

_NO_TYPE = ": SPDX 3.0.1 has no such type"


def _nearest(role: str, rel_type: str) -> str:
    return f"{role}{_NO_TYPE}; {rel_type} is the nearest true one"


_NEAREST_TRAINED = "trainedOn is the nearest true one"

_ROLE_CASES = [
    ("trainedOn", "trainedOn", None),
    ("testedOn", "testedOn", None),
    ("finetunedOn", "trainedOn", _nearest("finetunedOn", "trainedOn")),
    ("pretrainedOn", "trainedOn", _nearest("pretrainedOn", "trainedOn")),
    ("validatedOn", "testedOn", _nearest("validatedOn", "testedOn")),
    ("someNewRole", "other", f"someNewRole{_NO_TYPE}"),
    ("odd\nrole 'x'", "other", f"odd\nrole 'x'{_NO_TYPE}"),
]


@pytest.mark.parametrize(
    ("role", "rel_type", "comment"),
    _ROLE_CASES,
    ids=["trained", "tested", "finetuned", "pretrained", "validated", "other", "odd"],
)
def test_role_maps_to_nearest_true_type_with_a_comment_naming_it(
    role: str, rel_type: str, comment: str | None
) -> None:
    reference = DatasetReference(role, _make_meta())
    rels = [e for e in _graph([reference]) if e.get("type") == "Relationship"]
    assert [str(r["relationshipType"]) for r in rels] == [rel_type]
    written = rels[0].get("comment")
    assert written == comment
    if written is not None:
        # A tool prefix-matches the role: the comment's leading word is it.
        assert str(written).split(": ", 1)[0] == role
    assert reference.relationship_type == role  # the precise role is kept


def test_document_with_every_role_is_valid_spdx3(tmp_path: Path) -> None:
    model = AiModelMetadata(
        name="MyModel",
        format_info=AiModelFormatInfo(model_format=AiModelFormat.ONNX),
        datasets=[
            DatasetReference(role, DatasetMetadata(name=f"d{n}"))
            for n, (role, _, _) in enumerate(_ROLE_CASES)
        ],
    )
    doc = DocumentModel(
        project=ProjectMetadata(name="roles", version="1.0"),
        creation_metadata=CreationMetadata(creators=[Creator(name="Test")]),
        ai_models=[model],
    )
    out = tmp_path / "roles.spdx3.json"
    out.write_text(build_doc(doc).to_json(), encoding="utf-8")
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    kinds = sorted(
        str(e["relationshipType"])
        for e in graph
        if e.get("type") == "Relationship"
        and str(e["relationshipType"]) in ("trainedOn", "testedOn", "other")
    )
    assert kinds == sorted(rel_type for _, rel_type, _ in _ROLE_CASES)
    assert_spdx3_valid(out)


# ---------------------------------------------------------------------------
# Several roles, and a blank one
# ---------------------------------------------------------------------------

_BOTH = "finetunedOn, pretrainedOn: SPDX 3.0.1 has no such types; "


def _dataset_edges(exporter: Spdx3JsonExporter) -> list[dict[str, object]]:
    """The model-to-dataset relationships of *exporter*'s document."""
    graph = json.loads(exporter.to_json())["@graph"]
    dataset_id = next(
        e["spdxId"] for e in graph if e.get("type") == "dataset_DatasetPackage"
    )
    return [
        {k: e[k] for k in ("spdxId", "relationshipType", "comment") if k in e}
        for e in graph
        if e.get("type") == "Relationship"
        and e["to"] == [dataset_id]
        and e["relationshipType"] != "publishedBy"
    ]


def _document(roles: Sequence[object]) -> list[dict[str, object]]:
    """The model-to-dataset relationships, ``(type, comment)``, of a whole
    document whose model has one dataset in each of *roles*, after the
    merge every directory build runs. That merge drops a repeated edge, so
    the edges before it must be as many: it hides none."""
    model = AiModelMetadata(
        name="MyModel",
        format_info=AiModelFormatInfo(model_format=AiModelFormat.ONNX),
        # A role that is not text is a caller's mistake the build survives.
        datasets=[
            DatasetReference(cast(str, role), DatasetMetadata(name="d"))
            for role in roles
        ],
    )
    exporter = build_doc(
        DocumentModel(
            project=ProjectMetadata(name="roles", version="1.0"),
            creation_metadata=CreationMetadata(creators=[Creator(name="Test")]),
            ai_models=[model],
        )
    )
    built = len(_dataset_edges(exporter))
    merge_fragments(Path("."), [], exporter)
    edges = _dataset_edges(exporter)
    assert len(edges) == built
    return edges


@pytest.mark.parametrize(
    ("roles", "wanted"),
    [
        (
            ["trainedOn", "finetunedOn"],
            [("trainedOn", _nearest("finetunedOn", "trainedOn"))],
        ),
        (["finetunedOn", "pretrainedOn"], [("trainedOn", _BOTH + _NEAREST_TRAINED)]),
        (
            ["validatedOn", "pretrainedOn", "testedOn"],
            [
                ("trainedOn", _nearest("pretrainedOn", "trainedOn")),
                ("testedOn", _nearest("validatedOn", "testedOn")),
            ],
        ),
        (["b", "a"], [("other", "a, b: SPDX 3.0.1 has no such types")]),
    ],
    ids=["exact-and-approximate", "two-approximate", "two-types", "two-unknown"],
)
def test_roles_on_one_type_give_one_edge_whatever_their_order(
    roles: list[str], wanted: list[tuple[str, str]]
) -> None:
    forward = _document(roles)
    backward = _document(roles[::-1])
    assert roles != roles[::-1]
    assert forward == backward  # ids, types and comments alike
    assert [(r["relationshipType"], r.get("comment")) for r in forward] == wanted


@pytest.mark.parametrize(
    "blanks",
    [[""], ["  \t"], ["", " "]],
    ids=["empty", "white-space", "twice"],
)
def test_a_blank_role_is_other_and_said_once(
    blanks: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        rels = _document(blanks)
    assert [(r["relationshipType"], r.get("comment")) for r in rels] == [
        ("other", "no role stated")
    ]
    said = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert [getattr(r, "pitloom_code", None) for r in said] == ["dataset-field-invalid"]
    assert "FIELD=relationship_type: blank, names no role" in said[0].getMessage()


def test_a_blank_role_beside_an_unknown_one_names_only_the_unknown() -> None:
    rels = _document(["", "someNewRole"])
    assert [(r["relationshipType"], r.get("comment")) for r in rels] == [
        ("other", f"someNewRole{_NO_TYPE}")
    ]


@pytest.mark.parametrize(
    ("roles", "type_name"),
    [
        ([None], "NoneType"),
        ([3, "trainedOn"], "int"),
        ([None, 3, "trainedOn"], "NoneType"),
    ],
    ids=["none", "int", "two"],
)
def test_a_role_that_is_not_text_is_other_and_said(
    roles: list[object], type_name: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        rels = _document(roles)
    assert [(r["relationshipType"], r.get("comment")) for r in rels][-1] == (
        "other",
        "no role stated",
    )
    said = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert [getattr(r, "pitloom_code", None) for r in said] == ["dataset-field-invalid"]
    message = said[0].getMessage()
    assert (
        f"FIELD=relationship_type: a value of type {type_name}, not text, "
        "names no role; written as other"
    ) in message
