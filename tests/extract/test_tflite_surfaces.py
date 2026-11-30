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

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from tests._loom_child import run_loom
from tests._model_fixtures import fixture_path, make_hf_folder
from tests._path_leak import assert_no_path
from tests._spdx3_validate import assert_spdx3_valid
from tests.extract._model_surface_writers import (
    SCANS,
    SURFACES,
    graph,
    packages,
    variants,
    write_sbom,
)

pytestmark = pytest.mark.platform

_TFLITE = fixture_path(AiModelFormat.TFLITE)  # hello_world_float.tflite
_VARIANT = (
    "Inferred, not measured: the tflite file is another serialisation of the "
    "model of the safetensors file; basis: same directory, whose config.json "
    "is a Hugging Face model config, each format met once there, and file "
    "names alike (one stem, or both Hugging Face conventional weight file "
    "names)"
)


def _write(
    surface: str,
    tmp_path: Path,
    folder: dict[str, Path],
    caplog: pytest.LogCaptureFixture,
) -> Path:
    """The SBOM *surface* writes for a folder holding the files *folder*
    (name: source); a project's under ``demo/``."""
    return write_sbom(surface, tmp_path, folder, caplog)[0]


@pytest.mark.parametrize("surface", SURFACES)
def test_every_surface_reads_a_tflite_model_alike(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    out = _write(surface, tmp_path, {"m.tflite": _TFLITE}, caplog)
    text = out.read_text(encoding="utf-8")
    found = packages(graph(out))
    [package] = [p for name, p in found.items() if name.endswith("m.tflite")]
    assert package["name"] == "m"
    hyper = {e["key"]: e["value"] for e in package["ai_hyperparameter"]}
    assert hyper["parameters"] == "321"
    io = json.loads(package["ai_informationAboutApplication"])
    assert io["inputs"][0]["shape"] == [1, 1]
    assert "reader-missing" not in package["comment"]
    assert "Field: buffers holding data" in package["comment"]
    assert_no_path(tmp_path, text)
    assert_spdx3_valid(out)


def _hf_write(
    surface: str, tmp_path: Path, tflite_name: str, caplog: pytest.LogCaptureFixture
) -> Path:
    """The SBOM *surface* writes for a Hugging Face folder
    (``model.safetensors``, ``config.json``, the tokenizer files) holding
    the TensorFlow Lite fixture as *tflite_name*."""
    hf = make_hf_folder(tmp_path / "hf-src")
    shutil.copyfile(_TFLITE, hf / tflite_name)
    files = {p.name: p for p in sorted(hf.iterdir())}
    return _write(surface, tmp_path, files, caplog)


@pytest.mark.parametrize("surface", SCANS)
def test_a_model_tflite_beside_model_safetensors_is_its_variant(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    out = _hf_write(surface, tmp_path, "model.tflite", caplog)
    elements = graph(out)
    assert sorted(name.rsplit("/", 1)[-1] for name in packages(elements)) == [
        "model.safetensors",
        "model.tflite",
    ]
    [(primary, variant, comment)] = variants(elements)
    assert primary.endswith("model.safetensors") and variant.endswith("model.tflite")
    assert comment == _VARIANT
    assert_spdx3_valid(out)


@pytest.mark.parametrize("surface", ["project", "wheel"])
def test_a_differently_named_tflite_is_its_own_model_with_no_link(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    out = _hf_write(surface, tmp_path, "mobilebert.tflite", caplog)
    elements = graph(out)
    assert len(packages(elements)) == 2
    assert variants(elements) == []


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
    assert list(packages(graph(out))) == ["model.safetensors"]
    assert (
        b"INFO: FILE=model.safetensors: read as its directory's model; 1 other "
        b"model(s) there, of a format Pitloom knows by its content (model.tflite), "
        b"are models of their own and not listed [target-ambiguous]"
    ) in done.stderr


@pytest.mark.parametrize("surface", ["cli-model", "project", "wheel"])
def test_the_same_input_gives_the_same_bytes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    surface: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    files = {"m.tflite": _TFLITE}
    first = _write(surface, tmp_path / "one", files, caplog).read_bytes()
    second = _write(surface, tmp_path / "two", files, caplog).read_bytes()
    assert first == second
    assert b"2023-11-14T22:13:20Z" in first  # the pinned time: not vacuous
