# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A TensorFlow Lite model on every surface: ``loom model FILE``, ``loom
model DIR``, the library's model route, a project scan (``loom project``,
the library, the Hatchling hook) and a wheel. Each reads it (no library, no
gate) with the same facts; beside ``model.safetensors`` and a Hugging Face
config, a scan lists a ``model.tflite`` as its own package linked by
``hasVariant`` (choice B4), a differently named one as its own package with
no link, while ``loom model`` (a file or the folder, CLI or library), whose
SBOM lists one model, lists it as a file of that model, not read, as it did
before Pitloom read the format (choice B11). The SBOM is schema-valid, names
no temporary path, and is the same bytes twice.

See also: tests/extract/ai_model/test_tflite.py (the facts) and
tests/extract/test_sidecar_only_surfaces.py (a file that does not parse).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import json
import os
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
from pitloom.extract.model_target import model_files_in, read_model_file
from tests._loom_child import run_loom
from tests._model_fixtures import (
    TFLITE_UNREADABLE,
    fixture_path,
    make_hf_folder,
    write_model_project,
)
from tests._path_leak import assert_no_path
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom
from tests.extract.model_grouping._grouping_fixtures import hf_folder, scan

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


#: The comment of a ``.tflite`` listed, not read, in an SBOM of one model.
_LISTED = (
    "Another serialisation of the model, format tflite, a format Pitloom reads, "
    "not read in this single-model SBOM (name this file on its own to read it); "
    "recognised by TFL3 at byte offset 4 (measured)"
)
#: The line ``loom model`` says of it.
_LISTED_LINE = (
    b"model.safetensors: 1 other serialisation(s) of this model "
    b"beside it, not read here (tflite); listed as files of its package; name "
    b"one to list it as its own model [serialization-ambiguous]"
    # The line ends there: stderr ends a line as the platform does.
) + os.linesep.encode("ascii")


@pytest.mark.parametrize("readable", [True, False], ids=["parses", "does-not-parse"])
@pytest.mark.parametrize(
    "surface", ["cli-file", "cli-folder", "library-file", "library-folder"]
)
def test_loom_model_lists_a_tflite_beside_its_model_as_a_file_of_it(
    tmp_path: Path, surface: str, readable: bool
) -> None:
    """``loom model`` on ``model.safetensors`` or its folder: one package,
    and the ``model.tflite`` beside it a file it ``contains``, with its
    digests, in the companion series, as before the reader. It is not read,
    so one that does not parse says nothing either."""
    hf = make_hf_folder(tmp_path / "hf")
    source = _TFLITE if readable else TFLITE_UNREADABLE
    shutil.copyfile(source, hf / "model.tflite")
    target = hf if surface.endswith("folder") else hf / "model.safetensors"
    out = tmp_path / "out.json"
    if surface.startswith("library"):
        generate_model_sbom(target, output_path=out)
    else:
        done = run_loom(["model", str(target), "-o", str(out)], tmp_path)
        assert done.returncode == 0, done.stderr
        assert _LISTED_LINE in done.stderr
        assert b"WARNING" not in done.stderr
        assert b"target-ambiguous]" not in done.stderr.replace(
            b"the one AI model file; reading it [target-ambiguous]", b""
        )
    graph = _graph(out)
    packages = _packages(graph)
    assert not [n for n in packages if n.endswith(".tflite")]  # no second model
    [package] = [p for n, p in packages.items() if n.endswith("model.safetensors")]
    [listed] = [e for e in graph if e.get("name") == "model.tflite"]
    assert listed["type"] == "software_File"
    assert listed["spdxId"].endswith("#File-companion-1")
    assert listed["comment"] == _LISTED
    digests = {h["algorithm"]: h["hashValue"] for h in listed["verifiedUsing"]}
    assert digests["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    [contains] = [
        e
        for e in graph
        if e.get("type") == "Relationship" and listed["spdxId"] in e["to"]
    ]
    assert contains["relationshipType"] == "contains"
    assert contains["from"] == package["spdxId"]
    assert contains["spdxId"].endswith("#Relationship-companion-1")
    assert_spdx3_valid(out)


def test_loom_model_on_the_tflite_reads_it_and_names_the_folder_s_model(
    tmp_path: Path,
) -> None:
    """The ``.tflite`` named on its own is read, as named, its directory's
    model named in one line, as before the reader."""
    hf = make_hf_folder(tmp_path / "hf")
    shutil.copyfile(_TFLITE, hf / "model.tflite")
    out = tmp_path / "out.json"
    done = run_loom(["model", str(hf / "model.tflite"), "-o", str(out)], tmp_path)
    assert done.returncode == 0, done.stderr
    [package] = _packages(_graph(out)).values()
    assert {e["key"]: e["value"] for e in package["ai_hyperparameter"]}[
        "parameters"
    ] == "321"
    assert b"is its directory's model; listed as its own model, as named" in (
        done.stderr
    )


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


def test_beside_only_unread_formats_loom_model_groups_as_before_the_reader(
    tmp_path: Path,
) -> None:
    """A ``model.tflite`` beside ``flax_model.msgpack`` and a model config,
    no other model: ``loom model`` takes the Flax file as the folder's
    model and lists the ``.tflite`` under it, named or not, as before the
    reader (choice B14); named on its own the ``.tflite`` is read, as named.
    A scan reads it as the folder's primary, Flax listed under it."""
    hf = hf_folder(tmp_path / "hf", AiModelFormat.FLAX, weights=False)
    shutil.copyfile(_TFLITE, hf / "model.tflite")
    assert [m.path.name for m in model_files_in(hf)] == ["flax_model.msgpack"]
    flax = read_model_file(hf / "flax_model.msgpack")
    assert [f.name for f in flax.companion_files] == ["model.tflite"]
    tflite = read_model_file(hf / "model.tflite")
    assert tflite.parameter_count == 321 and not tflite.companion_files
    [scanned] = scan(hf)
    assert scanned.format_info.model_format is AiModelFormat.TFLITE
    assert [f.name for f in scanned.companion_files] == ["flax_model.msgpack"]
