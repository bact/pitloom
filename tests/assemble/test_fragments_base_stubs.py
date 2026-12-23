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

import itertools
import json
import struct
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from pitloom import __main__
from tests._author_routes import isolate
from tests._spdx3_validate import assert_spdx3_valid
from tests.extract.ai_model.gguf_builders import UINT32, gguf_file, kv, text_kv

pytestmark = pytest.mark.platform  # files written, read and merged

_HF = "https://huggingface.co"
_FT = "base_model_relation: finetune\n"
#: An edge: from, base model, its version, comment.
Edge = tuple[str, str, str, str]


class Model(NamedTuple):
    """A GGUF file named *name*, the base models it states, its card and
    the model it was converted from."""

    name: str
    bases: Sequence[dict[str, str]] = ()
    card: str = ""
    source: str = ""


def _project(folder: Path, models: Sequence[Model]) -> list[Path]:
    """A project of *models*, each in a folder of its own: their files."""
    files = []
    for at, model in enumerate(models):
        home = folder / "pk" / f"m{at}"
        home.mkdir(parents=True)
        pairs = [text_kv("general.name", model.name)]
        if model.bases:
            count = struct.pack("<I", len(model.bases))
            pairs.append(kv(b"general.base_model.count", UINT32, count))
        pairs += [
            text_kv(f"general.base_model.{i}.{key}", value)
            for i, entry in enumerate(model.bases)
            for key, value in entry.items()
        ]
        if model.source:
            pairs.append(text_kv("general.source.repo_url", model.source))
        path = home / f"f{at}.gguf"
        path.write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
        if model.card:
            card = f"---\n{model.card}---\n"
            (home / "README.md").write_text(card, encoding="utf-8")
        files.append(path)
    (folder / "pk" / "__init__.py").write_text("", encoding="utf-8")
    (folder / "pyproject.toml").write_text(
        '[project]\nname = "pk"\nversion = "1.0"\n'
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n',
        encoding="utf-8",
    )
    return files


def _loom(monkeypatch: pytest.MonkeyPatch, *argv: str | Path) -> None:
    monkeypatch.setattr(sys, "argv", ["loom", *map(str, argv)])
    assert __main__.main() == 0


def _graph(path: Path) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(path.read_text("utf-8"))["@graph"]
    return graph


def _edges(path: Path) -> list[Edge]:
    """The ``descendantOf`` edges of the SBOM at *path*."""
    graph = _graph(path)
    held = {e["spdxId"]: e for e in graph if "spdxId" in e}
    return sorted(
        (
            held[e["from"]]["name"],
            held[to]["name"],
            held[to].get("software_packageVersion", ""),
            e.get("comment", ""),
        )
        for e in graph
        if e.get("relationshipType") == "descendantOf"
        for to in e["to"]
    )


def _packages(path: Path) -> list[dict[str, Any]]:
    """The AI packages of the SBOM at *path*, each agent by its name (a
    merge unifies two of one name under the first's id)."""
    graph = _graph(path)
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    packages = [e for e in graph if e["type"] == "ai_AIPackage"]
    for package in packages:
        package.pop("creationInfo", None)
        made_by = package.get("originatedBy", [])
        package["originatedBy"] = [names[agent] for agent in made_by]
    return sorted(packages, key=lambda package: str(package["spdxId"]))


class _Merged(NamedTuple):
    """The base SBOM of a project and each merge of it with fragments."""

    base: Path
    merges: list[Path]


def _merged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    models: Sequence[Model],
    enriched: Sequence[int],
    *ids: str | Path,
) -> _Merged:
    """The project of *models* and the fragments of those at *enriched*,
    merged by ``loom merge`` in every order (and each fragment twice), and
    by ``[tool.pitloom.fragment]`` in both."""
    isolate(tmp_path, monkeypatch)
    root = tmp_path / "p"
    files = _project(root, models)
    if ids:
        _loom(monkeypatch, "id", "generate", root, *ids)
    base = tmp_path / "base.json"
    _loom(monkeypatch, "project", root, *ids, "-o", base)
    parts = [base]
    for at in enriched:
        part = tmp_path / f"part{at}.json"
        _loom(monkeypatch, "enrich", files[at], "--project-dir", root, *ids, "-o", part)
        parts.append(part)
    return _Merged(
        base,
        [
            *_loom_merges(tmp_path, monkeypatch, parts),
            *_project_merges(tmp_path, monkeypatch, parts[1:], *ids),
        ],
    )


def _loom_merges(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, parts: list[Path]
) -> list[Path]:
    """``loom merge`` of *parts*, a base SBOM and its fragments."""
    merges = []
    orders = [*itertools.permutations(parts), (*parts, *parts[1:])]
    for number, order in enumerate(orders):
        folder = tmp_path / f"in{number}"
        folder.mkdir()
        for place, part in enumerate(order):
            (folder / f"{place}.json").write_bytes(part.read_bytes())
        merges.append(tmp_path / f"merged{number}.json")
        _loom(monkeypatch, "merge", folder, "-o", merges[-1])
    return merges


def _project_merges(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, parts: list[Path], *ids: str | Path
) -> list[Path]:
    """The project's SBOM with the fragments *parts* configured."""
    merges = []
    root = tmp_path / "p"
    table = root / "pyproject.toml"
    plain = table.read_text(encoding="utf-8")
    for number, listed_parts in enumerate((parts, parts[::-1])):
        for part in listed_parts:
            (root / part.name).write_bytes(part.read_bytes())
        listed = json.dumps([part.name for part in listed_parts])
        text = f"{plain}[tool.pitloom.fragment]\nfiles = {listed}\n"
        table.write_text(text, encoding="utf-8")
        merges.append(tmp_path / f"project{number}.json")
        _loom(monkeypatch, "project", root, *ids, "-o", merges[-1])
    return merges


def _related(base: Path, *owners: str) -> list[Edge]:
    """The edges of *base*, the last of each of *owners* related."""
    edges = _edges(base)
    for owner in owners:
        at = max(i for i, edge in enumerate(edges) if edge[0] == owner)
        edges[at] = (*edges[at][:3], "derivation: finetune")
    return edges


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
        Model("b", [{"repo_url": f"{_HF}/org/base"}], _FT),
    ),
    "a-shared-stub-named-by-another": (
        Model("a", [{"repo_url": f"{_HF}/org/base-x"}]),
        Model("b", [{"name": "Base X", "organization": "Org"}], _FT),
    ),
    "one-of-several-bases": (
        Model("a", [{"name": "Llama"}, {"name": "Other"}]),
        Model(
            "b",
            [{"repo_url": f"{_HF}/org/x"}, {"name": "Llama"}],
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
    base, merges = _merged(tmp_path, monkeypatch, models, [at], *ids)
    for merged in merges:
        assert _edges(merged) == _related(base, "b"), merged.name
        assert _packages(merged) == _packages(base), merged.name
    assert_spdx3_valid(merges[0])


def test_the_fragments_of_two_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("gguf")
    models = (_LLAMAS[0]._replace(card=_FT), _LLAMAS[1])
    base, merges = _merged(tmp_path, monkeypatch, models, [0, 1])
    for merged in merges:
        assert _edges(merged) == _related(base, "a", "b"), merged.name
        assert _packages(merged) == _packages(base), merged.name


def test_a_root_that_is_a_joined_stub_is_the_package_it_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("gguf")
    isolate(tmp_path, monkeypatch)
    path = _project(tmp_path / "p", [_LLAMAS[1]])[0]
    parts = tmp_path / "parts"
    parts.mkdir()
    _loom(monkeypatch, "model", path, "-o", parts / "a.json")
    _loom(monkeypatch, "enrich", path, "-o", parts / "b.json")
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
    _loom(monkeypatch, "merge", parts, "-o", tmp_path / "m.json")
    (base,) = (p for p in _packages(parts / "a.json") if p["name"] == "Llama")
    (merged,) = (e for e in _graph(tmp_path / "m.json") if e["type"] == "SpdxDocument")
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
    held = _project(tmp_path / "one", [Model("b", drawn)])
    other = _project(tmp_path / "other", [_LLAMAS[1]._replace(name="c", card="")])
    stated = _project(tmp_path / "two", [_LLAMAS[1]])
    parts = tmp_path / "parts"
    parts.mkdir()
    _loom(monkeypatch, "model", held[0], "-o", parts / "a.json")
    _loom(monkeypatch, "model", other[0], "-o", parts / "c.json")
    _loom(monkeypatch, "enrich", stated[0], "-o", parts / "b.json")
    text = (parts / "a.json").read_text("utf-8")
    for at, name in enumerate(names):
        text = text.replace(f'"name":"Base {at}"', f'"name":"{name}"')
    (model,) = (e["spdxId"] for e in json.loads(text)["@graph"] if e.get("name") == "b")
    part = _graph(parts / "b.json")
    (at_base,) = (e for e in part if e.get("relationshipType") == "descendantOf")
    (parts / "a.json").write_text(text.replace(model, at_base["from"]), "utf-8")
    merged = tmp_path / "merged.json"
    _loom(monkeypatch, "merge", parts, "-o", merged)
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
    assert _edges(merged) == sorted(
        [
            ("b", "Llama", "2", "derivation: finetune"),
            *(("b", name, "2", "") for name in names),
            ("c", "Llama", "2", ""),
        ]
    )
    (stub,) = (e for e in part if e["type"] == "ai_AIPackage")
    assert stub["spdxId"] in {package["spdxId"] for package in _packages(merged)}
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
    model = Model("m", [], card, f"{_HF}/org/src")
    path = _project(tmp_path / "p", [model])[0]
    folders = [tmp_path / "plain", tmp_path / "enriched"]
    for folder in folders:
        folder.mkdir()
        _loom(monkeypatch, "enrich", path, "-o", folder / "f.json")
    _loom(monkeypatch, "model", path, "-o", folders[0] / "b.json")
    _loom(monkeypatch, "model", path, "--enrich", "-o", folders[1] / "b.json")
    want = [
        ("m", "org/new", "", "derivation: finetune"),
        ("m", "org/src", "", "derivation: finetune, converted"),
    ]
    assert _edges(folders[1] / "b.json") == want
    for folder in folders:
        _loom(monkeypatch, "merge", folder, "-o", folder / "m.json")
        assert _edges(folder / "m.json") == want
        assert len(_packages(folder / "m.json")) == 3
