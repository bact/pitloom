# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which of several models a path given to ``loom enrich --project-dir`` is:
never told by a folder above the project, a name or a hard link.

See also: tests/assemble/test_model_in_project.py.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from pitloom.assemble import (
    _model_local,
    enrich_model,
)
from pitloom.id_registry import IdRegistry
from pitloom.messages import CodedFileNotFoundError
from tests._symlink import CAN_SYMLINK
from tests.assemble._same_name_models import (
    CARD,
    model_ids,
    subject_of,
    twin_project,
    write_safetensors,
)

pytestmark = pytest.mark.platform  # files written, linked and compared


@pytest.mark.parametrize("checkout", ["checkout", "mypkg"])
def test_the_folder_a_project_is_in_says_nothing(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], checkout: str
) -> None:
    """Also where a listed path is the end of the given one."""
    project = twin_project(tmp_path / checkout, "a")
    (project / "demo").rename(project / "models")
    with (project / "pyproject.toml").open("a", encoding="utf-8") as config:
        config.write('[tool.hatch.build.targets.wheel]\npackages = ["models"]\n')
        config.write("[tool.hatch.build.targets.wheel.force-include]\n")
        config.write('"models" = "mypkg/models"\n')
    ids = model_ids(project)
    want = ids["models/a/m.safetensors"]
    assert ids["mypkg/models/a/m.safetensors"] != want
    capfd.readouterr()
    assert subject_of(project / "models" / "a" / "m.safetensors", project) == want
    assert capfd.readouterr().err == ""


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs the right to make a symlink")
def test_dots_after_a_link_are_the_file_systems(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """``b/lk/..`` is not ``b``: the path does not say that the file is the one
    packaged in ``b``."""
    project = twin_project(tmp_path / "p", "c")
    data = tmp_path / "data" / "a"
    write_safetensors(data / "m.safetensors", "one")
    (data / "README.md").write_bytes(CARD.format("a").encode())
    (data / "sub").mkdir()
    with (project / "pyproject.toml").open("a", encoding="utf-8") as config:
        config.write("[tool.hatch.build.targets.wheel.force-include]\n")
        config.write('"../data/a/m.safetensors" = "a/m.safetensors"\n')
        config.write('"../data/a" = "b"\n')
    ids = model_ids(project)
    assert ids["a/m.safetensors"] != ids["b/m.safetensors"]
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "lk").symlink_to(data / "sub", True)
    capfd.readouterr()
    given = tmp_path / "b" / "lk" / ".." / "m.safetensors"
    assert subject_of(given, project) in ids.values()
    assert "as just one model" in capfd.readouterr().err


@pytest.mark.parametrize("top", [False, True], ids=["two-folders", "top-level"])
def test_a_hard_link_of_two_models_is_neither(tmp_path: Path, top: bool) -> None:
    """Two files of the project, each with its card, are not one packaged
    twice; no name says which the third is."""
    project = twin_project(tmp_path / "p", "a", "b")
    first, second = (project / "demo" / f / "m.safetensors" for f in "ab")
    second.unlink()
    os.link(first, second)
    if top:
        (project / "top").mkdir()
        first = first.rename(project / "top" / first.name)
        (project / "demo" / "a" / "README.md").rename(project / "top" / "README.md")
        with (project / "pyproject.toml").open("a", encoding="utf-8") as config:
            config.write("[tool.hatch.build.targets.wheel.force-include]\n")
            config.write('"top/m.safetensors" = "m.safetensors"\n')
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / "README.md").write_bytes(CARD.format("b").encode())
    os.link(second, cache / "m.safetensors")
    ids = model_ids(project)
    assert len(set(ids.values())) == 2
    with pytest.raises(CodedFileNotFoundError) as raised:
        enrich_model(cache / "m.safetensors", project_target=project)
    assert "demo/b/m.safetensors" in str(raised.value)
    assert subject_of(second, project) == ids["demo/b/m.safetensors"]


@pytest.mark.parametrize("spelt", ["demo/B/m", "demo/b/M"], ids=["folder", "name"])
def test_a_path_in_another_letter_case(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], spelt: str
) -> None:
    """The one of two hard links it names, where the file system folds case;
    elsewhere a linked folder stands in for that."""
    project = twin_project(tmp_path / "p", "a", "b")
    first, second = (project / "demo" / f / "m.safetensors" for f in "ab")
    second.unlink()
    os.link(first, second)
    want = model_ids(project)["demo/b/m.safetensors"]
    given = project / f"{spelt}.safetensors"
    if not given.exists():
        if spelt.endswith("M") or not CAN_SYMLINK:
            pytest.skip("needs a file system that folds case")
        (tmp_path / "B").symlink_to(second.parent, True)
        given = tmp_path / "B" / "m.safetensors"
    capfd.readouterr()
    assert subject_of(given, project) == want
    assert capfd.readouterr().err == ""


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs the right to make a symlink")
def test_a_link_to_one_of_two_hard_links_is_that_one(tmp_path: Path) -> None:
    project = twin_project(tmp_path / "p", "a", "b")
    first, second = (project / "demo" / f / "m.safetensors" for f in "ab")
    second.unlink()
    os.link(first, second)
    (tmp_path / "n.safetensors").symlink_to(second)
    (tmp_path / "README.md").write_bytes(CARD.format("x").encode())
    want = model_ids(project)["demo/b/m.safetensors"]
    assert subject_of(tmp_path / "n.safetensors", project) == want


def test_a_model_outside_the_registrys_root_is_not_hashed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = twin_project(tmp_path / "p", "a")
    registry = IdRegistry("https://example.org/ids", path=tmp_path / "r" / "ids.json")
    (tmp_path / "r").mkdir()
    registry.save()
    hashed: list[Path] = []
    monkeypatch.setattr(_model_local, "sha256_digest", hashed.append)
    model = project / "demo" / "a" / "m.safetensors"
    assert subject_of(model, project, id_registry=registry.path)
    assert not hashed


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs the right to make a symlink")
def test_a_linked_file_packaged_beside_its_target(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """Through a link to its folder it is the linked one; a link to the target
    is of both, one file on disk, and the first is taken."""
    project = twin_project(tmp_path / "p", "a", "b")
    first, second = (project / "demo" / f / "m.safetensors" for f in "ab")
    second.unlink()
    second.symlink_to(first)
    ids = model_ids(project)
    (tmp_path / "z").symlink_to(second.parent, True)
    capfd.readouterr()
    linked = tmp_path / "z" / "m.safetensors"
    assert subject_of(linked, project) == ids["demo/b/m.safetensors"]
    assert capfd.readouterr().err == ""
    (tmp_path / "n.safetensors").symlink_to(first)
    (tmp_path / "README.md").write_bytes(CARD.format("x").encode())
    given = tmp_path / "n.safetensors"
    assert subject_of(given, project) == ids["demo/a/m.safetensors"]
    assert "the first of them, FILE=demo/a/m" in capfd.readouterr().err
