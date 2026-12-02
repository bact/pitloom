# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's base models, model family and fine-tuning datasets on every
route that reads a local model with its card: ``loom model --enrich``,
``generate_model_sbom(enrich=True)``, a project scan (CLI and library) and
``loom enrich`` (a fragment); a GGUF file's own lineage through ``loom
model``. Each SBOM (not the fragment, which names the base SBOM's model
package) is schema-valid; none names a temporary path; one run twice is
byte-identical.

See also: :mod:`tests.assemble.test_ai_lineage` (assembly) and
:mod:`tests.assemble.test_enrich_readme_lineage` (the card).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from pitloom import __main__
from pitloom.assemble import generate_model_sbom, generate_project_sbom
from tests._author_routes import CREATED, isolate
from tests._model_fixtures import make_hf_folder
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform

_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"
"""
_GGUF = (
    Path(__file__).parent
    / "fixtures"
    / "aimodels"
    / "gguf-lineage"
    / "lineage-metadata-only.gguf"
)


class _Lineage(NamedTuple):
    """What an SBOM says of one model's lineage."""

    bases: list[tuple[str, str | None]]  # (base package name, comment)
    datasets: list[tuple[str, str, str | None]]  # (type, name, comment)
    family: list[str]


_FINETUNE = "base_model_relation:finetune"
_ROLE = "dataset_role:finetunedOn"
_CARD = _Lineage(
    [("distilbert/distilgpt2", _FINETUNE), ("openai-community/gpt2", _FINETUNE)],
    [("trainedOn", "roneneldan/TinyStories", _ROLE), ("trainedOn", "wikitext", _ROLE)],
    ["gpt2"],
)


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    isolate(tmp_path, monkeypatch)


def _lineage(sbom: str) -> _Lineage:
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    by_id = {e["spdxId"]: e for e in graph if "spdxId" in e}
    rels = [e for e in graph if e["type"] == "Relationship"]
    bases = sorted(
        (by_id[r["to"][0]]["name"], r.get("comment"))
        for r in rels
        if r["relationshipType"] == "descendantOf"
    )
    datasets = sorted(
        (r["relationshipType"], by_id[r["to"][0]]["name"], r.get("comment"))
        for r in rels
        if by_id.get(r["to"][0], {}).get("type") == "dataset_DatasetPackage"
    )
    family = [
        h["value"]
        for e in graph
        if e["type"] == "ai_AIPackage"
        for h in e.get("ai_hyperparameter", [])
        if h["key"] == "model_family"
    ]
    return _Lineage(bases, datasets, family)


def _run(mp: pytest.MonkeyPatch, base: Path, *args: str | Path) -> str:
    out = base / "out.json"
    mp.setattr(sys, "argv", ["loom", *map(str, args), "-o", str(out)])
    assert __main__.main() == 0
    return out.read_text(encoding="utf-8")


def _folder(base: Path) -> Path:
    return make_hf_folder(base / "hf") / "model.safetensors"


def _project(base: Path) -> Path:
    project = base / "demo"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_bytes(b"")
    (project / "pyproject.toml").write_bytes(_PYPROJECT.encode())
    make_hf_folder(project / "demo" / "model")
    return project


_Route = Callable[[Path, pytest.MonkeyPatch], str]

#: route -> (build the SBOM, what it says)
_ROUTES: dict[str, tuple[_Route, _Lineage]] = {
    "cli-model": (lambda b, mp: _run(mp, b, "model", _folder(b), "--enrich"), _CARD),
    "lib-model": (
        lambda b, _mp: generate_model_sbom(
            _folder(b), enrich=True, creation_metadata=CREATED
        ),
        _CARD,
    ),
    "cli-project": (
        lambda b, mp: _run(mp, b, "project", _project(b), "--offline", "--enrich"),
        _CARD,
    ),
    "lib-project": (
        lambda b, _mp: generate_project_sbom(
            _project(b), enrich=True, offline=True, creation_metadata=CREATED
        ),
        _CARD,
    ),
    # a fragment: what the card adds, the file's family is not in it
    "cli-enrich": (
        lambda b, mp: _run(mp, b, "enrich", _folder(b)),
        _CARD._replace(family=[]),
    ),
    "cli-model-gguf": (
        lambda b, mp: _run(mp, b, "model", shutil.copy(_GGUF, b / "m.gguf")),
        _Lineage(
            [("distilbert/distilgpt2", None), ("openai-community/gpt2", None)], [], []
        ),
    ),
}


@pytest.mark.parametrize("route", _ROUTES)
def test_lineage_on_every_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, route: str
) -> None:
    pytest.importorskip("safetensors")
    pytest.importorskip("gguf")
    run, expected = _ROUTES[route]
    sbom = run(tmp_path, monkeypatch)
    assert _lineage(sbom) == expected
    for spelling in (str(tmp_path), tmp_path.as_posix()):
        assert spelling not in sbom
        assert json.dumps(spelling)[1:-1] not in sbom  # as JSON escapes it
    if route != "cli-enrich":  # a fragment names the base SBOM's model package
        out = tmp_path / "check.json"
        out.write_text(sbom, encoding="utf-8")
        assert_spdx3_valid(out)


@pytest.mark.parametrize("route", ["cli-model", "cli-project", "cli-model-gguf"])
def test_a_route_is_byte_identical_when_run_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, route: str
) -> None:
    pytest.importorskip("safetensors")
    pytest.importorskip("gguf")
    run = _ROUTES[route][0]
    runs = []
    for label in ("first", "second"):
        base = tmp_path / label
        base.mkdir()
        runs.append(run(base, monkeypatch))
    assert "descendantOf" in runs[0]  # not vacuous: lineage is written
    assert runs[0] == runs[1]
