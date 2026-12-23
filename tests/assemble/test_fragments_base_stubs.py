# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""An enrichment fragment's relation reaches the edge of the base model its
own model states, and no other: the fragment's base model has an id of the
fragment's, and the merge joins it to the one base model of that identity
that the model's edges name in the base SBOM
(:mod:`pitloom.assemble.spdx3._fragments_base_stubs`). Through ``loom merge``
and ``[tool.pitloom.fragment]``.

See also: tests/assemble/test_enrich_base_relation_merged.py (one model) and
tests/assemble/test_fragments_base_stubs_rule.py (the rule alone).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests._author_routes import isolate
from tests._spdx3_validate import assert_spdx3_valid

from ._base_model_projects import (
    HF,
    Edge,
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


def _related(base: Path, *owners: str) -> list[Edge]:
    """The edges of *base*, the last of each of *owners* related."""
    found = edges(base)
    for owner in owners:
        at = max(i for i, edge in enumerate(found) if edge[0] == owner)
        found[at] = (*found[at][:3], "derivation: finetune")
    return found


_LLAMAS = (
    Model("a", [{"name": "Llama", "version": "1"}]),
    Model("b", [{"name": "Llama", "version": "2"}], _FT),
)
_REAL = Model("base")
_PROJECTS = {
    "two-versions": _LLAMAS,
    "a-real-model-of-the-name": (_REAL, Model("b", [{"name": "base"}], _FT)),
    "a-real-model-after-it": (Model("b", [{"name": "base"}], _FT), _REAL),
    "a-real-model-at-the-url": (
        Model("org/base"),
        Model("b", [{"repo_url": f"{HF}/org/base"}], _FT),
    ),
    "a-shared-stub-named-by-another": (
        Model("a", [{"repo_url": f"{HF}/org/base-x"}]),
        Model("b", [{"name": "Base X", "organization": "Org"}], _FT),
    ),
    "one-of-several-bases": (
        Model("a", [{"name": "Llama"}, {"name": "Other"}]),
        Model(
            "b",
            [{"repo_url": f"{HF}/org/x"}, {"name": "Llama"}],
            f"base_model: org/x\n{_FT}",
        ),
    ),
    "a-name-with-no-link": (Model("b", [{"name": "My Base 7B"}], _FT),),
}


@pytest.mark.parametrize("registry", [False, True], ids=["minted", "registry"])
@pytest.mark.parametrize("case", sorted(_PROJECTS))
def test_the_relation_reaches_the_model_s_own_edge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, registry: bool
) -> None:
    """No other edge, and no package of the base SBOM changed or added."""
    pytest.importorskip("gguf")
    models = _PROJECTS[case]
    at = next(i for i, model in enumerate(models) if model.card)
    ids = ("--id-registry", tmp_path / "reg.json") if registry else ()
    base, merges = merge_all(tmp_path, monkeypatch, models, [at], *ids)
    for merged in merges:
        assert edges(merged) == _related(base, "b"), merged.name
        assert packages(merged) == packages(base), merged.name
    assert_spdx3_valid(merges[0])


def test_the_fragments_of_two_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("gguf")
    models = (_LLAMAS[0]._replace(card=_FT), _LLAMAS[1])
    base, merges = merge_all(tmp_path, monkeypatch, models, [0, 1])
    for merged in merges:
        assert edges(merged) == _related(base, "a", "b"), merged.name
        assert packages(merged) == packages(base), merged.name


def test_a_root_that_is_a_joined_stub_is_the_package_it_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("gguf")
    isolate(tmp_path, monkeypatch)
    path = gguf_project(tmp_path / "p", [_LLAMAS[1]])[0]
    parts = tmp_path / "parts"
    parts.mkdir()
    loom(monkeypatch, "model", path, "-o", parts / "a.json")
    loom(monkeypatch, "enrich", path, "-o", parts / "b.json")
    part = json.loads((parts / "b.json").read_text("utf-8"))
    (stub,) = (e for e in part["@graph"] if e["type"] == "ai_AIPackage")
    part["@graph"].append(
        {
            "type": "SpdxDocument",
            "spdxId": "https://example.com/fragment",
            "creationInfo": stub["creationInfo"],
            "rootElement": [stub["spdxId"]],
            "profileConformance": ["core"],
        }
    )
    (parts / "b.json").write_text(json.dumps(part), "utf-8")
    loom(monkeypatch, "merge", parts, "-o", tmp_path / "m.json")
    (base,) = (p for p in packages(parts / "a.json") if p["name"] == "Llama")
    (merged,) = (
        e for e in graph_of(tmp_path / "m.json") if e["type"] == "SpdxDocument"
    )
    assert base["spdxId"] in merged["rootElement"]


def _edited(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *names: str
) -> tuple[list[dict[str, Any]], Path]:
    """The base SBOM of a model whose base models are *names* and an
    unlinked document of another model with the fragment's base model,
    merged with the fragment, which states ``Llama``, version 2: the
    fragment's elements and the merged SBOM."""
    pytest.importorskip("gguf")
    isolate(tmp_path, monkeypatch)
    drawn = [{"name": f"Base {at}", "version": "2"} for at in range(len(names))]
    held = gguf_project(tmp_path / "one", [Model("b", drawn)])
    other = gguf_project(tmp_path / "other", [_LLAMAS[1]._replace(name="c", card="")])
    stated = gguf_project(tmp_path / "two", [_LLAMAS[1]])
    parts = tmp_path / "parts"
    parts.mkdir()
    loom(monkeypatch, "model", held[0], "-o", parts / "a.json")
    loom(monkeypatch, "model", other[0], "-o", parts / "c.json")
    loom(monkeypatch, "enrich", stated[0], "-o", parts / "b.json")
    text = (parts / "a.json").read_text("utf-8")
    for at, name in enumerate(names):
        text = text.replace(f'"name":"Base {at}"', f'"name":"{name}"')
    (model,) = (e["spdxId"] for e in json.loads(text)["@graph"] if e.get("name") == "b")
    part = graph_of(parts / "b.json")
    (at_base,) = (e for e in part if e.get("relationshipType") == "descendantOf")
    (parts / "a.json").write_text(text.replace(model, at_base["from"]), "utf-8")
    merged = tmp_path / "merged.json"
    loom(monkeypatch, "merge", parts, "-o", merged)
    return part, merged


@pytest.mark.parametrize(
    ("names", "said"),
    [(["Other"], 0), (["Llama", "Llama"], 1), ([], 0)],
    ids=["another", "two", "none"],
)
def test_no_single_base_model_of_its_model_leaves_the_fragment_s(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    names: list[str],
    said: int,
) -> None:
    """The model's own base models are others, or two are it: the
    fragment's package and relation stay, though another model's base
    model has that identity."""
    caplog.set_level("INFO", logger="pitloom")
    part, merged = _edited(tmp_path, monkeypatch, *names)
    assert edges(merged) == sorted(
        [
            ("b", "Llama", "2", "derivation: finetune"),
            *(("b", name, "2", "") for name in names),
            ("c", "Llama", "2", ""),
        ]
    )
    (stub,) = (e for e in part if e["type"] == "ai_AIPackage")
    assert stub["spdxId"] in {package["spdxId"] for package in packages(merged)}
    codes = [getattr(r, "pitloom_code", "") for r in caplog.records]
    assert codes.count("relationship-conflict") == said


def test_the_three_routes_write_one_comment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--enrich``; a fragment merged; an ``--enrich`` SBOM and its
    fragment."""
    pytest.importorskip("gguf")
    isolate(tmp_path, monkeypatch)
    card = "base_model: [org/src, org/new]\nbase_model_relation: finetune\n"
    model = Model("m", [], card, f"{HF}/org/src")
    path = gguf_project(tmp_path / "p", [model])[0]
    folders = [tmp_path / "plain", tmp_path / "enriched"]
    for folder in folders:
        folder.mkdir()
        loom(monkeypatch, "enrich", path, "-o", folder / "f.json")
    loom(monkeypatch, "model", path, "-o", folders[0] / "b.json")
    loom(monkeypatch, "model", path, "--enrich", "-o", folders[1] / "b.json")
    want = [
        ("m", "org/new", "", "derivation: finetune"),
        ("m", "org/src", "", "derivation: finetune, converted"),
    ]
    assert edges(folders[1] / "b.json") == want
    for folder in folders:
        loom(monkeypatch, "merge", folder, "-o", folder / "m.json")
        assert edges(folder / "m.json") == want
        assert len(packages(folder / "m.json")) == 3
