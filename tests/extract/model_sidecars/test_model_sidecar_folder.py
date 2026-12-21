# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a claim names the folder that holds the Hugging Face files beside a
local model (its ``Container``): below the project, by the name the caller
gave the model, by its own name, or the repository's URL in a clone; never
a machine path, never a temporary folder's random name.

See also: tests/extract/model_sidecars/test_model_sidecars.py (the read)
and test_model_sidecar_scan.py (one scan's reads).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.extract import _model_sidecar_folder
from pitloom.extract._model_named import read_model_directory, read_model_file
from pitloom.extract._model_sidecar_folder import sidecar_folder
from tests._model_fixtures import (
    copy_directory_fixture,
    make_hf_model_folder,
    unread_files,
)

pytestmark = pytest.mark.platform


def test_the_folder_is_named_from_its_project_else_by_its_name(tmp_path: Path) -> None:
    folder = tmp_path / "proj" / "src" / "hf"
    folder.mkdir(parents=True)
    shown = str(folder / "m")

    def named(root: Path | None) -> cm.SourceRef:
        there = sidecar_folder(folder, shown, lambda _: True, root=root)
        return there.source("config.json", "/model_type")

    assert named(tmp_path / "proj") == cm.SourceRef(
        label="config.json",
        kind="companion-file",
        location="#/model_type",
        container="src/hf",
    )
    assert named(folder).container is None  # the project's own directory
    assert named(tmp_path / "elsewhere").container == "hf"
    assert named(None).container == "hf"
    assert sidecar_folder(folder, shown, lambda _: True).source("x").location is None


@pytest.mark.parametrize(
    ("shown", "container"),
    [
        ("repo/hf/m", "hf"),
        ("a/../repo/hf/m", "hf"),
        (os.path.join("..", "up", "m"), "up"),
        ("m", None),
        (os.path.join("..", "m"), None),
    ],
    ids=["named", "dot-dot-inside", "above", "bare-name", "parent-step"],
)
def test_a_model_named_otherwise_names_its_folder_as_the_caller_did(
    tmp_path: Path, shown: str, container: str | None
) -> None:
    """The caller's name for the model holds the folder's: the folder on
    disk (a temporary one) is never named."""
    folder = Path(tempfile.mkdtemp(dir=tmp_path))
    there = sidecar_folder(folder, shown, lambda _: True)
    assert there.container == container
    assert folder.name not in str(there.source("config.json"))


def test_the_folder_on_disk_is_named_however_the_model_was_spelt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "hf"
    folder.mkdir()
    monkeypatch.chdir(folder)
    for shown in (str(folder / "m"), os.path.join("..", "hf", "m")):
        assert sidecar_folder(folder, shown, lambda _: True).container == "hf"
    monkeypatch.chdir(tmp_path)
    shown = os.path.join("hf", "m")
    assert sidecar_folder(folder, shown, lambda _: True).container == "hf"


def test_a_bare_name_gives_no_folder_from_any_current_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A model named by its file name alone names no folder, so the
    ``Container`` does not depend on where the run was started."""
    folder = tmp_path / "hf"
    folder.mkdir()
    for here in (folder, tmp_path):
        monkeypatch.chdir(here)
        for shown in ("m", os.path.join(".", "m")):
            assert sidecar_folder(folder, shown, lambda _: True).container is None


def test_with_no_current_directory_the_name_given_stands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def gone() -> str:
        raise FileNotFoundError("no current directory")

    monkeypatch.setattr(_model_sidecar_folder, "getcwd", gone)
    there = sidecar_folder(tmp_path / "tmpk2x9", "repo/hf/m", lambda _: True)
    assert there.container == "hf"


def _containers(meta: AiModelMetadata) -> set[str | None]:
    """Each ``Container`` a claim or an outcome of *meta* names."""
    named = {o.source.container for o in meta.source_outcome}
    for value in meta.provenance.values():
        named.update(
            part.split(": ", 1)[1]
            for part in value.split(" | ")
            if part.startswith("Container: ")
        )
    return named


@pytest.mark.parametrize("route", ["read-file", "no-reader-file", "directory"])
def test_no_route_taking_a_name_names_a_temporary_folder(
    tmp_path: Path, route: str
) -> None:
    folder = Path(tempfile.mkdtemp(dir=tmp_path))
    make_hf_model_folder(folder)
    (folder / "tokenizer.json").write_bytes(b"{")  # an outcome too
    model = folder / "model.safetensors"
    if route == "no-reader-file":
        model.unlink()
        model = folder / "rust_model.ot"
        shutil.copyfile(unread_files(AiModelFormat.RUST_OT)["rust_model.ot"], model)
    elif route == "directory":
        model.unlink()
        model = copy_directory_fixture(AiModelFormat.TF_SAVEDMODEL, folder)
    shown = f"repo/hf/{model.name}"
    read = read_model_directory if route == "directory" else read_model_file
    meta = read(model, shown=shown)
    assert meta.type_of_model == "gpt2"  # the folder was read
    assert "hf" in _containers(meta)
    assert all(folder.name not in str(c) for c in _containers(meta))


def test_the_sbom_of_a_model_named_otherwise_holds_no_temporary_name(
    tmp_path: Path,
) -> None:
    folder = Path(tempfile.mkdtemp(dir=tmp_path))
    make_hf_model_folder(folder)
    text = generate_model_sbom(
        folder / "model.safetensors", shown="repo/hf/model.safetensors"
    )
    assert "Container: hf" in text
    assert folder.name not in text and str(tmp_path) not in text


def test_in_a_clone_the_file_is_the_repository_s(tmp_path: Path) -> None:
    folder = tmp_path / "clone" / "sub"
    folder.mkdir(parents=True)
    url = "https://example.org/org/repo.git"
    with reading_remote_clone(str(tmp_path / "clone"), url=url):
        there = sidecar_folder(folder, "sub/m", lambda _: True)
        assert there.source("config.json", "/model_type") == cm.SourceRef(
            label="sub/config.json",
            kind=cm.KIND_REPOSITORY,
            location="#/model_type",
            container=url,
        )
