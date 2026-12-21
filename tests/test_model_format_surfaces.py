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
from pitloom.core.clone_mark import reading_remote_clone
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

_RENAMING_PYPROJECT = b"""[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "pkg"
version = "1.0"

[tool.hatch.build.targets.wheel.force-include]
"assets/m.bin" = "pkg/m.onnx"
"""

_ROOT = Path(__file__).resolve().parent / "fixtures" / "aimodels"
_F = AiModelFormat
_SIG = ("format-signature", "measured")
_EXT = ("file-extension", "inferred")
_NAME = ("conventional-file-name", "inferred")
_ZIP = "its bytes open a ZIP archive"
_RENAMED = "named %s in the distribution"
_Facts = tuple[str, str, str, "str | None", "str | None"]

#: Each format to the format its element states (a Keras HDF5 file is
#: ``keras``) and its claim's technique, basis, location and note.
_EXPECTED: dict[AiModelFormat, _Facts] = {
    _F.COREML: ("coreml", *_SIG, None, "admitted by its .mlmodel suffix"),
    _F.CRFSUITE: ("crfsuite", *_SIG, None, None),
    _F.FASTTEXT: ("fasttext", *_SIG, None, None),
    _F.GGUF: ("gguf", *_SIG, None, None),
    _F.HDF5: ("keras", *_SIG, "/@keras_version", None),
    _F.KERAS: ("keras", *_EXT, None, _ZIP),
    _F.NUMPY: ("numpy", *_SIG, None, None),
    _F.ONNX: ("onnx", *_EXT, None, None),
    _F.PYTORCH: ("pytorch", *_EXT, None, _ZIP),
    _F.PYTORCH_PT2: ("pytorch_pt2", *_EXT, None, _ZIP),
    _F.SAFETENSORS: ("safetensors", *_SIG, None, None),
    _F.TFLITE: ("tflite", *_SIG, None, None),
    _F.FLAX: ("flax", *_NAME, None, "its bytes open a MessagePack map"),
    _F.OPENVINO: ("openvino", *_SIG, None, "admitted by its .xml suffix"),
    _F.RUST_OT: ("rust_ot", *_NAME, None, _ZIP),
    _F.COREML_COMPILED: ("coreml_compiled", *_SIG, "metadata.json", None),
    _F.COREML_PACKAGE: ("coreml_package", *_SIG, "Manifest.json", None),
    _F.ORBAX: ("orbax", *_SIG, "_CHECKPOINT_METADATA", None),
    _F.TF_SAVEDMODEL: ("tf_savedmodel", *_SIG, "saved_model.pb", None),
}
_ALL = {**FORMAT_FIXTURES, **UNREAD_FIXTURES, **DIRECTORY_FIXTURES}

#: The facts of a project holding a read GGUF file, a Rust ``.ot`` file
#: (no reader) and a TensorFlow SavedModel directory, by name.
_PROJECT_FACTS = {
    "ggml-vocab-bert-bge.gguf": ("gguf", *_SIG, None, None),
    "rust_model.ot": ("rust_ot", *_NAME, None, _ZIP),
    "tiny_savedmodel": ("tf_savedmodel", *_SIG, "saved_model.pb", None),
}
#: The GGUF file's format version line and its claim's basis and location.
_GGUF_VERSION = {
    "ggml-vocab-bert-bge.gguf": ("3", "declared", "header/version[bytes 4-7]")
}


def _claims(sbom: Path, key: str, prefix: str) -> list[tuple[str, dict[str, Any]]]:
    """Each AI model element of *sbom* with a *key* claim: the text of its
    comment line starting *prefix*, and the claim."""
    graph: list[dict[str, Any]] = json.loads(sbom.read_bytes())["@graph"]
    lines = {
        e["spdxId"]: [
            line.removeprefix(prefix)
            for line in e.get("comment", "").splitlines()
            if line.startswith(prefix)
        ]
        for e in graph
        if e.get("type") == "ai_AIPackage"
    }
    out = []
    for element in graph:
        if element.get("type") != "Annotation" or element["subject"] not in lines:
            continue
        claim = json.loads(element["statement"]).get("field", {}).get(key)
        if claim is not None:
            (stated,) = lines[element["subject"]]
            out.append((stated, claim))
    return out


def _field_claims(sbom: Path, key: str) -> list[dict[str, Any]]:
    """Each claim on *key* in the annotations of *sbom*."""
    graph: list[dict[str, Any]] = json.loads(sbom.read_bytes())["@graph"]
    statements = [
        json.loads(e["statement"]) for e in graph if e.get("type") == "Annotation"
    ]
    return [
        claim
        for statement in statements
        if (claim := statement.get("field", {}).get(key)) is not None
    ]


def _named(claim: dict[str, Any]) -> str:
    return str(claim["source"]).rsplit("/", 1)[-1]


def _facts(sbom: Path) -> dict[str, _Facts]:
    """The format each AI model element of *sbom* states and its claim's
    technique, basis, location and note, by the last segment of its source."""
    return {
        _named(claim): (
            stated,
            claim["technique"],
            claim["basis"],
            claim.get("location"),
            claim.get("note"),
        )
        for stated, claim in _claims(sbom, "model_format", "Model file format: ")
    }


def _versions(sbom: Path) -> dict[str, tuple[str, str, str | None]]:
    """The format version each AI model element of *sbom* states and its
    claim's basis and location, by the last segment of its source."""
    return {
        _named(claim): (stated, claim["basis"], claim.get("location"))
        for stated, claim in _claims(
            sbom, "format_version", "Model file format version: "
        )
    }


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


def test_a_fasttext_model_says_its_header_version(tmp_path: Path) -> None:
    """The version the layout check reads is the line and its claim."""
    pytest.importorskip("fasttext")
    path = fixture_path(_F.FASTTEXT)
    out = tmp_path / "o.json"
    generate_model_sbom(path, output_path=out, offline=True)
    assert _versions(out) == {
        path.name: ("12", "declared", "header/version[bytes 4-7]")
    }


def test_a_model_its_reader_fails_on_still_says_its_format(tmp_path: Path) -> None:
    """A Safetensors header declaring 200 bytes that holds 8: the reader
    fails, the entry is the format's alone, and its format is still told."""
    path = tmp_path / "t.safetensors"
    path.write_bytes(struct.pack("<Q", 200) + b'{"a": 1}')
    out = tmp_path / "o.json"
    generate_model_sbom(path, output_path=out, offline=True)
    assert _facts(out) == {path.name: ("safetensors", *_SIG, None, None)}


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
    # A wheel's GGUF reader is not run (a downloaded file): no version.
    assert _versions(out) == (_GGUF_VERSION if command == "project" else {})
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
    assert _versions(sbom) == _GGUF_VERSION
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
    assert _versions(outs[0]) == _GGUF_VERSION
    assert outs[0].read_bytes() == outs[1].read_bytes()


@pytest.mark.parametrize(
    ("fmt", "named", "facts"),
    [
        (_F.ONNX, "m.onnx", ("onnx", "file-extension", _RENAMED % "m.onnx")),
        (
            _F.COREML,
            "m.mlmodel",
            (
                "coreml",
                _SIG[0],
                _RENAMED % "m.mlmodel" + "; admitted by its .mlmodel suffix",
            ),
        ),
        (_F.GGUF, "m.gguf", ("gguf", _SIG[0], None)),
    ],
    ids=["suffix", "signature-under-suffix", "signature-any-name"],
)
def test_a_clone_names_the_name_that_decided_a_renamed_files_format(
    tmp_path: Path, fmt: AiModelFormat, named: str, facts: tuple[str, str, Any]
) -> None:
    """A Git URL clone labels a file by its path in the clone; a
    force-include gives it the name in the distribution that decided, or
    took part beside its bytes; bytes that tell the format under any name
    need none."""
    project = tmp_path / "clone"
    (project / "pkg").mkdir(parents=True)
    (project / "pkg" / "__init__.py").write_bytes(b"")
    (project / "assets").mkdir()
    shutil.copyfile(fixture_path(fmt), project / "assets" / "m.bin")
    (project / "pyproject.toml").write_bytes(
        _RENAMING_PYPROJECT.replace(b"pkg/m.onnx", b"pkg/" + named.encode())
    )
    out = tmp_path / "o.json"
    with reading_remote_clone(str(project), url="https://git.example/o/r.git"):
        generate_project_sbom(project, output_path=out, offline=True)
    found = _claims(out, "model_format", "Model file format: ")
    assert len(found) == 1
    stated, claim = found[0]
    assert claim["source"] == "assets/m.bin"
    assert (stated, claim["technique"], claim.get("note")) == facts
    [name] = _field_claims(out, "name")
    assert (name["technique"], name.get("note")) == (
        "file-name-stem",
        _RENAMED % named,
    )
