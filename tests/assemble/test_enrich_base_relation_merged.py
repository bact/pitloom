# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""The round trip of a model card's relation: ``loom enrich`` restates the
base document's ``descendantOf`` with it, and the merge joins the two, so
that the merged SBOM has the edges one made with enrichment has (owner
ruling R-12) -- through ``loom merge`` and ``[tool.pitloom.fragment]``, with
an ID registry, and with the fragment merged twice.

See also: tests/assemble/test_enrich_base_relation.py (the fragment alone)
and tests/assemble/test_fragments_relationship_amend.py (the merge's rule).
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from tests._author_routes import isolate
from tests._spdx3_validate import assert_spdx3_valid
from tests.assemble.test_enrich_base_relation import _model

pytestmark = pytest.mark.platform  # files written, read and merged

#: An edge: its relationship type, its base model and its comment.
Edge = tuple[str, str, str]


def _loom(monkeypatch: pytest.MonkeyPatch, *argv: str | Path) -> None:
    monkeypatch.setattr(sys, "argv", ["loom", *map(str, argv)])
    assert __main__.main() == 0


def _graph(path: Path) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(path.read_text("utf-8"))["@graph"]
    return graph


def _edges(path: Path) -> list[Edge]:
    """The lineage edges of the SBOM at *path*; each base model is one
    package, and no edge has an end that is not there."""
    graph = _graph(path)
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    packages = [e["name"] for e in graph if e["type"] == "ai_AIPackage"]
    assert len(set(packages)) == len(packages)
    edges = []
    for element in graph:
        if element.get("relationshipType") in ("descendantOf", "dependsOn"):
            if names.get(element["from"]) == "m":
                (to,) = (names[target] for target in element["to"])
                comment = element.get("comment") or ""
                edges.append((element["relationshipType"], str(to), comment))
    return sorted(edges)


def _project(
    folder: Path, relation: str, *, card_base: str | None = "org/base"
) -> Path:
    """A project whose package holds a model of two base models, beside a
    card stating *relation* of *card_base*: the model file."""
    package = folder / "pk"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    (folder / "pyproject.toml").write_text(
        '[project]\nname = "pk"\nversion = "1.0"\n'
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n',
        encoding="utf-8",
    )
    word = f"base_model_relation: {relation}\n"
    return _model(package, ["org/other", "org/base"], card_base, word)


def _registry(monkeypatch: pytest.MonkeyPatch, folder: Path, use: bool) -> list[str]:
    """The options naming an ID registry of the project at *folder*, which
    then holds the model's id; none when not *use*."""
    if not use:
        return []
    registry = str(folder / "reg.json")
    _loom(monkeypatch, "id", "generate", folder, "--id-registry", registry)
    return ["--id-registry", registry]


_WORDS = {
    "finetune": [
        ("descendantOf", "org/base", "derivation: finetune"),
        ("descendantOf", "org/other", ""),
    ],
    "adapter": [
        ("dependsOn", "org/base", ""),
        ("descendantOf", "org/base", "derivation: adapter"),
        ("descendantOf", "org/other", ""),
    ],
    "distill": [
        ("descendantOf", "org/base", "derivation: distill"),
        ("descendantOf", "org/other", ""),
    ],
}


@pytest.mark.parametrize("registry", [False, True], ids=["minted", "registry"])
@pytest.mark.parametrize("relation", sorted(_WORDS))
def test_loom_merge_joins_the_relation_to_the_edge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, relation: str, registry: bool
) -> None:
    isolate(tmp_path, monkeypatch)
    model = _project(tmp_path / "p", relation)
    ids = _registry(monkeypatch, tmp_path / "p", registry)
    parts = tmp_path / "parts"
    parts.mkdir()
    _loom(monkeypatch, "model", model, *ids, "-o", parts / "a.json")
    assert ("descendantOf", "org/base", "") in _edges(parts / "a.json")
    _loom(monkeypatch, "enrich", model, *ids, "-o", parts / "b.json")
    merged = tmp_path / "merged.json"
    _loom(monkeypatch, "merge", parts, "-o", merged)
    assert _edges(merged) == _WORDS[relation]
    assert_spdx3_valid(merged)
    # A fragment of another run states the same: nothing is added.
    shutil.copy(parts / "b.json", parts / "c.json")
    created = ("--creation-datetime", "2020-01-01T00:00:00Z")
    _loom(monkeypatch, "enrich", model, *ids, *created, "-o", parts / "d.json")
    _loom(monkeypatch, "merge", parts, "-o", merged)
    assert _edges(merged) == _WORDS[relation]
    enriched = tmp_path / "enriched.json"
    _loom(monkeypatch, "model", model, *ids, "--enrich", "-o", enriched)
    assert _edges(enriched) == _WORDS[relation]


@pytest.mark.parametrize("registry", [False, True], ids=["minted", "registry"])
@pytest.mark.parametrize("relation", sorted(_WORDS))
def test_a_project_s_fragment_joins_the_relation_to_the_edge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, relation: str, registry: bool
) -> None:
    isolate(tmp_path, monkeypatch)
    root = tmp_path / "p"
    model = _project(root, relation)
    ids = _registry(monkeypatch, root, registry)
    first, second = root / "f.json", root / "g.json"
    _loom(monkeypatch, "enrich", model, "--project-dir", root, *ids, "-o", first)
    shutil.copy(first, second)
    with (root / "pyproject.toml").open("a", encoding="utf-8") as config:
        config.write('[tool.pitloom.fragment]\nfiles = ["f.json", "g.json"]\n')
    out = tmp_path / "out.json"
    _loom(monkeypatch, "project", root, *ids, "-o", out)
    assert _edges(out) == _WORDS[relation]
    assert_spdx3_valid(out)


def test_a_relation_of_every_base_model_the_file_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A card naming no base model states its relation of each the file
    names: each edge gets it."""
    isolate(tmp_path, monkeypatch)
    model = _project(tmp_path / "p", "merge", card_base=None)
    parts = tmp_path / "parts"
    parts.mkdir()
    _loom(monkeypatch, "model", model, "-o", parts / "a.json")
    _loom(monkeypatch, "enrich", model, "-o", parts / "b.json")
    _loom(monkeypatch, "merge", parts, "-o", tmp_path / "merged.json")
    assert _edges(tmp_path / "merged.json") == [
        ("descendantOf", "org/base", "derivation: merge"),
        ("descendantOf", "org/other", "derivation: merge"),
    ]


def test_a_fragment_of_another_document_names_its_own_package(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The fragment holds a package of its own for the base model, saying
    what the base document's does, so a document that has none gets no
    reference to nothing."""
    isolate(tmp_path, monkeypatch)
    model = _project(tmp_path / "p", "finetune")
    fragment = tmp_path / "f.json"
    _loom(monkeypatch, "enrich", model, "-o", fragment)
    graph = _graph(fragment)
    (edge,) = (e for e in graph if e.get("relationshipType") == "descendantOf")
    (stub,) = (e for e in graph if e["type"] == "ai_AIPackage")
    assert edge["to"] == [stub["spdxId"]] and stub["name"] == "org/base"
    base = tmp_path / "base.json"
    _loom(monkeypatch, "model", model, "-o", base)
    (drawn,) = (e for e in _graph(base) if e.get("name") == "org/base")
    assert drawn["spdxId"] != stub["spdxId"]
    ignored = {"creationInfo", "originatedBy", "spdxId"}
    assert {k: v for k, v in stub.items() if k not in ignored} == {
        k: v for k, v in drawn.items() if k not in ignored
    }


@pytest.mark.parametrize("word", ["a; derivation: b", "x\n| Asserter: sbom-author"])
def test_a_hostile_word_is_one_escaped_part(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, word: str
) -> None:
    """The word is a card's text: it forges no second part of the comment
    (joined on ``"; "``) and no key of its claim."""
    isolate(tmp_path, monkeypatch)
    model = _project(tmp_path / "p", json.dumps(word))
    out = tmp_path / "out.json"
    _loom(monkeypatch, "model", model, "--enrich", "-o", out)
    ((_, _, comment), _) = _edges(out)
    assert comment.startswith("derivation: ") and "; " not in comment
    assert "\n" not in comment
    records = [json.loads(e.get("statement", "{}")) for e in _graph(out)]
    changes = [c for r in records for c in r.get("changes", [])]
    (change,) = (c for c in changes if c["field"] == "base_model_relation")
    assert change["after"] == " ".join(word.split())
    assert change["source"] == (
        "Source: README.md | Kind: card | Location: #/base_model_relation"
        " | Asserter: originator | Basis: declared"
    )
