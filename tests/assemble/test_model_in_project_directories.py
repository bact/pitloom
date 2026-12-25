# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom enrich --project-dir`` of a model directory: the fragment names the
model that the project's SBOM lists its marker file under.

See also: tests/assemble/test_model_in_project.py (model files).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from pitloom.assemble import (
    enrich_model,
)
from pitloom.core.ai_metadata import AiModelFormat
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


def test_a_model_directory_is_the_one_at_its_path(tmp_path: Path) -> None:
    """A copy of one is refused: only a file is known by its bytes."""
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
    with pytest.raises(CodedFileNotFoundError) as raised:
        enrich_model(copied, project_target=project)
    listed = f"(demo/a/{package.name}, demo/b/{package.name})"
    assert listed in str(raised.value)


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
