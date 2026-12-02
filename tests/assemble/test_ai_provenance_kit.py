# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's Model Provenance Kit findings in the SBOM: a second
``descendantOf`` for a confirmed declared base model, ``other``
(``shares-weights-with``) for any other model, the kit as a ``Tool``, the
annotation, the same from both assemblers (a single model's and a
project's), and a stub shared with a declared base model.

See also: :mod:`tests.enrich.provenance_kit.test_enricher` and
:mod:`tests.test_provenance_kit_surfaces`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.assemble.spdx3._ai_provenance_kit import (
    KIT_ANNOTATION_SCHEMA_URL,
    SHARES_WEIGHTS_PREFIX,
    WEIGHTS_AGREE_PREFIX,
)
from tests._author_routes import CREATED, isolate
from tests._model_fixtures import make_hf_folder
from tests._provenance_kit import bound_copy
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform

_PYPROJECT = b"""\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"
"""


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)


def _graph(sbom: str) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return graph


def _kit_edges(sbom: str) -> list[tuple[str, str, str, str]]:
    """Each kit relationship: (type, from name, to name, comment)."""
    graph = _graph(sbom)
    by_id = {e["spdxId"]: e for e in graph if "spdxId" in e}
    return sorted(
        (
            r["relationshipType"],
            by_id[r["from"]]["name"],
            by_id[r["to"][0]]["name"],
            r["comment"],
        )
        for r in graph
        if r["type"] == "Relationship"
        and r.get("comment", "").startswith(
            (WEIGHTS_AGREE_PREFIX, SHARES_WEIGHTS_PREFIX)
        )
    )


def _project(base: Path, *, second: bool = False) -> Path:
    project = base / "demo"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_bytes(b"")
    (project / "pyproject.toml").write_bytes(_PYPROJECT)
    make_hf_folder(project / "demo" / "a")
    if second:
        (make_hf_folder(project / "demo" / "b") / "README.md").unlink()
    return project


_COMPARE = "compare-finetune-confirmed.json"
_AGREE = (
    "descendantOf",
    "model",
    "distilbert/distilgpt2",
    f"{WEIGHTS_AGREE_PREFIX}; verification=weights_agree; decision=Confirmed Match; "
    "mfi_match=exact; pipeline_score=0.8293; identity_score=0.8293; mfi_score=1.0; "
    "mfi_tier=1; tokenizer_score=0.092; eas=0.5259; nlf=1.0; lep=1.0; end=1.0; "
    "wvc=1.0; tfv=0.3681; voa=0.0",
)


def test_a_confirmed_declared_base_is_a_second_descendant_of_by_the_kit(
    tmp_path: Path,
) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    report = bound_copy(_COMPARE, tmp_path / "c.json", str(folder))
    sbom = generate_model_sbom(
        folder / "model.safetensors",
        enrich=True,
        provenance_report=report,
        creation_metadata=CREATED,
    )
    assert _kit_edges(sbom) == [_AGREE]
    graph = _graph(sbom)
    by_id = {e.get("spdxId", e.get("@id")): e for e in graph}
    descends = [
        r
        for r in graph
        if r["type"] == "Relationship" and r["relationshipType"] == "descendantOf"
    ]
    # The declared edge stays; both reach one package.
    targets = {
        r["to"][0]
        for r in descends
        if by_id[r["to"][0]]["name"] == "distilbert/distilgpt2"
    }
    assert len(descends) == 3 and len(targets) == 1
    (kit_edge,) = [
        r for r in descends if r.get("comment", "").startswith(WEIGHTS_AGREE_PREFIX)
    ]
    tools = [by_id[t] for t in by_id[kit_edge["creationInfo"]]["createdUsing"]]
    assert [t["name"] for t in tools] == [
        "pitloom.enrich.provenance_kit",
        "Model Provenance Kit",
    ]
    assert "summary" not in tools[1] and "externalIdentifier" not in tools[1]
    assert str(tmp_path) not in sbom and tmp_path.as_posix() not in sbom
    out = tmp_path / "out.json"
    out.write_text(sbom, encoding="utf-8")
    assert_spdx3_valid(out)


def test_a_model_declaring_no_base_shares_weights_with_a_stub(tmp_path: Path) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    (folder / "README.md").unlink()
    sbom = generate_model_sbom(
        folder / "model.safetensors",
        provenance_report=[
            bound_copy(_COMPARE, tmp_path / "c.json", str(folder)),
            bound_copy("scan-confirmed.json", tmp_path / "s.json", str(folder)),
        ],
        creation_metadata=CREATED,
    )
    edges = _kit_edges(sbom)
    assert [(t, to) for t, _, to, _ in edges] == [
        ("other", "distilbert/distilgpt2"),
        ("other", "gpt2"),
    ]
    assert all(
        c.startswith(f"{SHARES_WEIGHTS_PREFIX}; verification=weights_agree")
        for *_, c in edges
    )
    graph = _graph(sbom)
    stubs = {
        e["name"]: e
        for e in graph
        if e["type"] == "ai_AIPackage" and e["name"] != "model"
    }
    # A Hub id gets its page; the kit's short database name does not.
    assert stubs["distilbert/distilgpt2"]["externalRef"][0]["locator"] == [
        "https://huggingface.co/distilbert/distilgpt2"
    ]
    assert "externalRef" not in stubs["gpt2"]
    out = tmp_path / "out.json"
    out.write_text(sbom, encoding="utf-8")
    assert_spdx3_valid(out)


def test_the_annotation_holds_the_kits_facts_of_the_model(tmp_path: Path) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    sbom = generate_model_sbom(
        folder / "model.safetensors",
        provenance_report=[
            bound_copy(
                "compare-config-inconsistent.json",
                tmp_path / "c.json",
                str(folder),
                side="model_a",
            ),
            bound_copy(
                "scan-base-not-in-database.json", tmp_path / "s.json", str(folder)
            ),
        ],
        creation_metadata=CREATED,
    )
    statements = [
        json.loads(a["statement"])
        for a in _graph(sbom)
        if a["type"] == "Annotation"
        and KIT_ANNOTATION_SCHEMA_URL in a.get("statement", "")
    ]
    by_kind = {s["report"]["kind"]: s for s in statements}
    assert by_kind["compare"]["configInconsistent"] == [
        {"declared": "32000", "field": "vocab_size", "observed": ["50257"]},
        {"declared": "12", "field": "num_hidden_layers", "observed": ["6"]},
    ]
    assert by_kind["scan"]["mpk.param_bucket"] == "<=1B"
    assert by_kind["scan"]["mpk.arch_hash"].startswith("d64d00f1")
    assert "configInconsistent" not in by_kind["scan"]
    assert _kit_edges(sbom) == []  # nothing confirmed


def test_both_assemblers_draw_the_same_kit_edges(tmp_path: Path) -> None:
    """Drift guard: a single model's SBOM and a project's, one report."""
    project = _project(tmp_path)
    folder = project / "demo" / "a"
    report = bound_copy(_COMPARE, tmp_path / "c.json", str(folder))
    alone = generate_model_sbom(
        folder / "model.safetensors",
        enrich=True,
        provenance_report=report,
        creation_metadata=CREATED,
    )
    in_project = generate_project_sbom(
        project,
        enrich=True,
        offline=True,
        provenance_report=report,
        creation_metadata=CREATED,
    )
    assert _kit_edges(alone) == _kit_edges(in_project) == [_AGREE]


def test_a_kit_stub_is_the_declared_base_of_another_model(tmp_path: Path) -> None:
    """Model a declares distilgpt2; the kit finds model b shares its
    weights: both edges reach one package."""
    project = _project(tmp_path, second=True)
    report = bound_copy(_COMPARE, tmp_path / "c.json", str(project / "demo" / "b"))
    sbom = generate_project_sbom(
        project,
        enrich=True,
        offline=True,
        provenance_report=report,
        creation_metadata=CREATED,
    )
    graph = _graph(sbom)
    by_id = {e["spdxId"]: e for e in graph if "spdxId" in e}
    to_distil = {
        (r["relationshipType"], r["to"][0])
        for r in graph
        if r["type"] == "Relationship"
        and by_id.get(r["to"][0], {}).get("name") == "distilbert/distilgpt2"
    }
    assert {kind for kind, _ in to_distil} == {"descendantOf", "other"}
    assert len({target for _, target in to_distil}) == 1
    out = tmp_path / "out.json"
    out.write_text(sbom, encoding="utf-8")
    assert_spdx3_valid(out)


def test_two_reports_of_one_pair_draw_one_edge(tmp_path: Path) -> None:
    """The same compare run twice (other timings): one relationship, in
    whichever order the reports are given."""
    folder = make_hf_folder(tmp_path / "hf")
    first = bound_copy(_COMPARE, tmp_path / "a.json", str(folder))
    again = json.loads(first.read_bytes())
    again["time_seconds"] = 1.5
    second = tmp_path / "b.json"
    second.write_text(json.dumps(again), encoding="utf-8")
    assert first.read_bytes() != second.read_bytes()
    edges = [
        _kit_edges(
            generate_model_sbom(
                folder / "model.safetensors",
                enrich=True,
                provenance_report=order,
                creation_metadata=CREATED,
            )
        )
        for order in ([first, second], [second, first])
    ]
    assert edges == [[_AGREE], [_AGREE]]


def test_no_kit_edge_is_added_when_no_relationship_is_built(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``build_relationship`` returning ``None`` (no valid ends) leaves the
    finding without an edge."""
    folder = make_hf_folder(tmp_path / "hf")
    report = bound_copy(_COMPARE, tmp_path / "c.json", str(folder))

    def run() -> str:
        return generate_model_sbom(
            folder / "model.safetensors",
            enrich=True,
            provenance_report=report,
            creation_metadata=CREATED,
        )

    assert _kit_edges(run()) == [_AGREE]  # the input does draw one
    monkeypatch.setattr(
        "pitloom.assemble.spdx3._ai_provenance_kit.build_relationship",
        lambda *_a, **_k: None,
    )
    assert _kit_edges(run()) == []
