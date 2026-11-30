# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Choice B2 on every surface, now that a ``.mlmodel`` is read: the
``model.mlmodel`` inside an ``.mlpackage`` or ``.mlmodelc`` stays a file of
that directory's package and is never a second package, nor read (no
``weight-reader-missing``); the directory is listed as before, with its one
``reader-missing`` line. Beside a read ``.mlmodel`` and a Hugging Face
config, a Core ML package is another serialisation of that model (the read
file may be the primary, choice U4).

See also: tests/extract/test_coreml_surfaces.py (a ``.mlmodel`` file) and
tests/extract/model_directory/test_model_directory_surfaces.py (the
directory formats).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat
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


@pytest.mark.parametrize("surface", ["cli-folder", *SCANS])
def test_beside_a_read_mlmodel_a_core_ml_package_is_its_serialisation(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    """A ``model.mlmodel``, a ``.mlpackage`` and a Hugging Face config: one
    model, the package's files listed under the read file (before Core ML
    was read, ``loom model DIR`` refused the folder as two models)."""
    hf = make_hf_folder(tmp_path / "hf-src")
    (hf / "model.safetensors").unlink()
    folder = {p.name: p for p in sorted(hf.iterdir())}
    folder["model.mlmodel"] = fixture_path(AiModelFormat.COREML)
    folder["tiny.mlpackage"] = directory_fixture(AiModelFormat.COREML_PACKAGE)
    with caplog.at_level(logging.INFO):
        out, codes = write_sbom(surface, tmp_path, folder, caplog)
    elements = graph(out)
    [(name, package)] = packages(elements).items()
    assert name.endswith("model.mlmodel") and package["name"] == "model"
    listed = [
        e["name"]
        for e in elements
        if e.get("type") == "software_File"
        and e.get("comment", "").startswith("File of tiny.mlpackage, another")
    ]
    assert len(listed) == 3
    assert codes.count("serialization-ambiguous") == 1
    assert not {"reader-missing", "weight-reader-missing"} & set(codes)
    assert_spdx3_valid(out)
