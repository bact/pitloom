# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.assemble.spdx3._ai_base_model: a model's base model
package and the ``descendantOf`` relationship to it.

See also: :mod:`tests.assemble.test_assemble_ai` (the package itself).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from typing import cast

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model import _add_base_model_lineage
from pitloom.assemble.spdx3._ai_package import _build_ai_package, _LineageContext
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.models import generate_spdx_id
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci


def test_add_base_model_lineage_no_base_model_is_noop() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(name="standalone")
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    _add_base_model_lineage(pkg, model, ctx)
    assert len(exporter.object_set.objects) == 1


def test_add_base_model_lineage_creates_stub_package() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(name="finetuned-model", base_model="org/base-model")
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    _add_base_model_lineage(pkg, model, ctx)

    relationships = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert relationships[0].comment is None

    base_packages = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage) and obj.name == "org/base-model"
    ]
    assert len(base_packages) == 1
    base_ref = base_packages[0].externalRef[0]
    assert isinstance(base_ref, spdx3.ExternalRef)
    assert base_ref.locator == ["https://huggingface.co/org/base-model"]
    assert len(relationships) == 1
    assert relationships[0].relationshipType == spdx3.RelationshipType.descendantOf


def test_add_base_model_lineage_reuses_existing_package() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()

    existing_base = spdx3.ai_AIPackage(
        spdxId=generate_spdx_id(
            "AIPackage-base-model", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID
        ),
        name="org/base-model",
        creationInfo=ci,
    )
    exporter.add_package(existing_base)

    model = AiModelMetadata(name="finetuned-model", base_model="org/base-model")
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    _add_base_model_lineage(pkg, model, ctx)

    base_packages = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage) and obj.name == "org/base-model"
    ]
    assert len(base_packages) == 1
    relationships = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert relationships[0].to == [require_spdx_id(existing_base)]


def test_add_base_model_lineage_caches_across_calls() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )

    model_a = AiModelMetadata(name="model-a", base_model="org/shared-base")
    pkg_a = _build_ai_package(model_a, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg_a)
    _add_base_model_lineage(pkg_a, model_a, ctx)

    model_b = AiModelMetadata(name="model-b", base_model="org/shared-base")
    pkg_b = _build_ai_package(model_b, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg_b)
    _add_base_model_lineage(pkg_b, model_b, ctx)

    base_packages = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage) and obj.name == "org/shared-base"
    ]
    assert len(base_packages) == 1


def test_add_base_model_lineage_relation_comment() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(
        name="quantized-model",
        base_model="org/base-model",
        base_model_relation="quantized",
    )
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    _add_base_model_lineage(pkg, model, ctx)

    relationships = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert relationships[0].comment == "base_model_relation:quantized"


def test_add_base_model_lineage_no_relationship_when_build_relationship_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If build_relationship() ever returns None (e.g. from_id somehow
    unset), _add_base_model_lineage() must not add a Relationship element
    -- covers the "skip, no relationship built" exit branch."""
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(name="finetuned-model", base_model="org/base-model")
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    monkeypatch.setattr(
        "pitloom.assemble.spdx3._ai_base_model.build_relationship",
        lambda *args, **kwargs: None,
    )
    _add_base_model_lineage(pkg, model, ctx)

    relationships = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert relationships == []


_HUB = "https://huggingface.co"
_A, _B = "org-a/llama", "org-b/llama"


@pytest.mark.parametrize(
    ("models", "bases", "stubs"),
    [
        # Two owners' base models share a last segment, and a third model's name.
        (
            [("llama", None), ("tune-a", _A), ("tune-b", _B)],
            {"tune-a": _A, "tune-b": _B},
            {_A: f"{_HUB}/{_A}", _B: f"{_HUB}/{_B}"},
        ),
        (
            [("tune-b", _B), ("tune-a", _A), ("llama", None)],
            {"tune-a": _A, "tune-b": _B},
            {_A: f"{_HUB}/{_A}", _B: f"{_HUB}/{_B}"},
        ),
        ([("llama", _A)], {"llama": _A}, {_A: f"{_HUB}/{_A}"}),
        # Its own base is no link and no twin stub; a later model finds it.
        ([(_A, _A), ("a", f" {_HUB}/{_A} ")], {"a": _A}, {}),
        ([(_A, f"HTTPS://hf.co/{_A}/")], {}, {}),
        ([("gpt2", f"{_HUB}/gpt2")], {}, {}),
        ([(_A, None), ("tune", _A)], {"tune": _A}, {}),  # the model in the document
        (
            [("a", f"{_HUB}/{_A}"), ("b", f"{_HUB}/{_B}")],
            {"a": _A, "b": _B},
            {_A: f"{_HUB}/{_A}", _B: f"{_HUB}/{_B}"},
        ),
        # A URL and the id of one model meet in one stub, whichever is first.
        ([("a", f"{_HUB}/{_B}"), ("b", _B)], {"a": _B, "b": _B}, {_B: f"{_HUB}/{_B}"}),
        (
            [("a", _A), ("b", f"http://hf.co/{_A}/")],
            {"a": _A, "b": _A},
            {_A: f"{_HUB}/{_A}"},
        ),
        # The locator is the canonical URL, whichever spelling comes first.
        ([("a", f"{_HUB}/{_A}/tree/main")], {"a": _A}, {_A: f"{_HUB}/{_A}"}),
        (
            [("a", f"http://www.hf.co/{_B}/"), ("b", _B)],
            {"a": _B, "b": _B},
            {_B: f"{_HUB}/{_B}"},
        ),
        (
            [("a", f"{_HUB}/gpt2"), ("b", "gpt2"), ("c", "http://HF.co/gpt2/?x#y")],
            {"a": "gpt2", "b": "gpt2", "c": "gpt2"},
            {"gpt2": f"{_HUB}/gpt2"},
        ),
        # A Space or dataset area, or a site page, is no one-part model id.
        (
            [
                ("a", f"{_HUB}/spaces"),
                ("b", f"{_HUB}/datasets/"),
                ("c", f"{_HUB}/Docs"),
            ],
            {"a": f"{_HUB}/spaces", "b": f"{_HUB}/datasets", "c": f"{_HUB}/Docs"},
            {f"{_HUB}/{p}": f"{_HUB}/{p}" for p in ("spaces", "datasets", "Docs")},
        ),
        (
            [("a", f" HTTPS://huggingface.co/{_A}\n"), ("b", f"\t{_A} ")],
            {"a": _A, "b": _A},
            {_A: f"{_HUB}/{_A}"},
        ),
        (
            [
                ("a", "https://example.org/m/llama/"),
                ("b", "https://example.org/n/llama"),
            ],
            {"a": "https://example.org/m/llama", "b": "https://example.org/n/llama"},
            {
                "https://example.org/m/llama": "https://example.org/m/llama",
                "https://example.org/n/llama": "https://example.org/n/llama",
            },
        ),
    ],
    ids=[
        "owners",
        "owners-reversed",
        "own-name",
        "own-id",
        "own-url",
        "own-one-part-url",
        "in-document",
        "url-owners",
        "url-then-id",
        "id-then-url",
        "url-page",
        "url-first-spelling",
        "url-one-part",
        "url-hub-area",
        "url-case-and-space",
        "url-other",
    ],
)
def test_base_model_is_found_by_its_whole_id(
    models: list[tuple[str, str | None]],
    bases: dict[str, str],
    stubs: dict[str, str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A base model is the package of its whole repository id (a Hub URL
    names that id; another URL names itself), or a stub of that name with
    its canonical URL for its locator; never the model itself."""
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    built = {}
    caplog.set_level(logging.INFO, logger="pitloom")
    for name, base in models:
        model = AiModelMetadata(name=name, base_model=base)
        built[name] = pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
        exporter.add_package(pkg)
        _add_base_model_lineage(pkg, model, ctx)
    objects = list(exporter.object_set.objects)
    by_id = {
        require_spdx_id(obj): obj
        for obj in objects
        if isinstance(obj, spdx3.ai_AIPackage)
    }
    links = {
        str(by_id[str(obj.from_)].name): [by_id[str(to)] for to in obj.to]
        for obj in objects
        if isinstance(obj, spdx3.Relationship)
    }
    assert all(built[name] not in to for name, to in links.items())
    assert {name: to[0].name for name, to in links.items()} == bases
    made = [pkg for pkg in by_id.values() if pkg not in built.values()]
    refs = {str(pkg.name): cast(spdx3.ExternalRef, pkg.externalRef[0]) for pkg in made}
    assert {name: ref.locator[0] for name, ref in refs.items()} == stubs
    assert len(by_id) == len(models) + len(stubs)  # no shared name or spdxId
    assert [r.getMessage() for r in caplog.records] == [
        f"FORMAT=unknown FILE={name}: base model is the model itself; "
        "no descendantOf relationship"
        for name, base in models
        if base and name not in links
    ]
    assert all(
        (r.levelname, getattr(r, "pitloom_code", None))
        == ("WARNING", "model-field-invalid/own-base")
        for r in caplog.records
    )
