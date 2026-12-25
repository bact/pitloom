# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom enrich --project-dir`` of one of several models of one name: the
fragment names the model the project's SBOM lists the file as.

See also: tests/assemble/test_fragments_same_name.py (the
merge) and test_model_in_project_directories.py (model directories).
"""

from __future__ import annotations

import errno
import logging
import os
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    _model_enrich,
    _model_in_project,
    _model_local,
    enrich_model,
    generate_project_sbom,
)
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.models import get_wheel_files
from pitloom.id_registry import AI_PACKAGE_TYPE, IdRegistry, RegistryEntry
from pitloom.logging_config import configure_logging, unsaid_lines, warn_once
from pitloom.messages import CodedFileNotFoundError, code_of
from pitloom.messages.fragments import warn_reference_not_found
from tests._model_fixtures import unread_files
from tests._symlink import CAN_SYMLINK
from tests.assemble._same_name_models import (
    CARD,
    model_ids,
    subject_of,
    twin_project,
    write_safetensors,
)

pytestmark = pytest.mark.platform  # files written, linked and compared

log = logging.getLogger("pitloom.test_model_in_project")


@pytest.mark.parametrize("held", ["no-registry", "none-held", "first-held"])
def test_each_file_has_the_id_of_the_projects_sbom(tmp_path: Path, held: str) -> None:
    project = twin_project(tmp_path / "p", "a", "b", "c")
    options: dict[str, Any] = {}
    if held != "no-registry":
        path = tmp_path / "ids.json"  # its root holds the project
        registry = IdRegistry("https://example.org/ids", path=path)
        if held == "first-held":
            registry.generate([project / "demo" / "a"], tmp_path)
        registry.save()
        options["id_registry"] = path
    ids = model_ids(project, **options)
    numbers = sorted(spdx_id.rpartition("-")[2] for spdx_id in ids.values())
    assert numbers == (["1", "1", "2"] if held == "first-held" else ["1", "2", "3"])
    for folder in "abc":
        name = f"demo/{folder}/m.safetensors"
        assert subject_of(project / name, project, **options) == ids[name]


def test_a_model_of_a_format_with_no_reader(tmp_path: Path) -> None:
    """Alone in its folder it is a model, numbered after every one that is
    read; beside a read one, it is that model."""
    project = twin_project(tmp_path / "p", "b")
    flax = unread_files(AiModelFormat.FLAX)["flax_model.msgpack"]
    for folder in ("a", "d"):
        copied = project / "demo" / folder / flax.name
        copied.parent.mkdir(exist_ok=True)
        copied.write_bytes(flax.read_bytes())
    (project / "demo" / "a" / "README.md").write_bytes(CARD.format("a").encode())
    write_safetensors(project / "demo" / "c" / f"{flax.stem}.safetensors", "c")
    (project / "demo" / "c" / "README.md").write_bytes(CARD.format("c").encode())
    write_safetensors(project / "demo" / "d" / "model.safetensors", "d")
    (project / "demo" / "d" / "README.md").write_bytes(CARD.format("d").encode())
    (project / "demo" / "d" / "config.json").write_bytes(b'{"model_type": "bert"}')
    ids = model_ids(project)
    alone, read = f"demo/a/{flax.name}", f"demo/c/{flax.stem}.safetensors"
    assert (ids[alone][-2:], ids[read][-2:]) == ("-2", "-1")
    assert subject_of(project / alone, project) == ids[alone]
    assert subject_of(project / read, project) == ids[read]
    beside = subject_of(project / "demo" / "d" / flax.name, project)
    assert beside == ids["demo/d/model.safetensors"]


def test_a_number_the_registry_holds_is_skipped(tmp_path: Path) -> None:
    project = twin_project(tmp_path / "p", "a", "b")
    plain = model_ids(project)
    registry = IdRegistry("https://example.org/ids", path=tmp_path / "ids.json")
    held = plain["demo/a/m.safetensors"]
    entry = RegistryEntry(held, "0" * 64)
    registry.elements[AI_PACKAGE_TYPE, "p/gone.safetensors"] = entry
    registry.save()
    ids = model_ids(project, id_registry=registry.path)
    name = "demo/b/m.safetensors"
    assert ids[name] != plain[name] and ids[name].endswith("-3")
    assert subject_of(project / name, project, id_registry=registry.path) == ids[name]


@pytest.mark.parametrize("linked", [False, True], ids=["equal-bytes", "hard-link"])
def test_two_models_of_the_same_bytes(tmp_path: Path, linked: bool) -> None:
    """Told apart by the path given."""
    project = twin_project(tmp_path / "p", "a", "b")
    first, second = (project / "demo" / f / "m.safetensors" for f in "ab")
    second.unlink()
    if linked:
        os.link(first, second)
    else:
        second.write_bytes(first.read_bytes())
    ids = model_ids(project)
    want = ids["demo/b/m.safetensors"]
    assert ids["demo/a/m.safetensors"] != want
    assert subject_of(second, project) == want
    # ``..`` in the path: not taken off by its spelling
    assert subject_of(first.parent / ".." / "b" / second.name, project) == want
    if not linked:
        away = tmp_path / "away"
        away.mkdir()
        (away / "README.md").write_bytes(CARD.format("x").encode())
        os.link(second, away / "m.safetensors")  # is of the bytes of both
        with pytest.raises(CodedFileNotFoundError):
            enrich_model(away / "m.safetensors", project_target=project)


@pytest.mark.parametrize("kind", ["hard-link", "copy", "symlink"])
def test_a_link_or_a_copy_is_said_to_be_the_model(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], kind: str
) -> None:
    """The card beside it is another than the model's."""
    project = twin_project(tmp_path / "p", "a", "b")
    want = model_ids(project)["demo/b/m.safetensors"]
    model = project / "demo" / "b" / "m.safetensors"
    away = tmp_path / "away"
    away.mkdir()
    (away / "README.md").write_bytes(CARD.format("x").encode())
    if kind == "hard-link":
        os.link(model, away / "n.safetensors")
    elif kind == "copy":
        (away / "n.safetensors").write_bytes(model.read_bytes())
    elif CAN_SYMLINK:
        (away / "n.safetensors").symlink_to(model)
    else:
        pytest.skip("needs the right to make a symlink")
    capfd.readouterr()
    assert subject_of(away / "n.safetensors", project) == want
    (line,) = capfd.readouterr().err.splitlines()
    assert line.startswith("INFO: model file not found in the project")
    assert line.endswith(
        "same bytes, FILE=demo/b/m.safetensors [input-not-found/project-model]"
    )


def test_a_copy_of_two_models_of_the_same_bytes(tmp_path: Path) -> None:
    """Refused, whatever its name."""
    project = twin_project(tmp_path / "p", "a", "b")
    first, second = (project / "demo" / f / "m.safetensors" for f in "ab")
    second.unlink()
    shutil.copyfile(first, second.with_name("n.safetensors"))
    copied = tmp_path / "n.safetensors"
    shutil.copyfile(first, copied)
    with pytest.raises(CodedFileNotFoundError) as raised:
        enrich_model(copied, project_target=project)
    assert "(demo/a/m.safetensors, demo/b/n.safetensors)" in str(raised.value)


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs the right to make a symlink")
def test_a_folder_above_a_linked_one_is_the_file_systems(tmp_path: Path) -> None:
    project = twin_project(tmp_path / "p", "b")
    (tmp_path / "far" / "deep").mkdir(parents=True)
    write_safetensors(tmp_path / "far" / "m.safetensors", "far")
    (project / "demo" / "b" / "lk").symlink_to(tmp_path / "far" / "deep", True)
    given = Path(project, "demo", "b", "lk", "..", "m.safetensors")
    own = project / "demo" / "b" / "m.safetensors"
    if os.name == "nt":  # takes ``lk\\..`` off by its text: opens the project's
        assert given.read_bytes() == own.read_bytes()
        assert subject_of(given, project) == model_ids(project)["demo/b/m.safetensors"]
        return
    assert given.read_bytes() != own.read_bytes()
    with pytest.raises(CodedFileNotFoundError):
        enrich_model(given, project_target=project)


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs the right to make a symlink")
@pytest.mark.parametrize("src", [False, True], ids=["flat", "src"])
def test_a_file_listed_twice_through_a_linked_folder(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], src: bool
) -> None:
    """setuptools lists the files of both folders, which are on disk the same:
    two models of one file."""
    project = twin_project(tmp_path / "p", "a")
    (project / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["setuptools"]\n'
        b'build-backend = "setuptools.build_meta"\n'
        b'[project]\nname = "demo"\nversion = "1.0"\n[tool.setuptools]\n'
        b'packages = ["demo", "demo.a", "demo.c"]\n'
        + (b'package-dir = {"" = "src"}\n' if src else b"")
        + b'[tool.setuptools.package-data]\n"*" = ["*.safetensors"]\n'
    )
    if src:
        (project / "src").mkdir()
        (project / "demo").rename(project / "src" / "demo")
    package = project / "src" / "demo" if src else project / "demo"
    (package / "c").symlink_to(package / "a", True)
    ids = model_ids(project)
    assert len(set(ids.values())) == 2
    got = {f: subject_of(package / f / "m.safetensors", project) for f in "ac"}
    assert got == {folder: ids[f"demo/{folder}/m.safetensors"] for folder in "ac"}
    # through a link to the project, and with a ``..`` in the path
    (tmp_path / "far").symlink_to(project, True)
    away = tmp_path / "far" / package.relative_to(project)
    for root in (project, tmp_path / "far"):
        assert subject_of(away / "c" / "m.safetensors", root) == got["c"]
    dots = project / ".." / away.relative_to(tmp_path) / "c" / "m.safetensors"
    assert subject_of(dots, project) == got["c"]
    capfd.readouterr()
    # by a path that is neither, it is the first, and that is said
    (tmp_path / "m.safetensors").symlink_to(package / "a" / "m.safetensors")
    (tmp_path / "README.md").write_bytes(CARD.format("x").encode())
    assert subject_of(tmp_path / "m.safetensors", project) == got["a"]
    assert "the first of them, FILE=demo/a/m.safetensors" in capfd.readouterr().err


def _force_include(project: Path, **places: str) -> None:
    with (project / "pyproject.toml").open("a", encoding="utf-8") as config:
        config.write("[tool.hatch.build.targets.wheel.force-include]\n")
        config.writelines(f"'demo/{at}' = '{to}'\n" for at, to in places.items())


def test_a_file_packaged_at_two_places(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """It is the one its path in the project names, though the other listed
    path is the end of that."""
    project = twin_project(tmp_path / "p", "a")
    _force_include(project, a="a")
    ids = model_ids(project)
    assert ids["a/m.safetensors"] != ids["demo/a/m.safetensors"]
    capfd.readouterr()
    model = project / "demo" / "a" / "m.safetensors"
    assert subject_of(model, project) == ids["demo/a/m.safetensors"]
    assert capfd.readouterr().err == ""


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs the right to make a symlink")
def test_hard_links_are_told_apart_by_their_folder(tmp_path: Path) -> None:
    """Also through a link to the folder, whose name says nothing."""
    project = twin_project(tmp_path / "p", "a", "b")
    first, second = (project / "demo" / f / "m.safetensors" for f in "ab")
    second.unlink()
    os.link(first, second)
    (tmp_path / "z").symlink_to(second.parent, True)
    want = model_ids(project)["demo/b/m.safetensors"]
    assert subject_of(tmp_path / "z" / "m.safetensors", project) == want


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs the right to make a symlink")
def test_a_linked_folder_packaged_under_another_name(tmp_path: Path) -> None:
    """The listed paths say nothing of the given one; its spelling does."""
    project = twin_project(tmp_path / "p", "a")
    (project / "demo" / "c").symlink_to(project / "demo" / "a", True)
    _force_include(project, a="x/1", c="x/2")
    ids = model_ids(project)
    given = project / "demo" / "c" / "m.safetensors"
    assert subject_of(given, project) == ids["x/2/m.safetensors"]


def test_a_file_the_build_takes_from_elsewhere(tmp_path: Path) -> None:
    """Hatchling's ``force-include``: equal bytes, told apart by the place."""
    project = twin_project(tmp_path / "p", "c")
    include = "[tool.hatch.build.targets.wheel.force-include]\n"
    for folder in "ab":
        model = tmp_path / "out" / folder / "m.safetensors"
        write_safetensors(model, "one")
        (model.parent / "README.md").write_bytes(CARD.format(folder).encode())
        include += f"'../out/{folder}/m.safetensors' = 'demo/{folder}/m.safetensors'\n"
    with (project / "pyproject.toml").open("ab") as config:
        config.write(include.encode())
    ids = model_ids(project)
    for folder in "ab":
        model = tmp_path / "out" / folder / "m.safetensors"
        assert subject_of(model, project) == ids[f"demo/{folder}/m.safetensors"]


def test_a_file_that_cannot_be_read_for_its_hash_is_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    project = twin_project(tmp_path / "p", "a")
    other = tmp_path / "n.safetensors"
    write_safetensors(other, "other")

    def refuse(path: Path) -> bytes:
        raise OSError(errno.EIO, os.strerror(errno.EIO), str(path))

    monkeypatch.setattr(_model_local, "sha256_digest", refuse)
    enrich_model(other, project_target=project)
    assert "[file-unreadable]" in capfd.readouterr().err


def test_a_registry_does_not_overrule_the_projects_sbom(tmp_path: Path) -> None:
    """One id held for two files goes to one of them; a file the project
    leaves out is none of its models, whatever the registry holds."""
    project = twin_project(tmp_path / "p", "a", "b", "c")
    with (project / "pyproject.toml").open("ab") as config:
        config.write(b'[tool.hatch.build]\nexclude = ["demo/c/**"]\n')
    path = tmp_path / "ids.json"
    registry = IdRegistry("https://example.org/ids", path=path)
    registry.generate([project / "demo"], tmp_path)
    keys = [(AI_PACKAGE_TYPE, f"p/demo/{f}/m.safetensors") for f in "ab"]
    one, two = (registry.elements[key] for key in keys)
    registry.elements[keys[1]] = RegistryEntry(one.spdx_id, two.sha256)
    registry.save()
    ids = model_ids(project, id_registry=path)
    want = ids["demo/b/m.safetensors"]
    assert ids["demo/a/m.safetensors"] == one.spdx_id != want
    model = project / "demo" / "b" / "m.safetensors"
    assert subject_of(model, project, id_registry=path) == want
    with pytest.raises(CodedFileNotFoundError):
        left_out = project / "demo" / "c" / "m.safetensors"
        enrich_model(left_out, project_target=project, id_registry=path)


def test_the_projects_files_are_there_until_its_models_are_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A PDM project's list can be of files made for it: removed once, after
    the scan; and the file is placed before the enrichers run."""
    calls: list[str] = []

    def spied(module: Any, name: str, label: str) -> None:
        real = getattr(module, name)

        def spy(*args: Any, **kwargs: Any) -> Any:
            calls.append(label)
            return real(*args, **kwargs)

        monkeypatch.setattr(module, name, spy)

    def files(*args: Any, **kwargs: Any) -> Any:
        root, listed, cleanup = get_wheel_files(*args, **kwargs)

        def cleaned() -> None:
            calls.append("cleanup")
            cleanup()

        return root, listed, cleaned

    monkeypatch.setattr(_model_enrich, "get_wheel_files", files)
    spied(_model_in_project, "scan_project_for_ai_models", "scan")
    spied(_model_enrich, "run_model_enrichers", "enrich")
    project = twin_project(tmp_path / "p", "a", "b")
    enrich_model(project / "demo/b/m.safetensors", project_target=project)
    assert calls == ["scan", "cleanup", "enrich"]


def test_a_file_changed_since_the_registry_was_made(tmp_path: Path) -> None:
    """The registry's id is of the old content: the SBOM has a new one."""
    project = twin_project(tmp_path / "p", "a", "b")
    path = tmp_path / "ids.json"
    registry = IdRegistry("https://example.org/ids", path=path)
    registry.generate([project / "demo"], tmp_path)
    registry.save()
    model = project / "demo" / "b" / "m.safetensors"
    held = registry.elements[AI_PACKAGE_TYPE, "p/demo/b/m.safetensors"].spdx_id
    write_safetensors(model, "retrained")
    ids = model_ids(project, id_registry=path)
    want = ids["demo/b/m.safetensors"]
    assert want != held
    assert subject_of(model, project, id_registry=path) == want


@pytest.mark.parametrize("folders", [("a",), ("a", "b")], ids=["one", "two"])
def test_a_file_that_is_no_model_of_the_project_is_refused(
    tmp_path: Path, folders: tuple[str, ...]
) -> None:
    project = twin_project(tmp_path / "p", *folders)
    other = tmp_path / "m.safetensors"
    write_safetensors(other, "other")
    with pytest.raises(CodedFileNotFoundError) as raised:
        enrich_model(other, project_target=project)
    assert code_of(raised.value) == "input-not-found/project-model"
    named = ", ".join(f"demo/{folder}/m.safetensors" for folder in folders)
    assert f"({named})" in str(raised.value)


def test_a_file_of_a_name_the_project_has_not_is_not_refused(tmp_path: Path) -> None:
    project = twin_project(tmp_path / "p", "a")
    other = tmp_path / "n.safetensors"
    write_safetensors(other, "other")
    (tmp_path / "README.md").write_bytes(CARD.format("x").encode())
    assert subject_of(other, project).endswith("#AIPackage-n-0")


def test_the_models_beside_it_are_read_in_silence(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    project = twin_project(tmp_path / "p", "a", "b")
    (project / "demo" / "a" / "bad.safetensors").write_bytes(b"\x02" + bytes(7) + b"{x")
    generate_project_sbom(project)
    assert "bad.safetensors" in capfd.readouterr().err  # the project's run says it
    enrich_model(project / "demo" / "b" / "m.safetensors", project_target=project)
    assert "bad.safetensors" not in capfd.readouterr().err


def test_lines_are_written_again_after_the_block(
    capfd: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    with pytest.raises(ValueError, match="stop"), unsaid_lines():
        warn_reference_not_found(log, spdx_id="u#1", prop="to", reference="u#2")
        warn_once(log, "key", "said once")  # is still to be said
        raise ValueError("stop")
    assert capfd.readouterr().err == ""
    warn_reference_not_found(log, spdx_id="u#1", prop="to", reference="u#2")
    for _ in range(2):
        warn_once(log, "key", "said once")
    err = capfd.readouterr().err
    assert "ELEMENT=u#1" in err
    assert err.count("said once") == 1
