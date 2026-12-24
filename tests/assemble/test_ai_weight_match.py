# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a Model Provenance Kit run found, in the SBOM: ``other``
(``weight match: sharesWeightsWith``) to a stub of each matched model (shared with a
declared base model's, never the model itself, kept out of the ID
registry), the ``conflict/2`` annotation with the card's value selected, the
same from both assemblers (a single model's and a project's) and in an
enrichment fragment.

See also: :mod:`tests.enrich.provenance_kit.test_enricher` (the writer of
the fields read here) and :mod:`tests.assemble.test_ai_base_model`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import enrich_model, generate_model_sbom, generate_project_sbom
from pitloom.assemble.spdx3 import _ai_weight_match, model_matches
from pitloom.assemble.spdx3._ai_base_model import base_model_lineage_from
from pitloom.assemble.spdx3._ai_conflicts import add_base_model_conflicts
from pitloom.assemble.spdx3._ai_package import _build_ai_package, _LineageContext
from pitloom.assemble.spdx3._ai_weight_match import (
    add_weight_matches,
    fragment_lineage,
)
from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3.model_matches import SHARES_WEIGHTS_WITH
from pitloom.assemble.spdx3.relationship_edges import (
    PROPOSED,
    SPDX_3_0_1,
    EdgeSpec,
    EdgeTable,
)
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_statements import BaseStatement
from pitloom.core.hub_repo_id import hub_repo_key
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.model_stub import is_base_model_stub
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.base import EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._author_routes import CREATED, isolate
from tests._enrichment import card_field, enriched_values
from tests._fake_kit import install_fake_launch, write_fake_kit
from tests._provenance_kit import kit_project, make_hf_folder
from tests._spdx3_validate import assert_spdx3_valid

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

pytestmark = pytest.mark.platform  # the end-to-end cases run a program

#: The comment of the edge to a model the weights match.
SHARES_WEIGHTS_COMMENT = "weight match: sharesWeightsWith"
_OTHER_TYPE = spdx3.RelationshipType.other


def _drawn(
    model: AiModelMetadata, *, declared_first: bool = False
) -> tuple[Spdx3JsonExporter, spdx3.ai_AIPackage, list[tuple[str, spdx3.Element]]]:
    creation = _make_ci()
    exporter = Spdx3JsonExporter()
    pkg = _build_ai_package(model, creation, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = _LineageContext(
        creation_info=creation,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
    )
    own_key = hub_repo_key(model.resolve_name()[0])
    assert pkg.spdxId is not None
    if declared_first:
        base_model_lineage_from(pkg.spdxId, own_key, model, ctx)
    created = add_weight_matches(pkg.spdxId, own_key, model, ctx)
    add_base_model_conflicts(pkg.spdxId, own_key, model, ctx, {})
    return exporter, pkg, created


def _id(element: Any) -> str:
    return str(getattr(element, "spdxId", element))


def _of(exporter: Spdx3JsonExporter, kind: type) -> list[Any]:
    """Each object of *kind*, in the order of their ids (the set has none)."""
    found = [obj for obj in exporter.object_set.objects if isinstance(obj, kind)]
    return sorted(found, key=_id)


def test_nothing_found_adds_nothing() -> None:
    exporter, _, created = _drawn(AiModelMetadata(name="ft"))
    assert not created and len(exporter.object_set.objects) == 1


def test_a_match_is_an_other_relationship_to_a_stub() -> None:
    model = AiModelMetadata(name="ft", weight_matches=["gpt2", "acme/base"])
    exporter, pkg, created = _drawn(model)
    relationships = _of(exporter, spdx3.Relationship)
    assert [
        (
            r.relationshipType,
            r.comment,
            _id(r.from_),
            "Relationship-lineage" in r.spdxId,
        )
        for r in relationships
    ] == [(spdx3.RelationshipType.other, SHARES_WEIGHTS_COMMENT, pkg.spdxId, True)] * 2
    stubs = {
        p.name: p for p in _of(exporter, spdx3.ai_AIPackage) if p.spdxId != pkg.spdxId
    }
    assert sorted(stubs) == ["acme/base", "gpt2"]
    # The mark that keeps a stub out of the ID registry.
    assert all(is_base_model_stub(stub) for stub in stubs.values())
    # Named and located as a declared base model of that text: a Hub id,
    # one-part too, at its Hub page.
    assert [stubs[n].externalRef[0].locator for n in ("acme/base", "gpt2")] == [
        ["https://huggingface.co/acme/base"],
        ["https://huggingface.co/gpt2"],
    ]
    assert [_id(r.to[0]) for r in relationships] == [
        stubs["gpt2"].spdxId,
        stubs["acme/base"].spdxId,
    ]
    assert len(created) == 4 and not _of(exporter, spdx3.Annotation)


@pytest.mark.parametrize(
    "stated",
    ["ft", "FT", " ft ", "a|b\nc", "--option", "owner/../name", ""],
    ids=["itself", "other-case", "padded", "control", "option", "dot-dot", "empty"],
)
def test_the_model_itself_or_no_model_s_name_is_no_link(stated: str) -> None:
    exporter, _, created = _drawn(AiModelMetadata(name="ft", weight_matches=[stated]))
    assert not created and len(exporter.object_set.objects) == 1


def test_a_model_named_twice_is_linked_once() -> None:
    model = AiModelMetadata(name="ft", weight_matches=["acme/base", "Acme/Base"])
    exporter, _, _ = _drawn(model)
    assert len(_of(exporter, spdx3.Relationship)) == 1
    assert len(_of(exporter, spdx3.ai_AIPackage)) == 2


def test_a_relationship_that_cannot_be_built_is_left_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The name the module under test calls.
    monkeypatch.setattr(_ai_weight_match, "build_relationship", lambda **_kw: None)
    exporter, _, created = _drawn(AiModelMetadata(name="ft", weight_matches=["gpt2"]))
    assert len(created) == 1 and not _of(exporter, spdx3.Relationship)


def test_a_match_shares_the_stub_of_a_declared_base_model() -> None:
    """The card declares one model and the weights match it under a name
    that cannot be told from it: one package, two relationships, and the
    first is never retyped."""
    model = AiModelMetadata(
        name="ft", base_models=["acme/base"], weight_matches=["Acme/Base"]
    )
    exporter, _, _ = _drawn(model, declared_first=True)
    assert len(_of(exporter, spdx3.ai_AIPackage)) == 2
    assert [
        (r.relationshipType, r.comment) for r in _of(exporter, spdx3.Relationship)
    ] == [
        (spdx3.RelationshipType.descendantOf, None),
        (spdx3.RelationshipType.other, SHARES_WEIGHTS_COMMENT),
    ]


def test_a_conflict_is_one_annotation_with_the_card_s_selected() -> None:
    card = claims_entry(
        cm.Claim(
            field="base_model",
            source=cm.SourceRef(label="README.md", kind=cm.KIND_CARD),
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
        )
    )
    kit = claims_entry(
        cm.Claim(
            field="base_model_match",
            source=cm.SourceRef(label="m.safetensors", kind=cm.KIND_ARTIFACT_CONTENT),
            asserter=cm.SBOM_TOOL,
            method=cm.MATCHED,
            tool="cisco-ai-provenance-kit 1.2.0",
            basis=cm.DETECTED,
            value="gpt2",
        )
    )
    held = (
        BaseStatement("acme/base", card.claims[0]),
        BaseStatement("gpt2", kit.claims[0]),
    )
    model = AiModelMetadata(
        name="ft",
        base_models=["acme/base"],
        weight_matches=["gpt2"],
        base_model_conflicts=held,
        provenance={"base_model": card},
    )
    exporter, pkg, _ = _drawn(model)
    (annotation,) = _of(exporter, spdx3.Annotation)
    assert _id(annotation.subject) == pkg.spdxId
    statement = json.loads(annotation.statement)
    assert statement["field"] == "base_model"
    assert statement["rule"] == {"base_model": "basis-order"}
    assert [
        (c["status"], c["value"], c["kind"], c.get("method"))
        for c in statement["candidate"]
    ] == [
        ("selected", "acme/base", "card", None),
        ("passed-over", "gpt2", "artifact-content", "matched"),
    ]


# -- end to end, with a fake kit ------------------------------------------


@pytest.fixture(name="kit")
def _kit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ProvenanceScanOptions:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    install_fake_launch(monkeypatch)
    return ProvenanceScanOptions(command=write_fake_kit(tmp_path / "kit"))


def _graph(sbom: str) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return graph


def _lineage(sbom: str) -> list[tuple[str, str, str, str]]:
    """Each lineage edge: (type, from name, to name, comment)."""
    graph = _graph(sbom)
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    return sorted(
        (
            r["relationshipType"],
            str(names.get(r["from"])),
            str(names.get(r["to"][0])),
            r.get("comment", ""),
        )
        for r in graph
        if r["type"] == "Relationship" and "Relationship-lineage" in r["spdxId"]
    )


def _conflicts(sbom: str) -> list[list[str]]:
    found = []
    for element in _graph(sbom):
        if element["type"] != "Annotation" or '"candidate"' not in element["statement"]:
            continue
        statement = json.loads(element["statement"])
        if statement.get("field") == "base_model":
            found.append([c["value"] for c in statement["candidate"]])
    return found


def test_both_assemblers_draw_the_same(
    tmp_path: Path, kit: ProvenanceScanOptions
) -> None:
    """A single model and a project of two such models: the edge and the
    conflict of each model, one stub of the matched model for both, the
    documents valid."""
    base = "acme/other"
    folder = make_hf_folder(tmp_path / "ft0", base=base)
    single = generate_model_sbom(
        folder,
        enrich=True,
        offline=True,
        provenance_scan=kit,
        creation_metadata=CREATED,
    )
    assert _lineage(single) == [
        ("descendantOf", "model", base, ""),
        ("other", "model", "gpt2", SHARES_WEIGHTS_COMMENT),
    ]
    assert _conflicts(single) == [[base, "gpt2"]]
    root = kit_project(tmp_path, models=2)
    for index in range(2):
        make_hf_folder(root / "demo" / f"ft{index}", base=base)
    project = generate_project_sbom(
        root,
        enrich=True,
        offline=True,
        provenance_scan=kit,
        creation_metadata=CREATED,
    )
    assert _lineage(project) == [
        ("descendantOf", "model", base, ""),
        ("descendantOf", "model", base, ""),
        ("other", "model", "gpt2", SHARES_WEIGHTS_COMMENT),
        ("other", "model", "gpt2", SHARES_WEIGHTS_COMMENT),
    ]
    assert _conflicts(project) == [[base, "gpt2"]] * 2
    names = [e["name"] for e in _graph(project) if e["type"] == "ai_AIPackage"]
    assert sorted(names) == [base, "gpt2", "model", "model"]
    for name, sbom in (("single", single), ("project", project)):
        out = tmp_path / f"{name}.json"
        out.write_text(sbom, encoding="utf-8")
        assert_spdx3_valid(out)


@pytest.mark.parametrize("enrich", [True, False], ids=["with-card", "scan-only"])
def test_an_enrichment_fragment_carries_what_the_run_added(
    tmp_path: Path, kit: ProvenanceScanOptions, enrich: bool
) -> None:
    """The fragment of ``loom enrich``: the match's edge and stub always;
    the card's base model, and the conflict with it, only when the run
    read the card."""
    folder = make_hf_folder(tmp_path / "ft", base="acme/other")
    base = generate_model_sbom(folder, creation_metadata=CREATED)
    assert _lineage(base) == []
    fragment = enrich_model(
        folder / "model.safetensors",
        enrich=enrich,
        provenance_scan=kit,
        creation_metadata=CREATED,
    )
    graph = _graph(fragment)
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    edges = sorted(
        (r["relationshipType"], str(names.get(r["to"][0])), r.get("comment", ""))
        for r in graph
        if r["type"] == "Relationship" and "Relationship-lineage" in r["spdxId"]
    )
    matched = ("other", "gpt2", SHARES_WEIGHTS_COMMENT)
    declared = ("descendantOf", "acme/other", "")
    assert edges == ([declared, matched] if enrich else [matched])
    assert _conflicts(fragment) == ([["acme/other", "gpt2"]] if enrich else [])
    # The run's own annotation.
    assert enriched_values(_graph(fragment))["base_model_match"] == ["gpt2", "gpt2"]


def test_a_fragment_compares_its_model_s_own_name_by_its_key(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The model ``Org/M`` is not its own base or match in another letter
    case: no relationship, one ``WARNING:``."""
    model = AiModelMetadata(
        name="Org/M", base_models=["org/m"], weight_matches=["org/m"]
    )
    exporter = Spdx3JsonExporter()
    ctx = _LineageContext(
        creation_info=_make_ci(),
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
    )
    added = card_field("base_model", "org/m")
    results = [EnrichmentResult("readme", [added], held_bases=0)]
    assert not fragment_lineage(model, results, "urn:m", ctx, StatementEscapes())
    assert not _of(exporter, spdx3.Relationship)
    warned = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert [getattr(r, "pitloom_code", None) for r in warned] == [
        "model-field-invalid/own-base"
    ]


@pytest.mark.parametrize(
    "table",
    [
        {},
        {(SHARES_WEIGHTS_WITH, SPDX_3_0_1): (EdgeSpec(_OTHER_TYPE, reverse=True),)},
        {(SHARES_WEIGHTS_WITH, SPDX_3_0_1): (EdgeSpec(_OTHER_TYPE, scope="runtime"),)},
        {
            (SHARES_WEIGHTS_WITH, SPDX_3_0_1): (
                EdgeSpec(_OTHER_TYPE),
                EdgeSpec(spdx3.RelationshipType.descendantOf),
            )
        },
    ],
    ids=["no-row", "reversed", "scoped", "two-edges"],
)
def test_a_weight_match_row_that_cannot_be_written_is_a_programming_error(
    monkeypatch: pytest.MonkeyPatch, table: EdgeTable
) -> None:
    monkeypatch.setattr(model_matches, "WEIGHT_MATCH_EDGES", table)
    with pytest.raises(InternalError, match="weight match"):
        model_matches.weight_match_edge()


def test_the_weight_match_row_is_other_with_the_proposed_type() -> None:
    """SPDX 3.0.1 has no exact type: ``other``, its comment naming the
    proposed symmetric type."""
    assert model_matches.weight_match_edge() == EdgeSpec(
        _OTHER_TYPE, comment=SHARES_WEIGHTS_COMMENT
    )
    assert model_matches.weight_match_edge(PROPOSED) == EdgeSpec(SHARES_WEIGHTS_WITH)
