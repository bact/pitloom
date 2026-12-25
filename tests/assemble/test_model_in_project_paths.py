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
    _model_in_project,
    _model_local,
    enrich_model,
)
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.id_registry import IdRegistry
from pitloom.messages import CodedFileNotFoundError
from tests._model_fixtures import unread_files
from tests._symlink import CAN_SYMLINK
from tests.assemble._same_name_models import (
    CARD,
    copy_package,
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
    """``b/lk/..`` is not ``b`` on POSIX: the path does not say that the file is
    the one packaged in ``b``. On Windows it is ``b``, whose file is another."""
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
    write_safetensors(tmp_path / "b" / "m.safetensors", "beside the link")
    capfd.readouterr()
    given = tmp_path / "b" / "lk" / ".." / "m.safetensors"
    if os.name == "nt":  # takes ``lk\\..`` off by its text
        assert b"beside the link" in given.read_bytes()
        with pytest.raises(CodedFileNotFoundError, match="one of the models there"):
            enrich_model(given, project_target=project)
        return
    assert b"beside the link" not in given.read_bytes()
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


def _force_include(project: Path, *places: tuple[str, str]) -> None:
    with (project / "pyproject.toml").open("a", encoding="utf-8") as config:
        config.write("[tool.hatch.build.targets.wheel.force-include]\n")
        config.writelines(f"'{at}' = '{to}'\n" for at, to in places)


@pytest.mark.parametrize("to", ["d/{}", "{}", "aaa/{}"])
def test_another_file_of_a_model_names_that_model(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], to: str
) -> None:
    """Its own listed path tells which, not that of the model's main file."""
    project = twin_project(tmp_path / "p", "a")
    flax = unread_files(AiModelFormat.FLAX)["flax_model.msgpack"]
    folder = project / "demo" / "a"
    (folder / "m.safetensors").rename(folder / "model.safetensors")
    (folder / "config.json").write_bytes(b'{"model_type": "bert"}')
    (folder / flax.name).write_bytes(flax.read_bytes())
    _force_include(project, (f"demo/a/{flax.name}", to.format(flax.name)))
    ids = model_ids(project)
    want = ids[f"demo/a/{flax.name}"]
    assert ids[to.format(flax.name)] != want
    capfd.readouterr()
    assert subject_of(folder / flax.name, project) == want
    assert "[input-not-found/project-model]" not in capfd.readouterr().err


@pytest.mark.parametrize("checkout", ["checkout", "aaa"])
def test_a_model_directory_packaged_twice(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], checkout: str
) -> None:
    project = twin_project(tmp_path / checkout, "a")
    package = copy_package(project / "demo" / "pk")
    write_safetensors(package.with_suffix(".safetensors"), "beside")
    _force_include(project, ("demo", "aaa/demo"))
    subject = subject_of(package, project)
    names = {name for name, held in model_ids(project).items() if held == subject}
    assert names
    assert all(name.startswith("demo/pk/") for name in names)
    capfd.readouterr()
    subject_of(package, project)
    assert "[input-not-found/project-model]" not in capfd.readouterr().err


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs the right to make a symlink")
def test_a_file_name_or_the_end_of_a_path_says_nothing(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """Of a file packaged at two places, neither the given one."""
    project = twin_project(tmp_path / "p", "c")
    model = project / "out" / "a" / "m.safetensors"
    write_safetensors(model, "one")
    (model.parent / "README.md").write_bytes(CARD.format("a").encode())
    _force_include(
        project,
        ("out/a/m.safetensors", "x/m.safetensors"),
        ("out/a", "a"),
        ("out/a/README.md", "README.md"),
    )
    ids = model_ids(project)
    first = min(ids["x/m.safetensors"], ids["a/m.safetensors"])
    link = project / "scratch" / "a"
    link.parent.mkdir()
    link.symlink_to(model.parent, True)
    for given in (model, link / "m.safetensors"):
        capfd.readouterr()
        assert subject_of(given, project) == first
        assert "taken as the first of them" in capfd.readouterr().err


def test_a_twice_packaged_file_in_another_letter_case(tmp_path: Path) -> None:
    project = twin_project(tmp_path / "p", "a")
    _force_include(project, ("demo/a", "aaa"))
    given = project / "demo" / "A" / "M.safetensors"
    if not given.exists():
        pytest.skip("needs a file system that folds case")
    assert subject_of(given, project) == model_ids(project)["demo/a/m.safetensors"]


def test_a_copy_lists_no_folder_for_each_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cost of a file that is none of them is not that of their folders."""
    project = twin_project(tmp_path / "p", "a", "b", "c")
    want = model_ids(project)["demo/b/m.safetensors"]
    copied = tmp_path / "m.safetensors"
    copied.write_bytes((project / "demo" / "b" / "m.safetensors").read_bytes())
    (tmp_path / "README.md").write_bytes(CARD.format("x").encode())
    listed: list[str] = []
    monkeypatch.setattr(_model_in_project, "on_disk_name", listed.append)
    assert subject_of(copied, project) == want
    assert not listed
