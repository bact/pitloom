# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a model was derived from its base models, on every surface that
draws a model's lineage: ``loom model --enrich`` and
``generate_model_sbom(enrich=True)`` (a GGUF file converted from one
repository, naming one base model, beside a card naming that one and
another, with the relation ``adapter``), an enrichment fragment merged
into the model's SBOM, a project's SBOM (library and Hatchling hook), a
Hub model; each SBOM valid SPDX 3 with every relation, and the same
bytes twice.

See also: :mod:`tests.assemble.test_model_derivations` (the rule) and
:mod:`tests.assemble.test_ai_base_models_routes` (one statement set on
every route).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import shutil
import struct
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.assemble.spdx3._document_model import build_model
from pitloom.core.ai_metadata import AiModelMetadata
from tests._author_routes import CREATED, isolate
from tests._model_fixtures import write_model_project
from tests._spdx3_validate import assert_spdx3_valid
from tests.extract.ai_model.gguf_builders import UINT32, gguf_file, kv, text_kv
from tests.extract.conftest import make_hook, staged_sbom
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

pytestmark = pytest.mark.platform  # files written, read and merged

_OWN = "acme/model"
_HUB = "https://huggingface.co"
_FRAGMENT = "field-not-recordable/fragment-relation"
_TAG = "model-field-conflict/base-relation-tag"
_REL = "Relationship"
_SCOPED = "LifecycleScopedRelationship"
_ADAPTER = "derivation: adapter"
_CONVERTED = "derivation: converted"

#: An edge: its type, from, relationship type, to, comment and scope.
Edge = tuple[str, str, str, tuple[str, ...], str | None, str | None]

#: The file's source: converted, a variant of it. The base both name: the
#: card's relation (adapter). The card's other base: adapter.
_ALL: list[Edge] = sorted(
    [
        (_REL, _OWN, "descendantOf", ("org/src",), _CONVERTED, None),
        (_REL, "org/src", "hasVariant", (_OWN,), None, None),
        (_REL, _OWN, "descendantOf", ("org/a",), _ADAPTER, None),
        (_SCOPED, _OWN, "dependsOn", ("org/a",), None, "runtime"),
        (_REL, _OWN, "descendantOf", ("org/b",), _ADAPTER, None),
        (_SCOPED, _OWN, "dependsOn", ("org/b",), None, "runtime"),
    ]
)
#: What the model file alone draws.
_FILE: list[Edge] = sorted(
    [
        (_REL, _OWN, "descendantOf", ("org/src",), _CONVERTED, None),
        (_REL, "org/src", "hasVariant", (_OWN,), None, None),
        (_REL, _OWN, "descendantOf", ("org/a",), None, None),
    ]
)


def _gguf(folder: Path) -> Path:
    pairs = [
        text_kv("general.name", _OWN),
        text_kv("general.architecture", "llama"),
        kv(b"general.base_model.count", UINT32, struct.pack("<I", 1)),
        text_kv("general.base_model.0.repo_url", f"{_HUB}/org/a"),
        text_kv("general.source.repo_url", f"{_HUB}/org/src"),
    ]
    path = folder / "m.gguf"
    path.write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    return path


def _card(folder: Path) -> None:
    (folder / "README.md").write_bytes(
        b"---\nbase_model:\n  - org/a\n  - org/b\nbase_model_relation: adapter\n---\n"
    )


def _edges(text: str) -> list[Edge]:
    graph: list[dict[str, Any]] = json.loads(text)["@graph"]
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    return sorted(
        (
            str(e["type"]),
            str(names.get(e["from"], _OWN)),
            str(e["relationshipType"]),
            tuple(str(names.get(t, _OWN)) for t in e["to"]),
            e.get("comment"),
            e.get("scope"),
        )
        for e in graph
        if e.get("relationshipType") in ("descendantOf", "dependsOn", "hasVariant")
    )


def _loom(monkeypatch: pytest.MonkeyPatch, *argv: str) -> None:
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    assert __main__.main() == 0


def _said(caplog: pytest.LogCaptureFixture, code: str) -> list[str]:
    return [
        r.getMessage() for r in caplog.records if getattr(r, "pitloom_code", "") == code
    ]


def test_the_cli_and_the_library_draw_each_relation_alike(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    isolate(tmp_path, monkeypatch)
    _gguf(tmp_path)
    _card(tmp_path)
    _loom(monkeypatch, "model", "m.gguf", "--enrich", "-o", "cli.json")
    assert _edges((tmp_path / "cli.json").read_text("utf-8")) == _ALL
    assert_spdx3_valid(tmp_path / "cli.json")
    first, again = (
        generate_model_sbom(tmp_path / "m.gguf", enrich=True, creation_metadata=CREATED)
        for _ in range(2)
    )
    assert _edges(first) == _ALL
    assert first == again


def test_a_fragment_cannot_add_the_card_s_relation_to_a_held_base(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The base document drew the file's base with no relation; the
    fragment draws the card's other base with its relation and says
    (once) what it cannot add to the held one."""
    isolate(tmp_path, monkeypatch)
    _gguf(tmp_path)
    _card(tmp_path)
    (tmp_path / "fr").mkdir()
    caplog.set_level(logging.INFO, logger="pitloom")
    _loom(monkeypatch, "model", "m.gguf", "-o", "fr/base.json")
    assert _edges((tmp_path / "fr" / "base.json").read_text("utf-8")) == _FILE
    assert not _said(caplog, _FRAGMENT)
    _loom(monkeypatch, "enrich", "m.gguf", "-o", "fr/frag.json")
    (line,) = _said(caplog, _FRAGMENT)
    assert f"base model {_HUB}/org/a, which the model file states" in line
    assert line.endswith("loom model --enrich records it")
    _loom(monkeypatch, "merge", "fr", "-o", "merged.json")
    merged = _edges((tmp_path / "merged.json").read_text("utf-8"))
    assert merged == sorted([*_FILE, *(e for e in _ALL if "org/b" in e[3])])
    assert_spdx3_valid(tmp_path / "merged.json")


@pytest.mark.parametrize("surface", ["library", "hook"])
def test_a_project_s_model_draws_its_conversion(surface: str, tmp_path: Path) -> None:
    project = write_model_project(tmp_path / "proj", [])
    _gguf(project / "demo")
    out = tmp_path / "out.json"
    if surface == "library":
        generate_project_sbom(project, output_path=out, offline=True)
    else:
        build_data: dict[str, Any] = {}
        hook = make_hook(str(project), {})
        hook.initialize("standard", build_data)
        staged = staged_sbom(build_data)
        assert staged is not None
        shutil.copyfile(staged, out)
        hook.finalize("standard", build_data, "")
    assert _edges(out.read_text("utf-8")) == _FILE


def test_every_relation_word_is_valid_spdx(tmp_path: Path) -> None:
    words = ("finetune", "adapter", "quantized", "merge", "converted", "other")
    model = AiModelMetadata(
        name=_OWN,
        base_models=[f"org/{word}" for word in words],
        base_model_relations_at={i: (word,) for i, word in enumerate(words)},
    )
    out = tmp_path / "out.json"
    out.write_text(build_model(model, CREATED).to_json(), "utf-8")
    edges = _edges(out.read_text("utf-8"))
    assert {e[4] for e in edges if e[2] == "descendantOf"} == {
        f"derivation: {word}" for word in words
    }
    assert_spdx3_valid(out)


def test_a_hub_tag_naming_no_stated_base_is_said_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    tags = ["base_model:finetune:org/old", "base_model:quantized:org/older"]
    caplog.set_level(logging.INFO, logger="pitloom")
    with _patch_hf_calls(
        card_data={"base_model": "org/new"},
        hub_info={"id": _OWN, "author": "acme", "tags": tags},
    ):
        text = generate_model_sbom(_OWN, creation_metadata=CREATED)
    assert _edges(text) == [(_REL, _OWN, "descendantOf", ("org/new",), None, None)]
    (line,) = _said(caplog, _TAG)
    assert "2 Hub relation tag(s) name no base model" in line
    assert "the first org/old" in line
