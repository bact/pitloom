# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One build stating a relationship twice: every builder ends with
:func:`~pitloom.assemble.spdx3._document_finish.finish_built_document`,
which folds it by the rule a fragment merge applies and says so without
the ``Merge:`` prefix.

What still states one twice in one build (a library caller's model listing
one member file under two roles, or using one file with two accesses; an
environment naming one requirement twice) is tested on the builders it
reaches; ``build_enrichment_fragment()`` has no such input, so it is spied.

See also: :mod:`pitloom.assemble.spdx3._document_finish` and
tests/assemble/test_fragments_relationships.py (the rule in a merge).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import (
    _document_deployed,
    _document_enrichment,
    _document_model,
    document,
)
from pitloom.assemble.spdx3._document_deployed import build_deployed
from pitloom.assemble.spdx3._document_enrichment import build_enrichment_fragment
from pitloom.assemble.spdx3._document_finish import finish_built_document
from pitloom.assemble.spdx3._document_model import (
    build_model,
)
from pitloom.assemble.spdx3._fragments_relationships import amend_relationships
from pitloom.assemble.spdx3.document import build as build_doc
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.creation import CreationMetadata, Creator
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.document import DocumentModel
from pitloom.core.model_member import COMPANION_ROLE, WEIGHTS_ROLE, MemberFile
from pitloom.core.model_usage import ModelUsage, UsageAccess
from pitloom.core.project import ProjectFile, ProjectMetadata
from pitloom.enrich.base import EnrichedField, EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests.assemble.embed_surfaces_shared import run_cli
from tests.assemble.test_fragments_relationships import _coded

pytestmark = pytest.mark.platform

_CREATED = CreationMetadata(creators=[Creator(name="T")])
#: One dataset named with two roles SPDX 3.0.1 has no type for: one
#: ``other`` (one edge per SPDX type), so nothing to fold.
_ROLES = ("auditedOn", "curatedOn")
#: One member file listed under two roles: two ``contains`` to one file.
_MEMBER_ROLES = (WEIGHTS_ROLE, COMPANION_ROLE)


@pytest.fixture(autouse=True, name="_pinned")
def pinned_fixture(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")


def _model(**fields: Any) -> AiModelMetadata:
    return AiModelMetadata(
        name="M",
        format_info=AiModelFormatInfo(
            model_format=AiModelFormat.ONNX, file_path_relative="m.onnx"
        ),
        **fields,
    )


def _two_roles() -> AiModelMetadata:
    return _model(
        datasets=[DatasetReference(role, DatasetMetadata(name="d")) for role in _ROLES]
    )


def _project(model: AiModelMetadata) -> Spdx3JsonExporter:
    files = [
        ProjectFile("m.onnx", "m.onnx", digest_sha256="a" * 64),
        ProjectFile("use.py", "use.py", digest_sha256="b" * 64),
        ProjectFile("a.bin", "a.bin", digest_sha256="c" * 64),
    ]
    doc = DocumentModel(
        project=ProjectMetadata(name="fold", version="1.0", files=files),
        creation_metadata=_CREATED,
        ai_models=[model],
    )
    return build_doc(doc, offline=True)


def _enrichment(model: AiModelMetadata) -> Spdx3JsonExporter:
    found = EnrichedField("datasets:d", None, "d", "detected", "Source: README")
    result = EnrichmentResult(source_name="readme", fields=[found])
    return build_enrichment_fragment(model, [result], _CREATED)


_BUILDERS: dict[str, Callable[[AiModelMetadata], Spdx3JsonExporter]] = {
    "project": _project,
    "model": lambda model: build_model(model, _CREATED),
    "enrichment": _enrichment,
}


def _edges(exporter: Spdx3JsonExporter, rel_type: str) -> list[spdx3.Relationship]:
    return [
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Relationship) and o.relationshipType == rel_type
    ]


def _folded_once(
    exporter: Spdx3JsonExporter,
    edges: list[spdx3.Relationship],
    caplog: pytest.LogCaptureFixture,
) -> spdx3.Relationship:
    """The one edge of *edges* (of *exporter*), once its build said the fold
    once, as a build (no ``Merge:``), and left nothing to fold."""
    (edge,) = edges
    (line,) = _coded(caplog)
    assert line.startswith(f"ELEMENT={edge.spdxId}: relationship also stated as ")
    objects = exporter.object_set.objects
    held = {getattr(o, "spdxId", None) for o in objects}
    assert set(exporter.object_set.obj_by_id) == held - {None}
    assert amend_relationships(exporter, merge=False) == {}
    return edge


def _one_file_two_roles() -> AiModelMetadata:
    return _model(
        member_files=[
            MemberFile("a.bin", role, sha256="c" * 64) for role in _MEMBER_ROLES
        ]
    )


@pytest.mark.parametrize("builder", ["project", "model"])
def test_a_builder_folds_a_member_file_listed_under_two_roles(
    builder: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        exporter = _BUILDERS[builder](_one_file_two_roles())
    # The model's own; a project's other ``contains`` have no comment.
    edges = [e for e in _edges(exporter, spdx3.RelationshipType.contains) if e.comment]
    edge = _folded_once(exporter, edges, caplog)
    assert str(edge.comment).count("; ") == 1  # both roles' comments


@pytest.mark.parametrize("builder", sorted(_BUILDERS))
def test_a_dataset_named_with_two_roles_is_one_edge_with_nothing_to_fold(
    builder: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        exporter = _BUILDERS[builder](_two_roles())
    (edge,) = _edges(exporter, spdx3.RelationshipType.other)
    assert all(role in str(edge.comment) for role in _ROLES)
    assert not _coded(caplog)


def _deployed(_model_unused: AiModelMetadata) -> Spdx3JsonExporter:
    doc = DocumentModel(
        project=ProjectMetadata(name="env", version="0"), creation_metadata=_CREATED
    )
    return build_deployed(doc, _TREE, offline=True)


@pytest.mark.parametrize(
    ("module", "builder"),
    [
        (document, "project"),
        (_document_model, "model"),
        (_document_enrichment, "enrichment"),
        (_document_deployed, "env"),
    ],
    ids=["project", "model", "enrichment", "env"],
)
def test_every_builder_ends_with_the_shared_finish(
    module: Any, builder: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    spy = mock.create_autospec(finish_built_document, side_effect=finish_built_document)
    monkeypatch.setattr(module, "finish_built_document", spy)
    build = {**_BUILDERS, "env": _deployed}[builder]
    exporter = build(_two_roles())
    spy.assert_called_once_with(exporter)


def test_finish_folds_a_hand_built_document_as_a_build(
    caplog: pytest.LogCaptureFixture,
) -> None:
    doc = "https://example.org/doc#"
    exporter = Spdx3JsonExporter()
    for n, comment in ((10, "y"), (9, "x")):
        exporter.add_relationship(
            spdx3.Relationship(
                spdxId=f"{doc}Relationship-{n}",
                relationshipType=spdx3.RelationshipType.contains,
                comment=comment,
                from_=f"{doc}a",
                to=[f"{doc}b"],
            )
        )
    with caplog.at_level(logging.INFO):
        assert finish_built_document(exporter) is exporter
    (edge,) = _edges(exporter, spdx3.RelationshipType.contains)
    assert (edge.spdxId, edge.comment) == (f"{doc}Relationship-9", "x; y")
    (line,) = _coded(caplog)
    assert line.startswith(f"ELEMENT={doc}Relationship-9: relationship also ")
    assert "Merge:" not in line


def test_a_library_document_using_a_file_twice_states_it_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    usages = [
        ModelUsage("use.py", UsageAccess.READ),
        ModelUsage("use.py", UsageAccess.WRITE),
    ]
    with caplog.at_level(logging.INFO):
        exporter = _project(_model(usage_files=usages))
    edges = _edges(exporter, spdx3.RelationshipType.hasDataFile)
    edge = _folded_once(exporter, edges, caplog)
    assert all(text in str(edge.comment) for text in ("read access", "write access"))


#: pipdeptree naming one requirement twice (two markers, two extras).
_TREE: list[dict[str, Any]] = [
    {
        "package": {"key": "a", "package_name": "a", "installed_version": "1"},
        "dependencies": [{"key": "b"}, {"key": "b"}],
    },
    {"package": {"key": "b", "package_name": "b", "installed_version": "1"}},
]


def _env_lib(_tmp: Path, _mp: pytest.MonkeyPatch) -> dict[str, Any]:
    return dict(json.loads(_deployed(_model()).to_json()))


def _env_cli(tmp: Path, mp: pytest.MonkeyPatch) -> dict[str, Any]:
    metadata = ProjectMetadata(name="deployed-environment", version="0")
    mp.setattr(
        "pitloom.assemble._generators_env.read_environment",
        lambda: (metadata, _TREE),
    )
    out = tmp / "env.spdx3.json"
    run_cli(["env", "--offline", "-o", str(out)], mp)
    return dict(json.loads(out.read_text(encoding="utf-8")))


@pytest.mark.parametrize("surface", [_env_lib, _env_cli], ids=["lib", "cli"])
def test_an_environment_naming_a_requirement_twice_depends_on_it_once(
    surface: Callable[[Path, pytest.MonkeyPatch], dict[str, Any]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        graph = surface(tmp_path, monkeypatch)["@graph"]
    names = {e.get("spdxId"): e.get("name") for e in graph}
    edges = [
        (names[e["from"]], [names[t] for t in e["to"]])
        for e in graph
        if e.get("relationshipType") == "dependsOn" and names.get(e["from"]) == "a"
    ]
    assert edges == [("a", ["b"])]
    assert not _coded(caplog)  # one edge restated as it was: nothing to say
