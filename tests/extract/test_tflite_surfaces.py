# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A TensorFlow Lite model on every surface: ``loom model FILE``, ``loom
model DIR``, the library's model route, a project scan (``loom project``,
the library, the Hatchling hook) and a wheel. Each reads it (no library, no
gate) with the same facts; beside ``model.safetensors`` and a Hugging Face
config, a ``model.tflite`` is its own package linked by ``hasVariant``
(choice B4), a differently named one its own package with no link. The SBOM
is schema-valid, names no temporary path, and is the same bytes twice.

See also: tests/extract/ai_model/test_tflite.py (the facts) and
tests/extract/test_sidecar_only_surfaces.py (a file that does not parse).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.core.ai_metadata import AiModelFormat
from tests._loom_child import run_loom
from tests._model_fixtures import fixture_path, make_hf_folder, write_model_project
from tests._path_leak import assert_no_path
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform

_TFLITE = fixture_path(AiModelFormat.TFLITE)  # hello_world_float.tflite
_SURFACES = ["cli-model", "cli-folder", "library-model", "project", "hook", "wheel"]
_SCANS = ["cli-project", "project", "hook", "wheel"]
_VARIANT = (
    "Inferred, not measured: the tflite file is another serialisation of the "
    "model of the safetensors file; basis: same directory, whose config.json "
    "is a Hugging Face model config, each format met once there, and file "
    "names alike (one stem, or both Hugging Face conventional weight file "
    "names)"
)


def _graph(path: Path) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["@graph"]
    return graph


def _packages(graph: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The AI packages, by the file name their package URL names."""
    return {
        e["software_packageUrl"].split("/", 1)[1].split("?", 1)[0]: e
        for e in graph
        if e.get("type") == "ai_AIPackage"
    }


def _hook_sbom(project: Path, out: Path) -> None:
    build_data: dict[str, Any] = {}
    hook = make_hook(str(project), {})
    hook.initialize("standard", build_data)
    staged = staged_sbom(build_data)
    assert staged is not None
    shutil.copyfile(staged, out)
    hook.finalize("standard", build_data, "")


def _write(surface: str, tmp_path: Path, folder: dict[str, Path]) -> Path:
    """The SBOM *surface* writes for a folder holding the files *folder*
    (name: source); a project's under ``demo/``."""
    out = tmp_path / "out.spdx3.json"
    staged = tmp_path / "staged"
    staged.mkdir(parents=True, exist_ok=True)
    for name, source in folder.items():
        shutil.copyfile(source, staged / name)
    if surface in ("cli-model", "cli-folder", "library-model"):
        target = staged if surface == "cli-folder" else staged / next(iter(folder))
        if surface == "library-model":
            generate_model_sbom(target, output_path=out)
        else:
            done = run_loom(["model", str(target), "-o", str(out)], tmp_path)
            assert done.returncode == 0, done.stderr
    elif surface == "wheel":
        members = {f"demo/{p.name}": p.read_bytes() for p in sorted(staged.iterdir())}
        generate_wheel_sbom(
            write_model_wheel(tmp_path / "dist", members), output_path=out
        )
    else:
        project = write_model_project(tmp_path / "proj", [])
        for path in staged.iterdir():
            shutil.copyfile(path, project / "demo" / path.name)
        if surface == "cli-project":
            done = run_loom(["project", str(project), "-o", str(out)], tmp_path)
            assert done.returncode == 0, done.stderr
        elif surface == "project":
            generate_project_sbom(project, output_path=out, offline=True)
        else:
            _hook_sbom(project, out)
    return out


@pytest.mark.parametrize("surface", _SURFACES)
def test_every_surface_reads_a_tflite_model_alike(tmp_path: Path, surface: str) -> None:
    out = _write(surface, tmp_path, {"m.tflite": _TFLITE})
    text = out.read_text(encoding="utf-8")
    packages = _packages(_graph(out))
    [package] = [p for name, p in packages.items() if name.endswith("m.tflite")]
    assert package["name"] == "m"
    hyper = {e["key"]: e["value"] for e in package["ai_hyperparameter"]}
    assert hyper["parameters"] == "321"
    io = json.loads(package["ai_informationAboutApplication"])
    assert io["inputs"][0]["shape"] == [1, 1]
    assert "reader-missing" not in package["comment"]
    assert "Field: buffers holding data" in package["comment"]
    assert_no_path(tmp_path, text)
    assert_spdx3_valid(out)


def _hf_write(surface: str, tmp_path: Path, tflite_name: str) -> Path:
    """The SBOM *surface* writes for a Hugging Face folder
    (``model.safetensors``, ``config.json``, the tokenizer files) holding
    the TensorFlow Lite fixture as *tflite_name*."""
    hf = make_hf_folder(tmp_path / "hf-src")
    shutil.copyfile(_TFLITE, hf / tflite_name)
    files = {p.name: p for p in sorted(hf.iterdir())}
    return _write(surface, tmp_path, files)


def _variants(graph: list[dict[str, Any]]) -> list[tuple[str, str, str]]:
    names = {
        e["spdxId"]: e["software_packageUrl"].split("/", 1)[1].split("?", 1)[0]
        for e in graph
        if e.get("type") == "ai_AIPackage"
    }
    return [
        (names[e["from"]], names[e["to"][0]], e.get("comment", ""))
        for e in graph
        if e.get("type") == "Relationship" and e.get("relationshipType") == "hasVariant"
    ]


@pytest.mark.parametrize("surface", _SCANS)
def test_a_model_tflite_beside_model_safetensors_is_its_variant(
    tmp_path: Path, surface: str
) -> None:
    out = _hf_write(surface, tmp_path, "model.tflite")
    graph = _graph(out)
    assert sorted(name.rsplit("/", 1)[-1] for name in _packages(graph)) == [
        "model.safetensors",
        "model.tflite",
    ]
    [(primary, variant, comment)] = _variants(graph)
    assert primary.endswith("model.safetensors") and variant.endswith("model.tflite")
    assert comment == _VARIANT
    assert_spdx3_valid(out)


@pytest.mark.parametrize("surface", ["project", "wheel"])
def test_a_differently_named_tflite_is_its_own_model_with_no_link(
    tmp_path: Path, surface: str
) -> None:
    out = _hf_write(surface, tmp_path, "mobilebert.tflite")
    graph = _graph(out)
    assert len(_packages(graph)) == 2
    assert _variants(graph) == []


def test_loom_model_on_the_folder_reads_its_safetensors_and_names_the_tflite(
    tmp_path: Path,
) -> None:
    """``loom model DIR``: the folder's model file Pitloom finds by its name
    is read, as before; a ``.tflite`` (no suffix of its own, choice B3) is a
    model of its own, said and not listed."""
    hf = make_hf_folder(tmp_path / "hf")
    shutil.copyfile(_TFLITE, hf / "model.tflite")
    out = tmp_path / "out.json"
    done = run_loom(["model", str(hf), "-o", str(out)], tmp_path)
    assert done.returncode == 0, done.stderr
    assert list(_packages(_graph(out))) == ["model.safetensors"]
    assert (
        b"INFO: FILE=model.safetensors: read as its directory's model; 1 other "
        b"model(s) there, of a format Pitloom knows by its content (model.tflite), "
        b"are models of their own and not listed [target-ambiguous]"
    ) in done.stderr


@pytest.mark.parametrize("surface", ["cli-model", "project", "wheel"])
def test_the_same_input_gives_the_same_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, surface: str
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    files = {"m.tflite": _TFLITE}
    first = _write(surface, tmp_path / "one", files).read_bytes()
    second = _write(surface, tmp_path / "two", files).read_bytes()
    assert first == second
    assert b"2023-11-14T22:13:20Z" in first  # the pinned time: not vacuous
