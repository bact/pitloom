# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Branch-coverage tests for pitloom.assemble.spdx3.ai's build_relationship()
"no relationship built" exit paths -- these only fire when build_relationship()
returns None, which can't happen through the normal call sites (from_id is
always a valid, already-minted spdxId), so each case here monkeypatches
build_relationship() directly to force the falsy branch.

See also: tests/assemble/test_assembly_edge_cases.py, which covers
_add_ai_model_file_relationships()'s other branch (an unmapped usage file).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_contained_files import (
    ContainedFile,
    add_contained_files,
)
from pitloom.assemble.spdx3._ai_variants import add_variant_relationships
from pitloom.assemble.spdx3.ai import _add_ai_model_file_relationships, add_ai_models
from pitloom.core.ai_metadata import AiModelFormatInfo, AiModelMetadata
from pitloom.core.model_usage import ModelUsage, UsageAccess
from pitloom.core.model_variant import VariantFile, VariantSet
from pitloom.core.models import generate_spdx_id
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci


def test_add_ai_model_file_relationships_skips_when_build_relationship_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Both the "contains" (model file) and "hasDataFile" (usage file)
    relationships must be skipped -- not added -- when build_relationship()
    returns None."""
    monkeypatch.setattr(
        "pitloom.assemble.spdx3.ai.build_relationship",
        lambda *args, **kwargs: None,
    )
    exporter = Spdx3JsonExporter()
    creation_info = _make_ci()
    meta = AiModelMetadata(
        format_info=AiModelFormatInfo(file_path_relative="model.onnx"),
        usage_files=[ModelUsage("script.py", UsageAccess.READ)],
    )
    _add_ai_model_file_relationships(
        meta,
        "http://spdx.org/spdxdocs/ai-pkg",
        {
            "model.onnx": "http://spdx.org/spdxdocs/file-1",
            "script.py": "http://spdx.org/spdxdocs/file-2",
        },
        creation_info,
        _DOC_NAME,
        _DOC_UUID,
        exporter,
    )
    rels = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert rels == []


def test_add_single_ai_model_skips_contains_relationship_when_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """add_ai_models() (via _add_single_ai_model()) must not add the
    main-package -> AI-package "contains" Relationship when
    build_relationship() returns None."""
    monkeypatch.setattr(
        "pitloom.assemble.spdx3.ai.build_relationship",
        lambda *args, **kwargs: None,
    )
    exporter = Spdx3JsonExporter()
    creation_info = _make_ci()
    main_pkg = spdx3.software_Package(
        spdxId=generate_spdx_id("Package", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID),
        name="main",
        creationInfo=creation_info,
    )
    exporter.add_package(main_pkg)
    model = AiModelMetadata(name="standalone-model")

    add_ai_models(
        [model],
        require_spdx_id(main_pkg),
        {},
        creation_info,
        _DOC_NAME,
        _DOC_UUID,
        exporter,
    )

    rels = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert rels == []


def _relationships(exporter: Spdx3JsonExporter) -> list[spdx3.Relationship]:
    return [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]


def _variant_models() -> tuple[AiModelMetadata, VariantSet]:
    """A primary ``model.onnx`` and the set that says ``model.pt`` is its
    variant (no entry of its own yet)."""
    primary = VariantFile("d/model.onnx", "d/model.onnx", "onnx")
    variant = VariantFile("d/model.pt", "d/model.pt", "pytorch")
    found = VariantSet(primary, (variant,))
    model = AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_path_relative="d/model.onnx", physical_path="d/model.onnx"
        ),
        variant_set=found,
    )
    return model, found


def test_variant_without_a_package_gets_no_has_variant() -> None:
    model, _ = _variant_models()
    exporter = Spdx3JsonExporter()
    add_variant_relationships(
        [model],
        ["http://spdx.org/spdxdocs/ai-pkg"],
        (_make_ci(), _DOC_NAME, _DOC_UUID),
        exporter,
    )
    assert not _relationships(exporter)


def test_variant_relationship_skipped_when_build_relationship_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model, found = _variant_models()
    other = AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_path_relative="d/model.pt", physical_path="d/model.pt"
        ),
        variant_set=found,
    )
    args = (
        [model, other],
        ["http://spdx.org/spdxdocs/p1", "http://spdx.org/spdxdocs/p2"],
        (_make_ci(), _DOC_NAME, _DOC_UUID),
    )
    real = Spdx3JsonExporter()
    add_variant_relationships(*args, real)
    assert len(_relationships(real)) == 1  # the input does draw one
    monkeypatch.setattr(
        "pitloom.assemble.spdx3._ai_variants.build_relationship",
        lambda *_a, **_k: None,
    )
    exporter = Spdx3JsonExporter()
    add_variant_relationships(*args, exporter)
    assert not _relationships(exporter)


@pytest.mark.parametrize("known", [True, False], ids=["has-comment", "unknown-id"])
def test_reused_file_element_keeps_its_comment(known: bool) -> None:
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    element = spdx3.software_File(
        spdxId=generate_spdx_id("File", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID),
        name="d/tok.json",
        creationInfo=ci,
        comment="own comment",
    )
    exporter.add_file(element)
    spdx_id = require_spdx_id(element) if known else "http://spdx.org/spdxdocs/none"
    add_contained_files(
        [ContainedFile("tok.json", comment="new comment")],
        "Tokenizer files",
        AiModelMetadata(format_info=AiModelFormatInfo(file_path_relative="d/m.onnx")),
        "http://spdx.org/spdxdocs/ai-pkg",
        {"d/tok.json": spdx_id},
        (ci, _DOC_NAME, _DOC_UUID),
        exporter,
        mint=False,
    )
    assert element.comment == "own comment"
    assert len(_relationships(exporter)) == 1


def test_contained_files_no_relationship_when_build_relationship_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "pitloom.assemble.spdx3._ai_contained_files.build_relationship",
        lambda *_a, **_k: None,
    )
    exporter = Spdx3JsonExporter()
    ids: dict[str, str] = {}
    add_contained_files(
        [ContainedFile("tok.json", sha256="0" * 64)],
        "Tokenizer files",
        AiModelMetadata(format_info=AiModelFormatInfo(file_path_relative="d/m.onnx")),
        "http://spdx.org/spdxdocs/ai-pkg",
        ids,
        (_make_ci(), _DOC_NAME, _DOC_UUID),
        exporter,
        mint=True,
    )
    assert "d/tok.json" in ids  # the file element is minted ...
    assert not _relationships(exporter)  # ... but no relationship is added
