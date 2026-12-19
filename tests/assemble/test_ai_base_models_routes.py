# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One model's base models drawn the same on both routes of an enrichment:
``loom model --enrich`` and ``loom model``, ``loom enrich``, ``loom merge``
give one package and one ``descendantOf`` per base model, a card spelling
a base the model file names otherwise included.

See also: :mod:`tests.assemble.test_ai_base_models_several` (the drawing)
and :mod:`tests.enrich.test_readme_base_models` (what a card adds).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from tests._author_routes import isolate
from tests.extract.ai_model.gguf_builders import UINT32, gguf_file, kv
from tests.extract.ai_model.gguf_builders import text_kv as _text

pytestmark = pytest.mark.platform  # files written, read and merged

_HUB = "https://huggingface.co/Org/A"


def _model(folder: Path, entries: list[tuple[str, str]], card: str | None) -> None:
    count = struct.pack("<I", len(entries))
    pairs = [
        kv(b"general.base_model.count", UINT32, count),
        _text("general.name", "ft"),
        _text("general.architecture", "llama"),
    ]
    pairs += [
        _text(f"general.base_model.{i}.{field}", value)
        for i, (field, value) in enumerate(entries)
    ]
    (folder / "m.gguf").write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    if card is not None:
        (folder / "README.md").write_text(f"---\n{card}---\n", encoding="utf-8")


def _loom(monkeypatch: pytest.MonkeyPatch, *argv: str) -> None:
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    assert __main__.main() == 0


def _lineage(path: Path) -> tuple[Counter[str], Counter[str]]:
    """The names of the base model packages, and of the targets of the
    ``descendantOf`` relationships, with how many of each."""
    graph: list[dict[str, Any]] = json.loads(path.read_text("utf-8"))["@graph"]
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    packages = Counter(
        str(e["name"])
        for e in graph
        if e.get("type") == "ai_AIPackage" and e.get("name") != "ft"
    )
    edges = Counter(
        str(names.get(target))
        for e in graph
        if e.get("relationshipType") == "descendantOf"
        for target in e["to"]
    )
    return packages, edges


@pytest.mark.parametrize(
    ("entries", "card", "bases"),
    [
        ([("repo_url", _HUB)], "base_model: [Org/A, org/b]\n", ["Org/A", "org/b"]),
        ([("repo_url", _HUB)], None, ["Org/A"]),
        ([("name", "Gpt2")], "base_model: [gpt2, org/b]\n", ["Gpt2", "org/b"]),
        (
            [("name", "Org/A")],
            "base_model: [org/a, org/b]\n",
            ["Org/A", "org/a", "org/b"],
        ),
    ],
    ids=["url-and-id", "url-only", "written-name", "name-no-id"],
)
def test_both_routes_draw_each_base_model_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    entries: list[tuple[str, str]],
    card: str | None,
    bases: list[str],
) -> None:
    isolate(tmp_path, monkeypatch)
    _model(tmp_path, entries, card)
    (tmp_path / "fr").mkdir()
    _loom(monkeypatch, "model", "m.gguf", "--enrich", "-o", "full.json")
    _loom(monkeypatch, "model", "m.gguf", "-o", "fr/base.json")
    _loom(monkeypatch, "enrich", "m.gguf", "-o", "fr/frag.json")
    _loom(monkeypatch, "merge", "fr", "-o", "merged.json")
    each_once = Counter(bases)
    assert _lineage(tmp_path / "full.json") == (each_once, each_once)
    assert _lineage(tmp_path / "merged.json") == (each_once, each_once)
