# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's provenance or enrichment Annotation statement written with a
bidi control escaped is named ``statement`` in that model's ``text-unsafe``
warning, and in no other model's, on every route that reads models: a
project directory (``loom project``, the library API, the Hatchling build
hook's real ``initialize()``) and ``loom model --enrich``.

See also: tests/assemble/test_annotation_statement_display.py (the escape
itself and each provenance format), tests/assemble/test_display_text_related.py
(a licence two models share).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import re
import struct
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from tests._author_routes import CREATED, hook_sbom, isolate
from tests.warning_helpers import logged_warnings

pytestmark = pytest.mark.platform

_RLO = "\u202e"
_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"

[tool.pitloom]
enrich = true
"""
#: A model card naming a dataset with U+202E: the enrichment statement's
#: ``changes`` hold it.
_CARD = '---\ndatasets: ["o/d\\u202Es"]\n---\n'


def _safetensors(path: Path, key: str) -> None:
    """A safetensors file whose ``__metadata__`` holds *key*."""
    header = {
        "__metadata__": {key: "v", "license": "MIT"},
        "t": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]},
    }
    blob = json.dumps(header).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<Q", len(blob)) + blob + bytes(4))


def _project(base: Path) -> Path:
    """Model ``a`` holds a metadata key with U+202E (its ``fields``
    statement); model ``b`` a plain key and a card naming a dataset with
    U+202E (its enrichment statement). Both state ``MIT``: one licence."""
    project = base / "proj"
    (project / "src" / "demo").mkdir(parents=True)
    (project / "pyproject.toml").write_text(_PYPROJECT, encoding="utf-8")
    (project / "src" / "demo" / "__init__.py").write_text("", encoding="utf-8")
    models = project / "src" / "demo" / "models"
    _safetensors(models / "a" / "m.safetensors", f"k{_RLO}x")
    _safetensors(models / "b" / "m.safetensors", "kx")
    (models / "b" / "README.md").write_text(_CARD, encoding="utf-8")
    return project


def _cli(argv: list[str], monkeypatch: pytest.MonkeyPatch, out: Path) -> str:
    monkeypatch.setattr(sys, "argv", ["loom", *argv, "-o", str(out)])
    assert __main__.main() == 0
    return out.read_text(encoding="utf-8")


_Route = Callable[[Path, pytest.MonkeyPatch], str]
_ROUTES: dict[str, _Route] = {
    "cli": lambda p, mp: _cli(["project", str(p), "--offline"], mp, p.parent / "o"),
    "library": lambda p, _: generate_project_sbom(
        p, creation_metadata=CREATED, offline=True
    ),
    "hook": lambda p, _: hook_sbom(p),
}


#: The model's directory in a warning's ``FILE=`` (either separator).
_MODEL_DIR = re.compile(r"models[/\\](\w)[/\\]")


def _named(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Each ``text-unsafe`` warning as ``<model dir>: <properties>``."""
    return [
        f"{found[1]}: {m.rsplit(' in ', 1)[1]}"
        for m in logged_warnings(caplog)
        if "bidi control" in m and (found := _MODEL_DIR.search(m))
    ]


@pytest.mark.parametrize("route", list(_ROUTES))
def test_each_project_model_names_its_own_statement(
    route: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    sbom = _ROUTES[route](_project(tmp_path), monkeypatch)
    statements = [
        e["statement"]
        for e in json.loads(sbom)["@graph"]
        if "provenance/" in e.get("statement", "") and "\\\\u202e" in e["statement"]
    ]
    assert len(statements) == 2  # not vacuous: a's fields, b's enrichment
    assert _named(caplog) == ["a: comment, statement", "b: dataset name, statement"]


def test_loom_model_enrich_names_the_enrichment_statement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    model = tmp_path / "models" / "b" / "m.safetensors"
    _safetensors(model, "kx")
    (model.parent / "README.md").write_text(_CARD, encoding="utf-8")
    _cli(["model", str(model), "--enrich"], monkeypatch, tmp_path / "o")
    assert _named(caplog) == ["b: dataset name, statement"]
