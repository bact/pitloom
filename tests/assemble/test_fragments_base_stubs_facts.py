# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""What a fragment's base-model stub says beyond which model it is, when the
merge joins it: folded into a stub, as any element stated twice; never
written on a model the document describes, nor lost. And which package an
enrichment lands on when a base model has the model's name.

See also: tests/assemble/test_fragments_base_stubs.py (the join).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT
from tests._author_routes import isolate

from ._base_model_projects import (
    HF,
    Model,
    edges,
    gguf_project,
    graph_of,
    loom,
    merge_all,
    packages,
)

pytestmark = pytest.mark.platform  # files written, read and merged

_FT = "base_model_relation: finetune\n"
_BASE = Model("b", [{"repo_url": f"{HF}/org/base"}], _FT)
_TEXTS = {
    "software_packageVersion": "9",
    "description": "said by the fragment",
    "software_copyrightText": "(c) them",
    "software_downloadLocation": "https://example.com/get",
}


def _edit(path: Path, edit: dict[str, Any], rooted: bool, who: str) -> None:
    """State *edit*, and an organisation, *who*, of the base model's
    package in the document at *path*, which roots the organisation
    (*rooted*)."""
    if not edit:
        return
    held = json.loads(path.read_text("utf-8"))
    (base,) = (e for e in held["@graph"] if e.get("name") == "org/base")
    made_by = f"https://example.com/them-{path.stem}"
    base.update({**edit, "originatedBy": [made_by]})
    info = {"creationInfo": base["creationInfo"]}
    held["@graph"].append({"type": "Agent", "spdxId": made_by, "name": who, **info})
    if rooted:
        document = {"type": "SpdxDocument", "spdxId": "https://example.com/fragment"}
        roots = {"rootElement": [made_by], "profileConformance": ["core"]}
        held["@graph"].append({**document, **roots, **info})
    path.write_text(json.dumps(held), "utf-8")


def _merged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    edits: tuple[dict[str, Any], dict[str, Any]],
    *,
    described: bool = False,
    rooted: bool = False,
    who: tuple[str, str] = ("Them", "Them"),
) -> tuple[dict[str, Any], Path]:
    """The base model's package in the SBOM of a model, and that SBOM merged
    with the model's fragment: the package states the first of *edits*, the
    fragment's stub the second, each (unless empty) of *who* too."""
    pytest.importorskip("gguf")
    isolate(tmp_path, monkeypatch)
    models = [Model("org/base"), _BASE] if described else [_BASE]
    files = gguf_project(tmp_path / "p", models)
    parts = tmp_path / "parts"
    parts.mkdir()
    loom(monkeypatch, "project", tmp_path / "p", "-o", parts / "a.json")
    project = ("--project-dir", tmp_path / "p")
    loom(monkeypatch, "enrich", files[-1], *project, "-o", parts / "b.json")
    for name, edit, by in zip(("a", "b"), edits, who, strict=True):
        _edit(parts / f"{name}.json", edit, rooted and name == "b", by)
    (before,) = (p for p in packages(parts / "a.json") if p["name"] == "org/base")
    loom(monkeypatch, "merge", parts, "-o", tmp_path / "m.json")
    return before, tmp_path / "m.json"


@pytest.mark.parametrize("rooted", [False, True], ids=["plain", "rooted"])
def test_a_stub_gains_what_the_joined_one_states(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rooted: bool
) -> None:
    before, merged = _merged(tmp_path, monkeypatch, ({}, _TEXTS), rooted=rooted)
    (after,) = (p for p in packages(merged) if p["name"] == "org/base")
    assert after == {**before, **_TEXTS, "originatedBy": ["Them"]}


def test_a_stub_keeps_its_locator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another spelling of it is which model it is, not a fact of it."""
    page = {
        "type": "ExternalRef",
        "comment": BASE_MODEL_REF_COMMENT,
        "externalRefType": "altWebPage",
        "locator": [f"{HF}/Org/Base"],
    }
    edits: tuple[dict[str, Any], ...] = ({}, {"externalRef": [page]})
    before, merged = _merged(tmp_path, monkeypatch, (edits[0], edits[1]))
    (after,) = (p for p in packages(merged) if p["name"] == "org/base")
    assert after == {**before, "originatedBy": ["Them"]}


def test_two_values_of_one_fact_of_a_stub_are_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO", logger="pitloom")
    mine = {"description": "said by the document"}
    _, merged = _merged(tmp_path, monkeypatch, (mine, _TEXTS))
    (after,) = (p for p in packages(merged) if p["name"] == "org/base")
    assert after["description"] == mine["description"]
    codes = [getattr(r, "pitloom_code", "") for r in caplog.records]
    assert codes.count("fragment-conflict") == 1


def _said(caplog: pytest.LogCaptureFixture, code: str) -> list[str]:
    return [
        r.getMessage() for r in caplog.records if getattr(r, "pitloom_code", "") == code
    ]


@pytest.mark.parametrize("prop", _TEXTS)
def test_a_described_model_is_never_written_on(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    prop: str,
) -> None:
    """The stub states what the model's package does not: said, not lost in
    silence, and one package."""
    caplog.set_level("INFO", logger="pitloom")
    edit = {prop: _TEXTS[prop]}
    before, merged = _merged(tmp_path, monkeypatch, ({}, edit), described=True)
    assert [p for p in packages(merged) if p["name"] == "org/base"] == [before]
    assert [edge[3] for edge in edges(merged)] == ["derivation: finetune"]
    (said,) = _said(caplog, "field-not-recordable/fragment-merge")
    fields = ", ".join(sorted((prop, "originatedBy")))
    assert said.endswith(f"not recorded: {fields}")
    assert before["spdxId"] in said


@pytest.mark.parametrize("prop", [*_TEXTS, "originatedBy"])
def test_a_described_model_that_says_otherwise_is_another(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    prop: str,
) -> None:
    """The two state one property (their organisations differ in name only
    when the property is that one): both stay, a second merge too."""
    caplog.set_level("INFO", logger="pitloom")
    edits: list[dict[str, Any]] = [{prop: "another"}, {prop: _TEXTS.get(prop)}]
    who = ("Us", "Them") if prop == "originatedBy" else ("Them", "Them")
    before, merged = _merged(
        tmp_path, monkeypatch, (edits[0], edits[1]), described=True, who=who
    )
    found = {p["spdxId"]: p for p in packages(merged) if p["name"] == "org/base"}
    assert found[before["spdxId"]] == before
    assert len(found) == 2
    folder = tmp_path / "again"
    folder.mkdir()
    for at, part in enumerate((merged, tmp_path / "parts" / "b.json")):
        (folder / f"{at}.json").write_bytes(part.read_bytes())
    loom(monkeypatch, "merge", folder, "-o", tmp_path / "again.json")
    assert packages(tmp_path / "again.json") == packages(merged)
    assert len(_said(caplog, "relationship-conflict")) == 1  # once, not again


@pytest.mark.parametrize(
    "fact", [{"version": "2"}, {"organization": "Org"}, {}], ids=str
)
def test_a_described_base_model_a_gguf_entry_says_more_of(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fact: dict[str, str]
) -> None:
    """The merges draw what ``loom project --enrich`` draws."""
    pytest.importorskip("gguf")
    entry = {"name": "A", "repo_url": f"{HF}/org/a", **fact}
    models = [Model("org/a"), Model("m", [entry], _FT)]
    base, merges = merge_all(tmp_path, monkeypatch, models, [1])
    root = tmp_path / "p"
    loom(monkeypatch, "project", root, "--enrich", "-o", tmp_path / "e.json")
    for merged in merges:
        assert edges(merged) == edges(tmp_path / "e.json"), merged.name
        assert packages(merged) == packages(base), merged.name
    assert [edge[3] for edge in edges(merges[0])] == ["derivation: finetune"]


def test_a_described_model_that_states_it_all_is_the_base_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    edits = (_TEXTS, _TEXTS)
    before, merged = _merged(tmp_path, monkeypatch, edits, described=True)
    assert [p for p in packages(merged) if p["name"] == "org/base"] == [before]
    assert edges(merged) == [("b", "org/base", "9", "derivation: finetune")]


@pytest.mark.parametrize("registry", [False, True], ids=["minted", "registry"])
def test_an_enrichment_lands_on_the_model_not_a_stub_of_its_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, registry: bool
) -> None:
    """A base model drawn before the model of that name is described."""
    pytest.importorskip("gguf")
    models = [
        Model("a", [{"name": "Llama", "version": "2"}]),
        Model("Llama", [{"name": "Old"}], _FT),
    ]
    ids = ("--id-registry", tmp_path / "reg.json") if registry else ()
    base, merges = merge_all(tmp_path, monkeypatch, models, [1], *ids)
    assert edges(base) == [("Llama", "Old", "", ""), ("a", "Llama", "2", "")]
    for merged in merges:
        assert edges(merged) == [
            ("Llama", "Old", "", "derivation: finetune"),
            ("a", "Llama", "2", ""),
        ], merged.name
        assert packages(merged) == packages(base), merged.name


def _with_flax(folder: Path, monkeypatch: pytest.MonkeyPatch, model: Model) -> Path:
    """The SBOM of a project of *model* and a file of a format with no
    reader, named ``flax_model`` and found first."""
    pytest.importorskip("gguf")
    isolate(folder, monkeypatch)
    gguf_project(folder / "p", [model])
    late = folder / "p" / "pk" / "late" / "flax_model.msgpack"
    late.parent.mkdir()
    late.write_bytes(b"\x81\xa6params\x80")
    loom(monkeypatch, "project", folder / "p", "-o", folder / "base.json")
    return folder / "base.json"


def test_an_enrichment_lands_on_a_model_of_the_later_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A model of a format with no reader is built after every other, a base
    model of its name included."""
    model = Model("m", [{"name": "flax_model", "version": "2"}])
    base = _with_flax(tmp_path, monkeypatch, model)
    found = [p for p in packages(base) if p["name"] == "flax_model"]
    assert [p["spdxId"].rpartition("-")[2] for p in found] == ["1", "2"]
    assert [p.get("software_packageVersion") for p in found] == [None, "2"]


def test_a_model_of_the_later_batch_moves_no_other_s_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = Model("flax_model", [{"name": "Old"}])
    graph = graph_of(_with_flax(tmp_path, monkeypatch, model))
    (edge,) = (e for e in graph if e.get("relationshipType") == "descendantOf")
    assert edge["from"].endswith("#AIPackage-flax_model-1")
