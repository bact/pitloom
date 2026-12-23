# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""Projects of GGUF models with a base model, their enrichment fragments
and every merge of them, through the CLI: for
tests/assemble/test_fragments_base_stubs*.py.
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
from tests.extract.ai_model.gguf_builders import UINT32, gguf_file, kv, text_kv

HF = "https://huggingface.co"
#: An edge: from, base model, its version, comment.
Edge = tuple[str, str, str, str]


class Model(NamedTuple):
    """A GGUF file named *name*, the base models it states, its card and
    the model it was converted from."""

    name: str
    bases: Sequence[dict[str, str]] = ()
    card: str = ""
    source: str = ""


def gguf_project(folder: Path, models: Sequence[Model]) -> list[Path]:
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


def loom(monkeypatch: pytest.MonkeyPatch, *argv: str | Path) -> None:
    monkeypatch.setattr(sys, "argv", ["loom", *map(str, argv)])
    assert __main__.main() == 0


def graph_of(path: Path) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(path.read_text("utf-8"))["@graph"]
    return graph


def edges(path: Path) -> list[Edge]:
    """The ``descendantOf`` edges of the SBOM at *path*."""
    graph = graph_of(path)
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


def packages(path: Path) -> list[dict[str, Any]]:
    """The AI packages of the SBOM at *path*, each agent by its name (a
    merge unifies two of one name under the first's id)."""
    graph = graph_of(path)
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    found = [e for e in graph if e["type"] == "ai_AIPackage"]
    for package in found:
        package.pop("creationInfo", None)
        made_by = package.get("originatedBy", [])
        package["originatedBy"] = [names[agent] for agent in made_by]
    return sorted(found, key=lambda package: str(package["spdxId"]))


class Merged(NamedTuple):
    """The base SBOM of a project and each merge of it with fragments."""

    base: Path
    merges: list[Path]


def merge_all(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    models: Sequence[Model],
    enriched: Sequence[int],
    *ids: str | Path,
) -> Merged:
    """The project of *models* and the fragments of those at *enriched*,
    merged by ``loom merge`` in every order (and each fragment twice), and
    by ``[tool.pitloom.fragment]`` in both."""
    isolate(tmp_path, monkeypatch)
    root = tmp_path / "p"
    files = gguf_project(root, models)
    if ids:
        loom(monkeypatch, "id", "generate", root, *ids)
    base = tmp_path / "base.json"
    loom(monkeypatch, "project", root, *ids, "-o", base)
    parts = [base]
    for at in enriched:
        part = tmp_path / f"part{at}.json"
        loom(monkeypatch, "enrich", files[at], "--project-dir", root, *ids, "-o", part)
        parts.append(part)
    return Merged(
        base,
        [
            *loom_merges(tmp_path, monkeypatch, parts),
            *project_merges(tmp_path, monkeypatch, parts[1:], *ids),
        ],
    )


def loom_merges(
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
        loom(monkeypatch, "merge", folder, "-o", merges[-1])
    return merges


def project_merges(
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
        loom(monkeypatch, "project", root, *ids, "-o", merges[-1])
    return merges
