# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Choice B2 on every surface, now that a ``.mlmodel`` is read: the
``model.mlmodel`` inside an ``.mlpackage`` or ``.mlmodelc`` stays a file of
that directory's package and is never a second package, nor read (no
``weight-reader-missing``); the directory is listed as before, with its one
``reader-missing`` line. Beside a read ``.mlmodel`` and a Hugging Face
config, a Core ML package keeps its own package in a scan (one format
family: choice B22) and ``loom model`` groups them as before the reader
(choice B14).

See also: tests/extract/test_coreml_surfaces.py (a ``.mlmodel`` file) and
tests/extract/model_directory/test_model_directory_surfaces.py (the
directory formats).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
import shutil
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from tests._loom_child import run_loom
from tests._model_fixtures import directory_fixture, fixture_path, make_hf_folder
from tests._path_leak import assert_no_path
from tests._spdx3_validate import assert_spdx3_valid
from tests.extract._model_surface_writers import (
    SCANS,
    SURFACES,
    graph,
    packages,
    write_sbom,
)

pytestmark = pytest.mark.platform

_BUNDLES = {
    AiModelFormat.COREML_PACKAGE: "Data/com.apple.CoreML/model.mlmodel",
    AiModelFormat.COREML_COMPILED: "model.mlmodel",
}


@pytest.mark.parametrize("surface", [*SURFACES, "cli-project"])
@pytest.mark.parametrize("fmt", sorted(_BUNDLES, key=str), ids=str)
def test_the_mlmodel_in_a_core_ml_directory_is_a_file_of_its_package(
    tmp_path: Path,
    surface: str,
    fmt: AiModelFormat,
    caplog: pytest.LogCaptureFixture,
) -> None:
    bundle = directory_fixture(fmt)
    inner = f"{bundle.name}/{_BUNDLES[fmt]}"
    assert (bundle.parent / inner).is_file()  # not vacuous: it is there
    named = {bundle.name: bundle}
    with caplog.at_level(logging.INFO):  # cli-model: loom model BUNDLE
        out, codes = write_sbom(surface, tmp_path, named, caplog)
    elements = graph(out)
    # one package, the directory's (it has no package URL: no single file)
    assert [e["name"] for e in elements if e.get("type") == "ai_AIPackage"] == ["tiny"]
    files = [e["name"] for e in elements if e.get("type") == "software_File"]
    assert [f for f in files if f.endswith(inner)]
    assert codes.count("reader-missing") == 1
    assert "weight-reader-missing" not in codes
    assert "model-unreadable" not in codes
    assert_no_path(tmp_path, out.read_text(encoding="utf-8"))
    assert_spdx3_valid(out)


def _mlmodel_and_package(tmp_path: Path) -> dict[str, Path]:
    """A Hugging Face folder's sidecars and ``config.json``, a
    ``model.mlmodel`` and a ``tiny.mlpackage`` (name: source)."""
    hf = make_hf_folder(tmp_path / "hf-src")
    (hf / "model.safetensors").unlink()
    folder = {p.name: p for p in sorted(hf.iterdir())}
    folder["model.mlmodel"] = fixture_path(AiModelFormat.COREML)
    folder["tiny.mlpackage"] = directory_fixture(AiModelFormat.COREML_PACKAGE)
    return folder


@pytest.mark.parametrize("surface", SCANS)
def test_beside_a_read_mlmodel_a_core_ml_package_keeps_its_own_package(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    """A ``model.mlmodel``, a ``.mlpackage`` and a Hugging Face config: a
    scan lists two models, each with the id it had before Core ML was read.
    The package and the file are of one format family (ruling 5: never
    serialisations of each other), so the package is no file of the read
    model (choice B22, narrowing B19)."""
    folder = _mlmodel_and_package(tmp_path)
    with caplog.at_level(logging.INFO):
        out, codes = write_sbom(surface, tmp_path, folder, caplog)
    elements = graph(out)
    found = sorted(
        (e["name"], e["spdxId"].rsplit("#", 1)[-1])
        for e in elements
        if e.get("type") == "ai_AIPackage"
    )
    assert found == [("model", "AIPackage-model-1"), ("tiny", "AIPackage-tiny-1")]
    assert not [
        e
        for e in elements
        if e.get("comment", "").startswith("File of tiny.mlpackage, another")
    ]
    assert codes.count("reader-missing") == 1  # the package, as before
    assert "serialization-ambiguous" not in codes
    assert_spdx3_valid(out)


def test_loom_model_groups_an_mlmodel_and_a_package_as_before_the_reader(
    tmp_path: Path,
) -> None:
    """In a single-model run the ``.mlmodel`` is never the primary (choice
    B14): ``loom model DIR`` refuses the folder as two models, and the
    ``.mlmodel`` named on its own is read with no package file under it,
    each as before Core ML was read."""
    staged = tmp_path / "staged"
    staged.mkdir()
    for name, source in _mlmodel_and_package(tmp_path).items():
        if source.is_dir():
            shutil.copytree(source, staged / name)
        else:
            shutil.copyfile(source, staged / name)
    done = run_loom(["model", str(staged), "-o", str(tmp_path / "x.json")], tmp_path)
    assert done.returncode == 1
    assert b"several AI models (2 files or model directories); name one" in (
        done.stderr
    )
    out = tmp_path / "out.json"
    done = run_loom(["model", str(staged / "model.mlmodel"), "-o", str(out)], tmp_path)
    assert done.returncode == 0, done.stderr
    elements = graph(out)
    assert list(packages(elements)) == ["model.mlmodel"]
    assert not [e for e in elements if "tiny.mlpackage" in e.get("name", "")]
