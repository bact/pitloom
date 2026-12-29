# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A binary model that Magika takes for text is no text file: its signature
gives the type, and the claim says so; alike for each surface that types files.

See also: tests/test_model_content_type_surfaces.py (the registered type of a
model's own file) and tests/extract/test_file_headers.py (the detector).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.extract._file_headers import guess_content_type
from tests._model_fixtures import write_model_project
from tests._wheel_models import write_model_wheel
from tests.assemble.embed_surfaces_shared import run_cli
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform

_MODELS = Path(__file__).parent / "fixtures" / "aimodels"
_TAKEN_FOR_TEXT = _MODELS / "safetensors" / "whisper-tiny-random.safetensors"
_BINARY = ("application/octet-stream", "format_signature")
_TEXT = ("text/plain", "magika")
_GGUF = b"GGUF\x03\x00\x00\x00" + b"\x00" * 16
_SAFETENSORS = b"\x40\x00\x00\x00\x00\x00\x00\x00" + b'{"a": 1}'


def _says(
    monkeypatch: pytest.MonkeyPatch, label: str, mime: str, is_text: bool
) -> None:
    output = SimpleNamespace(label=label, mime_type=mime, is_text=is_text)
    fake = SimpleNamespace(identify_bytes=lambda data: SimpleNamespace(output=output))
    monkeypatch.setattr("pitloom.extract._file_headers._get_magika", lambda: fake)


@pytest.mark.parametrize(
    ("data", "name", "found"),
    [
        (_GGUF, "m.gguf", _BINARY),
        (_GGUF, "m.bin", _BINARY),
        (_SAFETENSORS, "m.safetensors", _BINARY),
        (_SAFETENSORS, "m", _BINARY),
        (b"GGUF is a format\n", "notes.txt", _TEXT),
        (b"GGUF is a format\n", "notes.gguf", _TEXT),
        (b"The TFL3 identifier\n", "notes.md", _TEXT),
        (b"\x00\x00\x00\x00TFL3\x00", "m.dat", _BINARY),
        (b"Plain\x00words.\n", "m.txt", _TEXT),
        (b"Plain words.\n", "m.gguf", _TEXT),
        (b"Plain words.\n", "m.onnx", _TEXT),
        (b"version https://git-lfs.github.com/spec/v1\n", "m.gguf", _TEXT),
        (b'<?xml version="1.0"?>\n<net name="m" version="11">', "m.xml", _TEXT),
        (b"", "m.gguf", _TEXT),
    ],
    ids=[
        "gguf",
        "gguf-other-suffix",
        "safetensors",
        "safetensors-no-suffix",
        "text-of-gguf",
        "text-of-gguf-so-named",
        "text-of-tflite",
        "tflite",
        "nul-alone",
        "text-named-gguf",
        "suffix-only",
        "lfs-pointer",
        "openvino-xml",
        "empty",
    ],
)
def test_only_a_signature_overrules_a_text_type(
    data: bytes, name: str, found: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _says(monkeypatch, "txt", "text/plain", True)
    assert guess_content_type(data, name) == found


def test_a_type_that_is_not_text_is_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    """So a detector that knows the format is believed."""
    _says(monkeypatch, "gguf", "application/x-gguf", False)
    assert guess_content_type(_GGUF, "m.gguf") == ("application/x-gguf", "magika")


@pytest.mark.parametrize(
    "path",
    [p for d in ("gguf", "safetensors") for p in sorted((_MODELS / d).glob("*.*f*"))],
    ids=lambda p: p.stem,
)
def test_magika_itself_gives_no_model_file_a_text_type(path: Path) -> None:
    pytest.importorskip("magika")
    found, _method = guess_content_type(path.read_bytes(), path.name)
    assert found in (None, "application/octet-stream")


def _by_project(project: Path, folder: Path, _mp: pytest.MonkeyPatch) -> bytes:
    out = folder / "o.json"
    generate_project_sbom(project, output_path=out, offline=True)
    return out.read_bytes()


def _by_embed(project: Path, folder: Path, mp: pytest.MonkeyPatch) -> bytes:
    members = {
        f"demo/{p.name}": p.read_bytes()
        for p in (project / "demo").iterdir()
        if p.suffix != ".py"
    }
    wheel = write_model_wheel(folder / "dist", members, tags=("py3-none-any",))
    out = folder / "o.json"
    run_cli(
        ["embed-wheel", str(wheel), "--project-dir", str(project), "-o", str(out)], mp
    )
    return out.read_bytes()


def _by_hook(project: Path, _folder: Path, _mp: pytest.MonkeyPatch) -> bytes:
    build_data: dict[str, Any] = {}
    hook = make_hook(str(project), {})
    hook.initialize("standard", build_data)
    sbom = staged_sbom(build_data)
    assert sbom is not None
    written = sbom.read_bytes()
    hook.finalize("standard", build_data, "")
    return written


@pytest.mark.parametrize("surface", [_by_project, _by_embed, _by_hook])
@pytest.mark.parametrize("override", [False, True])
def test_every_surface_writes_the_type_and_how_it_was_told(
    surface: Callable[[Path, Path, pytest.MonkeyPatch], bytes],
    override: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _says(monkeypatch, "txt", "text/plain", True)
    project = write_model_project(tmp_path / "p", [_TAKEN_FOR_TEXT])
    (project / "demo" / "notes.txt").write_bytes(b"Plain words.\n")
    table = "\n[tool.pitloom.content-type]\nenabled = true\n"
    if override:
        table += (
            "[[tool.pitloom.content-type.override]]\n"
            'pattern = "*.safetensors"\ncontent-type = "application/x-mine"\n'
        )
    with (project / "pyproject.toml").open("ab") as config:
        config.write(table.encode())
    graph = json.loads(surface(project, tmp_path, monkeypatch))["@graph"]
    files = {
        e["name"].rsplit("/", 1)[-1]: e for e in graph if e["type"] == "software_File"
    }
    model = files[_TAKEN_FOR_TEXT.name]
    assert files["notes.txt"]["contentType"] == "text/plain"
    assert model["contentType"] == ("application/x-mine" if override else _BINARY[0])
    (claim,) = [
        said[form]["content_type"]
        for e in graph
        if e["type"] == "Annotation" and e["subject"] == model["spdxId"]
        for said in [json.loads(e["statement"])]
        for form in ("field", "legacy")
        if "content_type" in said.get(form, {})
    ]
    assert claim.get("technique") == (None if override else "format-signature")
    assert "tool" not in claim
