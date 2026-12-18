# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Several base models of one model: one ``descendantOf`` per base model
package, in stated order, each with the model's relation; two spellings of
one model are one package and one relationship; a self-named base is no
link, said once; a fragment draws only the base models its run added.

See also: :mod:`tests.assemble.test_ai_base_model` (one base model) and
:mod:`tests.core.test_base_models` (what a source states).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from collections.abc import Collection

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3._ai_base_model import base_model_lineage_from
from pitloom.assemble.spdx3._ai_package import _build_ai_package, _LineageContext
from pitloom.assemble.spdx3._ai_weight_match import fragment_lineage
from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.hub_repo_id import hub_repo_key
from pitloom.enrich.base import EnrichedField, EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from tests._author_routes import CREATED
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

_HUB = "https://huggingface.co"


def _lineage(
    model: AiModelMetadata, only: Collection[str] | None = None
) -> tuple[list[tuple[str, str | None]], Spdx3JsonExporter]:
    """The ``descendantOf`` of *model*: each target's name and comment."""
    ci, exporter = _make_ci(), Spdx3JsonExporter()
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    pkg_id = require_spdx_id(pkg)
    base_model_lineage_from(pkg_id, hub_repo_key(str(pkg.name)), model, ctx, only)
    return _edges(exporter, pkg_id), exporter


def _edges(exporter: Spdx3JsonExporter, from_id: str) -> list[tuple[str, str | None]]:
    names = {
        require_spdx_id(o): str(o.name)
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.ai_AIPackage)
    }
    rels = [
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Relationship) and o.from_ == from_id
    ]
    assert len({require_spdx_id(r) for r in rels}) == len(rels)
    rels.sort(key=lambda r: _number(require_spdx_id(r)))
    return [(names[str(r.to[0])], r.comment) for r in rels]


def _number(spdx_id: str) -> int:
    """The number of an spdxId (``...#Relationship-lineage-2``): the order
    the relationships were made in."""
    return int(spdx_id.rsplit("-", 1)[1])


def _stubs(exporter: Spdx3JsonExporter) -> list[str]:
    return sorted(
        str(o.name)
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.ai_AIPackage) and o.name != "m"
    )


@pytest.mark.parametrize(
    ("bases", "relation", "edges"),
    [
        (None, None, []),
        ([], "finetune", []),
        (["  ", ""], None, []),
        (["org/a"], "merge", [("org/a", "base_model_relation:merge")]),
        (["org/b", "org/a"], None, [("org/b", None), ("org/a", None)]),
        (
            ["org/a", "Plain", f"{_HUB}/org/c"],
            "merge",
            [
                ("org/a", "base_model_relation:merge"),
                ("Plain", "base_model_relation:merge"),
                ("org/c", "base_model_relation:merge"),
            ],
        ),
    ],
    ids=["absent", "stated-none", "blank", "one", "two-in-order", "three"],
)
def test_one_relationship_per_base_model_in_stated_order(
    bases: list[str] | None, relation: str | None, edges: list[tuple[str, str | None]]
) -> None:
    model = AiModelMetadata(name="m", base_models=bases, base_model_relation=relation)
    found, exporter = _lineage(model)
    assert found == edges
    assert _stubs(exporter) == sorted(name for name, _ in edges)


@pytest.mark.parametrize(
    "bases",
    [
        ["org/base", f"{_HUB}/Org/Base"],
        ["Org/Base", "org/base"],
        [f"{_HUB}/org/base/", "org/base"],
    ],
    ids=["id-then-url", "letter-case", "url-then-id"],
)
def test_two_spellings_of_one_model_are_one_package_and_one_relationship(
    bases: list[str],
) -> None:
    found, exporter = _lineage(AiModelMetadata(name="m", base_models=bases))
    assert len(found) == 1 and len(_stubs(exporter)) == 1


def test_a_self_named_base_is_no_link_and_said_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    model = AiModelMetadata(name="m", base_models=["m", "org/a", "M", "org/b"])
    found, _ = _lineage(model)
    assert found == [("org/a", None), ("org/b", None)]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes == ["model-field-invalid/own-base"]


@pytest.mark.parametrize(
    ("only", "edges"),
    [
        (set(), []),
        ({"org/b"}, [("org/b", None)]),
        ({"org/a", "org/c"}, [("org/a", None), ("org/c", None)]),
    ],
    ids=["none", "one", "two"],
)
def test_only_the_base_models_named_are_drawn(
    only: set[str], edges: list[tuple[str, str | None]]
) -> None:
    model = AiModelMetadata(name="m", base_models=["org/a", "org/b", "org/c"])
    assert _lineage(model, only)[0] == edges


def test_a_fragment_draws_the_base_models_its_run_added() -> None:
    """The file's own base model is the base document's edge; the card's
    is the fragment's."""
    model = AiModelMetadata(name="m", base_models=["org/header", "org/card"])
    added = EnrichedField("base_models:org/card", None, "org/card", "declared", "x")
    other = EnrichedField("base_model_match:org/x", None, "org/x", "detected", "x")
    ci, exporter = _make_ci(), Spdx3JsonExporter()
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    results = [EnrichmentResult("readme", [added, other])]
    fragment_lineage(model, results, "urn:m", ctx, StatementEscapes())
    assert _edges(exporter, "urn:m") == [("org/card", None)]


def test_a_fragment_with_no_base_model_added_draws_none() -> None:
    model = AiModelMetadata(name="m", base_models=["org/header"])
    ci, exporter = _make_ci(), Spdx3JsonExporter()
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    fragment_lineage(model, [], "urn:m", ctx, StatementEscapes())
    assert not _edges(exporter, "urn:m")


def test_a_hub_card_that_lists_several_base_models_links_each(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    card = {"base_model": ["org/a", 5, "Acme/Model", "org/b", "ORG/A"]}
    with _patch_hf_calls(card_data=card):
        sbom = generate_model_sbom("acme/model", creation_metadata=CREATED)
    graph = json.loads(sbom)["@graph"]
    names = {e.get("spdxId"): e.get("name") for e in graph}
    lineage = [e for e in graph if e.get("relationshipType") == "descendantOf"]
    lineage.sort(key=lambda e: _number(e["spdxId"]))
    assert [names[e["to"][0]] for e in lineage] == ["org/a", "org/b"]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count("model-field-invalid/own-base") == 1
