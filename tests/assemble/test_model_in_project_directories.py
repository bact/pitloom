# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom enrich --project-dir`` of a model directory: the fragment names the
model that the project's SBOM lists its marker file under.

See also: tests/assemble/test_model_in_project.py (model files).
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from pitloom.assemble import (
    _model_local,
    enrich_model,
)
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.file_hash import sha256_digest
from pitloom.messages import CodedFileNotFoundError
from tests._model_fixtures import copy_directory_fixture, fixture_path
from tests.assemble._same_name_models import (
    CARD,
    copy_package,
    model_ids,
    subject_of,
    twin_project,
    write_safetensors,
)

pytestmark = pytest.mark.platform  # files written, linked and compared


def test_a_model_directory_and_a_copy_of_one(tmp_path: Path) -> None:
    project = twin_project(tmp_path / "p", "c")
    for folder in "ab":
        package = copy_package(project / "demo" / folder)
    ids = model_ids(project)  # of the same bytes: told apart by the place
    assert subject_of(package, project) == ids[f"demo/b/{package.name}/Manifest.json"]
    with (package / "Manifest.json").open("ab") as manifest:
        manifest.write(b" ")
    ids = model_ids(project)
    want = ids[f"demo/b/{package.name}/Manifest.json"]
    assert ids[f"demo/a/{package.name}/Manifest.json"] != want
    assert subject_of(package, project) == want
    copied = tmp_path / "away" / package.name
    shutil.copytree(package, copied)
    (copied.parent / "README.md").write_bytes(CARD.format("x").encode())
    assert subject_of(copied, project) == want
    with (copied / "Manifest.json").open("ab") as manifest:
        manifest.write(b" ")
    with pytest.raises(CodedFileNotFoundError):
        enrich_model(copied, project_target=project)


def test_a_model_directory_that_is_another_serialisation(tmp_path: Path) -> None:
    project = twin_project(tmp_path / "p", "a")
    folder = project / "demo" / "b"
    package = copy_package(folder)
    write_safetensors(folder / f"{package.stem}.safetensors", "b")
    (folder / "config.json").write_bytes(b'{"model_type": "bert"}')
    ids = model_ids(project)
    want = ids[f"demo/b/{package.stem}.safetensors"]
    assert ids[f"demo/b/{package.name}/Manifest.json"] == want
    assert subject_of(package, project) == want
    # ``..`` in the paths: the file system is asked
    given = folder / ".." / "b" / package.name
    assert subject_of(given, folder / ".." / "..") == want
    copied = tmp_path / "away" / package.name
    shutil.copytree(package, copied)
    shutil.copy(folder / "README.md", copied.parent)
    assert subject_of(copied, project) == want


def test_a_model_directory_that_holds_model_files(tmp_path: Path) -> None:
    """It is the model that lists its marker file, never one of a model file
    beside that in it."""
    project = twin_project(tmp_path / "p", "a")
    saved = copy_directory_fixture(AiModelFormat.TF_SAVEDMODEL, project / "demo" / "b")
    (saved.parent / "README.md").write_bytes(CARD.format("saved").encode())
    write_safetensors(saved / "a.safetensors", "inner")
    alone = subject_of(saved, project)  # the SBOM lists the files in it only
    assert alone.endswith(f"#AIPackage-{saved.name}-1")
    assert alone not in model_ids(project).values()
    (saved / "a.safetensors").unlink()
    shutil.copy(fixture_path(AiModelFormat.ONNX), saved / "a.onnx")
    write_safetensors(saved / "model.safetensors", "whole")
    (saved / "config.json").write_bytes(b'{"model_type": "bert"}')
    ids = model_ids(project)
    want = ids[f"demo/b/{saved.name}/saved_model.pb"]
    assert want == ids[f"demo/b/{saved.name}/model.safetensors"]
    assert want != ids[f"demo/b/{saved.name}/a.onnx"]
    assert subject_of(saved, project) == want
    copied = tmp_path / "away" / saved.name
    shutil.copytree(saved, copied)
    shutil.copy(saved.parent / "README.md", copied.parent)
    assert subject_of(copied, project) == want


def test_a_directory_the_project_lists_is_no_copy_of_another(tmp_path: Path) -> None:
    """The SBOM lists the files of ``a``'s directory under no model: it is not
    the model that ``b`` lists the same bytes under, whose card differs."""
    project = twin_project(tmp_path / "p", "c")
    for folder in "ab":
        parent = project / "demo" / folder
        saved = copy_directory_fixture(AiModelFormat.TF_SAVEDMODEL, parent)
        (parent / "README.md").write_bytes(CARD.format(folder).encode())
    write_safetensors(project / "demo" / "a" / saved.name / "w.safetensors", "inner")
    write_safetensors(project / "demo" / "b" / "m.safetensors", "b")
    (project / "demo" / "b" / "config.json").write_bytes(b'{"model_type": "bert"}')
    ids = model_ids(project)
    assert f"demo/a/{saved.name}/saved_model.pb" not in ids
    listed = ids[f"demo/b/{saved.name}/saved_model.pb"]
    assert subject_of(saved, project) == listed
    unlisted = project / "demo" / "a" / saved.name
    assert subject_of(unlisted, project).endswith(f"#AIPackage-{saved.name}-1")


def test_a_hard_linked_directory_is_compared_file_by_file(tmp_path: Path) -> None:
    """As ``cp -al`` makes one, a file of it then replaced: another model."""
    project = twin_project(tmp_path / "p", "c")
    package = copy_package(project / "demo" / "a")
    want = model_ids(project)[f"demo/a/{package.name}/Manifest.json"]
    tuned = tmp_path / "away" / "tuned.mlpackage"
    shutil.copytree(package, tuned, copy_function=os.link)
    (tuned.parent / "README.md").write_bytes(CARD.format("x").encode())
    assert subject_of(tuned, project) == want
    (weights,) = tuned.rglob("weight.bin")
    weights.unlink()
    weights.write_bytes(b"tuned")
    assert subject_of(tuned, project).endswith("#AIPackage-tuned-1")


def test_a_copied_directorys_file_is_hashed_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Also where several models of the project share the others."""
    project = twin_project(tmp_path / "p", "c")
    for folder in "ab":
        package = copy_package(project / "demo" / folder)
    copied = tmp_path / "away" / package.name
    shutil.copytree(package, copied)
    hashed: list[str] = []

    def spy(path: Path) -> bytes:
        hashed.append(Path(path).relative_to(copied).as_posix())
        return sha256_digest(path)

    monkeypatch.setattr(_model_local, "sha256_digest", spy)
    with pytest.raises(CodedFileNotFoundError):  # a copy of two
        enrich_model(copied, project_target=project)
    assert "Manifest.json" in hashed
    assert len(hashed) == len(set(hashed))
