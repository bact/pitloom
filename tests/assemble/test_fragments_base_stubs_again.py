# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""A merged SBOM merged again with a fragment it holds, or with a later one
of the same model: no base model twice, and no relation of one base model
said of another. The fragment's elements have ids made of what they state,
and its base models are joined before any element is folded by its id.

See also: tests/assemble/test_fragments_base_stubs.py (one merge).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests._author_routes import isolate
from tests._spdx3_validate import assert_spdx3_valid

from ._base_model_projects import (
    HF,
    Model,
    edges,
    gguf_project,
    graph_of,
    loom,
    loom_merges,
    packages,
)

pytestmark = pytest.mark.platform  # files written, read and merged

_FINETUNE = "base_model: org/{}\nbase_model_relation: finetune\n"
_ADAPTER = "base_model: org/{}\nbase_model_relation: adapter\n"


@pytest.fixture(name="here")
def _here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    pytest.importorskip("gguf")
    isolate(tmp_path, monkeypatch)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    return tmp_path


def _bases(*names: str) -> list[dict[str, str]]:
    return [{"repo_url": f"{HF}/org/{name}"} for name in names]


def _copied(folder: Path, *files: Path) -> Path:
    folder.mkdir()
    for at, file in enumerate(files):
        (folder / f"{at}.json").write_bytes(file.read_bytes())
    return folder


def _stated(path: Path) -> bytes:
    """The SBOM at *path* less what the merge says of itself: its own
    elements, whose ids are made of the input files, a merged one too."""
    graph = graph_of(path)
    (own,) = {
        e["spdxId"].partition("#")[0] for e in graph if e["type"] == "SpdxDocument"
    }
    kept = [e for e in graph if not str(e.get("spdxId", own)).startswith(own)]
    assert any(e["type"] == "Relationship" for e in kept)
    return json.dumps(kept).encode()


# The kept relationship's id is the base's for some names, the fragment's
# for others.
@pytest.mark.parametrize("name", ["m", "chat-7b", "llm", "foo"])
def test_a_second_merge_is_the_first(
    here: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    card = _FINETUNE.format("base")
    path = gguf_project(here / "p", [Model(name, _bases("base"), card)])[0]
    parts = here / "parts"
    parts.mkdir()
    loom(monkeypatch, "model", path, "-o", parts / "base.json")
    loom(monkeypatch, "enrich", path, "-o", parts / "model-enrich.json")
    merged = parts / "sbom.json"
    loom(monkeypatch, "merge", parts, "-o", merged)
    first = _stated(merged)
    assert edges(merged) == [(name, "org/base", "", "derivation: finetune")]
    loom(monkeypatch, "merge", parts, "-o", merged)
    assert _stated(merged) == first
    for other in loom_merges(here, monkeypatch, [merged, parts / "model-enrich.json"]):
        assert edges(other) == edges(merged)
        assert packages(other) == packages(merged)


@pytest.mark.parametrize("registry", [False, True], ids=["minted", "registry"])
def test_the_fragments_of_two_models_merged_again(
    here: Path, monkeypatch: pytest.MonkeyPatch, registry: bool
) -> None:
    models = [
        Model("e", _bases("x", "y"), _FINETUNE.format("x")),
        Model("f", _bases("x"), _ADAPTER.format("x")),
    ]
    files = gguf_project(here / "p", models)
    ids = ("--id-registry", here / "reg.json") if registry else ()
    if registry:
        loom(monkeypatch, "id", "generate", here / "p", *ids)
    parts = [here / "base.json", here / "f0.json", here / "f1.json"]
    loom(monkeypatch, "project", here / "p", *ids, "-o", parts[0])
    for path, part in zip(files, parts[1:], strict=True):
        project = ("--project-dir", here / "p")
        loom(monkeypatch, "enrich", path, *project, *ids, "-o", part)
    want = [
        ("e", "org/x", "", "derivation: finetune"),
        ("e", "org/y", "", ""),
        ("f", "org/x", "", "derivation: adapter"),
    ]
    folder = _copied(here / "in", *parts)
    merged = folder / "sbom.json"
    loom(monkeypatch, "merge", folder, "-o", merged)
    first = _stated(merged)
    assert edges(merged) == want
    loom(monkeypatch, "merge", folder, "-o", merged)
    assert _stated(merged) == first
    again = _copied(here / "again", merged, parts[1])
    loom(monkeypatch, "merge", again, "-o", again / "m.json")
    assert edges(again / "m.json") == want
    assert packages(again / "m.json") == packages(merged)


def _two_cards(here: Path, monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """The SBOM of a model of two base models, and its fragments when its
    card names one of them, then the other."""
    path = gguf_project(here / "p", [Model("m", _bases("a", "b"))])[0]
    parts = [here / f"{name}.json" for name in ("base", "one", "two")]
    loom(monkeypatch, "model", path, "-o", parts[0])
    for part, card in zip(
        parts[1:], (_FINETUNE.format("a"), _ADAPTER.format("b")), strict=True
    ):
        text = f"---\n{card}---\n"
        (path.parent / "README.md").write_text(text, encoding="utf-8")
        loom(monkeypatch, "enrich", path, "-o", part)
    return parts


_TWO_CARDS = [
    ("m", "org/a", "", "derivation: finetune"),
    ("m", "org/b", "", "derivation: adapter"),
]


def _runs_on(path: Path) -> list[object]:
    """The base models an adapter of the SBOM at *path* needs at runtime."""
    graph = graph_of(path)
    names = {e.get("spdxId"): e.get("name") for e in graph}
    return [
        names[to]
        for e in graph
        if e.get("relationshipType") == "dependsOn"
        for to in e["to"]
    ]


def test_a_later_card_of_another_base_model(
    here: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Merged into the merged SBOM, or all at once, in every order; no id
    of one is the other's."""
    caplog.set_level("INFO", logger="pitloom")
    base, one, two = _two_cards(here, monkeypatch)
    both = loom_merges(here, monkeypatch, [base, one, two])
    folder = _copied(here / "first", base, one)
    loom(monkeypatch, "merge", folder, "-o", here / "merged.json")
    folder = _copied(here / "second", here / "merged.json", two)
    loom(monkeypatch, "merge", folder, "-o", here / "last.json")
    for merged in (here / "last.json", *both):
        assert edges(merged) == _TWO_CARDS, merged.name
        assert _runs_on(merged) == ["org/b"], merged.name
        assert len(packages(merged)) == 3, merged.name
    codes = {getattr(r, "pitloom_code", "") for r in caplog.records}
    assert "relationship-conflict" not in codes
    assert_spdx3_valid(here / "last.json")


def test_two_base_models_under_one_id_are_never_one_edge(
    here: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Fragments whose relationships are numbered, as another tool writes
    them: one id, two statements. Each is the project's under an id of its
    own, so no line says that two are kept."""
    caplog.set_level("INFO", logger="pitloom")
    parts = _two_cards(here, monkeypatch)
    for part in parts[1:]:
        for rel in graph_of(part):
            if rel.get("relationshipType") == "descendantOf":
                text = part.read_text("utf-8")
                numbered = f"{rel['spdxId'].partition('#')[0]}#Relationship-1"
                part.write_text(text.replace(rel["spdxId"], numbered), "utf-8")
    for merged in loom_merges(here, monkeypatch, parts):
        assert edges(merged) == _TWO_CARDS, merged.name
    codes = [getattr(r, "pitloom_code", "") for r in caplog.records]
    assert not {"relationship-conflict", "fragment-id-conflict"} & set(codes)


def test_one_edge_to_one_file_under_two_ids_is_one(
    here: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Two SBOMs give one relationship id to a described base model that
    unifies by its digest: the ends differ in spelling only."""
    caplog.set_level("INFO", logger="pitloom")
    models = [Model("org/base"), Model("m", _bases("base"))]
    gguf_project(here / "p", models)
    one = here / "one.json"
    loom(monkeypatch, "project", here / "p", "-o", one)
    (real,) = (p["spdxId"] for p in packages(one) if p["name"] == "org/base")
    other = here / "other.json"
    text = one.read_text("utf-8")
    other.write_text(text.replace(real, f"{real}0"), "utf-8")
    for merged in loom_merges(here, monkeypatch, [one, other]):
        assert edges(merged) == [("m", "org/base", "", "")]
    codes = {getattr(r, "pitloom_code", "") for r in caplog.records}
    assert "relationship-conflict" not in codes
