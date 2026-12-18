# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every AI model element says its format (a line of its comment) and how
Pitloom knows it (the ``model_format`` claim), alike on every route and
surface: each format's fixture read by the library, a model read, a format
recognised with no reader and a directory model, through a project's and a
wheel's scan, ``loom model``, the Hatchling build hook and the library; the
output is the same twice and schema-valid.

See also: tests/core/test_model_format_entry.py (the claim of each rule) and
tests/extract/ai_model/test_format_recognition.py (the rules).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import shutil
import struct
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.core.ai_metadata import AiModelFormat
from tests._loom_child import run_loom
from tests._model_fixtures import (
    DIRECTORY_FIXTURES,
    FORMAT_FIXTURES,
    UNREAD_FIXTURES,
    directory_fixture,
    fixture_path,
    write_model_project,
)
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform

_ROOT = Path(__file__).resolve().parent / "fixtures" / "aimodels"
_F = AiModelFormat
_SIG = ("format-signature", "measured")
_EXT = ("file-extension", "inferred")
_NAME = ("conventional-file-name", "inferred")

#: Each format to the format its element states (a Keras HDF5 file is
#: ``keras``) and its claim's technique, basis and location.
_EXPECTED: dict[AiModelFormat, tuple[str, str, str, str | None]] = {
    _F.COREML: ("coreml", *_SIG, None),
    _F.CRFSUITE: ("crfsuite", *_SIG, None),
    _F.FASTTEXT: ("fasttext", *_SIG, None),
    _F.GGUF: ("gguf", *_SIG, None),
    _F.HDF5: ("keras", *_SIG, "/@keras_version"),
    _F.KERAS: ("keras", *_EXT, None),
    _F.NUMPY: ("numpy", *_SIG, None),
    _F.ONNX: ("onnx", *_EXT, None),
    _F.PYTORCH: ("pytorch", *_EXT, None),
    _F.PYTORCH_PT2: ("pytorch_pt2", *_EXT, None),
    _F.SAFETENSORS: ("safetensors", *_SIG, None),
    _F.TFLITE: ("tflite", *_SIG, None),
    _F.FLAX: ("flax", *_NAME, None),
    _F.OPENVINO: ("openvino", *_SIG, None),
    _F.RUST_OT: ("rust_ot", *_NAME, None),
    _F.COREML_COMPILED: ("coreml_compiled", *_SIG, "metadata.json"),
    _F.COREML_PACKAGE: ("coreml_package", *_SIG, "Manifest.json"),
    _F.ORBAX: ("orbax", *_SIG, "_CHECKPOINT_METADATA"),
    _F.TF_SAVEDMODEL: ("tf_savedmodel", *_SIG, "saved_model.pb"),
}
_ALL = {**FORMAT_FIXTURES, **UNREAD_FIXTURES, **DIRECTORY_FIXTURES}

#: The facts of a project holding a read GGUF file, a Rust ``.ot`` file
#: (no reader) and a TensorFlow SavedModel directory, by name.
_PROJECT_FACTS = {
    "ggml-vocab-bert-bge.gguf": ("gguf", *_SIG, None),
    "rust_model.ot": ("rust_ot", *_NAME, None),
    "tiny_savedmodel": ("tf_savedmodel", *_SIG, "saved_model.pb"),
}


def _facts(sbom: Path) -> dict[str, tuple[str, str, str, str | None]]:
    """The format each AI model element of *sbom* states and its claim's
    technique, basis and location, by the last segment of its source."""
    graph: list[dict[str, Any]] = json.loads(sbom.read_bytes())["@graph"]
    lines = {
        e["spdxId"]: [
            line.removeprefix("Model file format: ")
            for line in e.get("comment", "").splitlines()
            if line.startswith("Model file format: ")
        ]
        for e in graph
        if e.get("type") == "ai_AIPackage"
    }
    out = {}
    for element in graph:
        if element.get("type") != "Annotation" or element["subject"] not in lines:
            continue
        claim = json.loads(element["statement"]).get("field", {}).get("model_format")
        if claim is not None:
            (stated,) = lines[element["subject"]]
            out[claim["source"].rsplit("/", 1)[-1]] = (
                stated,
                claim["technique"],
                claim["basis"],
                claim.get("location"),
            )
    return out


def _project(folder: Path) -> Path:
    project = write_model_project(
        folder,
        [fixture_path(_F.GGUF), _ROOT / UNREAD_FIXTURES[_F.RUST_OT]],
    )
    source = directory_fixture(_F.TF_SAVEDMODEL)
    shutil.copytree(source, project / "demo" / source.name)
    return project


def _wheel(folder: Path) -> Path:
    project = _project(folder / "proj")
    return write_model_wheel(
        folder / "dist",
        {
            p.relative_to(project).as_posix(): p.read_bytes()
            for p in sorted((project / "demo").rglob("*"))
            if p.is_file() and p.name != "__init__.py"
        },
    )


@pytest.mark.parametrize("fmt", sorted(_EXPECTED, key=str))
def test_every_format_says_what_it_is_and_how_pitloom_knows(
    tmp_path: Path, fmt: AiModelFormat
) -> None:
    if fmt == _F.HDF5:
        pytest.importorskip("h5py")
    path = _ROOT / _ALL[fmt]
    out = tmp_path / "o.json"
    generate_model_sbom(path, output_path=out, offline=True)
    assert _facts(out) == {path.name: _EXPECTED[fmt]}


def test_a_model_its_reader_fails_on_still_says_its_format(tmp_path: Path) -> None:
    """A Safetensors header declaring 200 bytes that holds 8: the reader
    fails, the entry is the format's alone, and its format is still told."""
    path = tmp_path / "t.safetensors"
    path.write_bytes(struct.pack("<Q", 200) + b'{"a": 1}')
    out = tmp_path / "o.json"
    generate_model_sbom(path, output_path=out, offline=True)
    assert _facts(out) == {path.name: ("safetensors", *_SIG, None)}


def test_every_recognised_format_is_pinned() -> None:
    assert set(_EXPECTED) == set(_ALL)


@pytest.mark.parametrize("command", ["project", "wheel"])
def test_a_scan_on_the_command_line_says_each_models_format(
    tmp_path: Path, command: str
) -> None:
    target = _project(tmp_path / "proj") if command == "project" else _wheel(tmp_path)
    out = tmp_path / "o.json"
    done = run_loom([command, str(target), "-o", str(out)], tmp_path)
    assert done.returncode == 0, done.stderr
    assert _facts(out) == _PROJECT_FACTS
    assert_spdx3_valid(out)


@pytest.mark.parametrize(
    "name", ["ggml-vocab-bert-bge.gguf", "rust_model.ot", "tiny_savedmodel"]
)
def test_loom_model_says_its_format(tmp_path: Path, name: str) -> None:
    target = _project(tmp_path / "proj") / "demo" / name
    out = tmp_path / "o.json"
    done = run_loom(["model", str(target), "-o", str(out)], tmp_path)
    assert done.returncode == 0, done.stderr
    assert _facts(out) == {name: _PROJECT_FACTS[name]}


def test_the_build_hook_says_each_models_format(tmp_path: Path) -> None:
    hook = make_hook(str(_project(tmp_path / "proj")), {})
    build_data: dict[str, Any] = {}
    hook.initialize("standard", build_data)
    sbom = staged_sbom(build_data)
    assert sbom is not None
    assert _facts(sbom) == _PROJECT_FACTS
    hook.finalize("standard", build_data, "")


def test_the_library_says_each_models_format_the_same_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")
    project = _project(tmp_path / "proj")
    outs = [tmp_path / "a.json", tmp_path / "b.json"]
    for out in outs:
        generate_project_sbom(project, output_path=out, offline=True)
    assert _facts(outs[0]) == _PROJECT_FACTS
    assert outs[0].read_bytes() == outs[1].read_bytes()
