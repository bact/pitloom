# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom enrich --project-dir`` of one of several models of one name: the
fragment names the model the project's SBOM lists the file as.

See also: tests/assemble/test_fragments_same_name.py (the merge).
"""

from __future__ import annotations

import errno
import json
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
from pitloom.core.file_hash import sha256_digest
from pitloom.core.models import get_wheel_files
from pitloom.id_registry import AI_PACKAGE_TYPE, IdRegistry, RegistryEntry
from pitloom.logging_config import configure_logging, unsaid_lines, warn_once
from pitloom.messages import CodedFileNotFoundError, code_of
from pitloom.messages.fragments import warn_reference_not_found
from tests._model_fixtures import copy_directory_fixture, fixture_path, unread_files
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform  # files written, linked and compared

log = logging.getLogger("pitloom.test_model_in_project")

_CARD = "---\ndatasets:\n- org/{}\n---\n"


def _safetensors(path: Path, mark: str) -> None:
    header = json.dumps({"__metadata__": {"mark": mark}}).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(len(header).to_bytes(8, "little") + header)


def _project(root: Path, *folders: str) -> Path:
    """A project with a model ``m`` and its card in each of *folders*."""
    for folder in folders:
        _safetensors(root / "demo" / folder / "m.safetensors", folder)
        card = root / "demo" / folder / "README.md"
        card.write_bytes(_CARD.format(folder).encode())
    (root / "demo" / "__init__.py").write_bytes(b"")
    (root / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        b'[project]\nname = "demo"\nversion = "1.0"\n'
    )
    return root


def _models(project: Path, **options: Any) -> dict[str, str]:
    """Each model's id in the project's SBOM, by the path of its file; the
    registry stays without the ids the run adds."""
    registry = options.get("id_registry")
    before = registry.read_bytes() if registry else b""
    graph = json.loads(generate_project_sbom(project, **options))["@graph"]
    if registry:
        registry.write_bytes(before)
    held = {e["spdxId"]: e for e in graph if "spdxId" in e}
    return {
        held[to]["name"]: held[e["from"]]["spdxId"]
        for e in graph
        if e["type"] == "Relationship"
        and held.get(e["from"], {}).get("type") == "ai_AIPackage"
        for to in e["to"]
        if held.get(to, {}).get("type") == "software_File"
    }


def _subject(model: Path, project: Path, **options: Any) -> str:
    """The id a fragment of *model* is about."""
    graph = json.loads(enrich_model(model, project_target=project, **options))["@graph"]
    (subject,) = {
        e["subject"]
        for e in graph
        if e["type"] == "Annotation" and '"enrichment"' in e["statement"]
    }
    return str(subject)


@pytest.mark.parametrize("held", ["no-registry", "none-held", "first-held"])
def test_each_file_has_the_id_of_the_projects_sbom(tmp_path: Path, held: str) -> None:
    project = _project(tmp_path / "p", "a", "b", "c")
    options: dict[str, Any] = {}
    if held != "no-registry":
        path = tmp_path / "ids.json"  # its root holds the project
        registry = IdRegistry("https://example.org/ids", path=path)
        if held == "first-held":
            registry.generate([project / "demo" / "a"], tmp_path)
        registry.save()
        options["id_registry"] = path
    ids = _models(project, **options)
    numbers = sorted(spdx_id.rpartition("-")[2] for spdx_id in ids.values())
    assert numbers == (["1", "1", "2"] if held == "first-held" else ["1", "2", "3"])
    for folder in "abc":
        name = f"demo/{folder}/m.safetensors"
        assert _subject(project / name, project, **options) == ids[name]


def test_a_model_of_a_format_with_no_reader(tmp_path: Path) -> None:
    """Alone in its folder it is a model, numbered after every one that is
    read; beside a read one, it is that model."""
    project = _project(tmp_path / "p", "b")
    flax = unread_files(AiModelFormat.FLAX)["flax_model.msgpack"]
    for folder in ("a", "d"):
        copied = project / "demo" / folder / flax.name
        copied.parent.mkdir(exist_ok=True)
        copied.write_bytes(flax.read_bytes())
    (project / "demo" / "a" / "README.md").write_bytes(_CARD.format("a").encode())
    _safetensors(project / "demo" / "c" / f"{flax.stem}.safetensors", "c")
    (project / "demo" / "c" / "README.md").write_bytes(_CARD.format("c").encode())
    _safetensors(project / "demo" / "d" / "model.safetensors", "d")
    (project / "demo" / "d" / "README.md").write_bytes(_CARD.format("d").encode())
    (project / "demo" / "d" / "config.json").write_bytes(b'{"model_type": "bert"}')
    ids = _models(project)
    alone, read = f"demo/a/{flax.name}", f"demo/c/{flax.stem}.safetensors"
    assert (ids[alone][-2:], ids[read][-2:]) == ("-2", "-1")
    assert _subject(project / alone, project) == ids[alone]
    assert _subject(project / read, project) == ids[read]
    beside = _subject(project / "demo" / "d" / flax.name, project)
    assert beside == ids["demo/d/model.safetensors"]


def test_a_number_the_registry_holds_is_skipped(tmp_path: Path) -> None:
    project = _project(tmp_path / "p", "a", "b")
    plain = _models(project)
    registry = IdRegistry("https://example.org/ids", path=tmp_path / "ids.json")
    held = plain["demo/a/m.safetensors"]
    entry = RegistryEntry(held, "0" * 64)
    registry.elements[AI_PACKAGE_TYPE, "p/gone.safetensors"] = entry
    registry.save()
    ids = _models(project, id_registry=registry.path)
    name = "demo/b/m.safetensors"
    assert ids[name] != plain[name] and ids[name].endswith("-3")
    assert _subject(project / name, project, id_registry=registry.path) == ids[name]


@pytest.mark.parametrize("linked", [False, True], ids=["equal-bytes", "hard-link"])
def test_two_models_of_the_same_bytes(tmp_path: Path, linked: bool) -> None:
    """Told apart by the path given; a link to one is that one."""
    project = _project(tmp_path / "p", "a", "b")
    first, second = (project / "demo" / f / "m.safetensors" for f in "ab")
    second.unlink()
    if linked:
        os.link(first, second)
    else:
        second.write_bytes(first.read_bytes())
    ids = _models(project)
    want = ids["demo/b/m.safetensors"]
    assert ids["demo/a/m.safetensors"] != want
    assert _subject(second, project) == want
    # ``..`` in the path: not taken off by its spelling
    assert _subject(first.parent / ".." / "b" / second.name, project) == want
    if not linked:
        away = tmp_path / "away"
        away.mkdir()
        (away / "README.md").write_bytes(_CARD.format("x").encode())
        os.link(second, away / "m.safetensors")
        assert _subject(away / "m.safetensors", project) == want


def test_a_link_and_a_copy_are_the_model_of_their_content(tmp_path: Path) -> None:
    project = _project(tmp_path / "p", "a", "b")
    want = _models(project)["demo/b/m.safetensors"]
    model = project / "demo" / "b" / "m.safetensors"
    away = tmp_path / "away"
    away.mkdir()
    (away / "README.md").write_bytes(_CARD.format("x").encode())
    (away / "m.safetensors").write_bytes(model.read_bytes())
    assert _subject(away / "m.safetensors", project) == want
    (away / "m.safetensors").unlink()
    os.link(model, away / "m.safetensors")
    assert _subject(away / "m.safetensors", project) == want


def _package(folder: Path) -> Path:
    package = copy_directory_fixture(AiModelFormat.COREML_PACKAGE, folder)
    (folder / "README.md").write_bytes(_CARD.format("package").encode())
    return package


def test_a_model_directory_and_a_copy_of_one(tmp_path: Path) -> None:
    project = _project(tmp_path / "p", "c")
    for folder in "ab":
        package = _package(project / "demo" / folder)
    ids = _models(project)  # of the same bytes: told apart by the place
    assert _subject(package, project) == ids[f"demo/b/{package.name}/Manifest.json"]
    with (package / "Manifest.json").open("ab") as manifest:
        manifest.write(b" ")
    ids = _models(project)
    want = ids[f"demo/b/{package.name}/Manifest.json"]
    assert ids[f"demo/a/{package.name}/Manifest.json"] != want
    assert _subject(package, project) == want
    copied = tmp_path / "away" / package.name
    shutil.copytree(package, copied)
    (copied.parent / "README.md").write_bytes(_CARD.format("x").encode())
    assert _subject(copied, project) == want
    with (copied / "Manifest.json").open("ab") as manifest:
        manifest.write(b" ")
    with pytest.raises(CodedFileNotFoundError):
        enrich_model(copied, project_target=project)


def test_a_model_directory_that_is_another_serialisation(tmp_path: Path) -> None:
    project = _project(tmp_path / "p", "a")
    folder = project / "demo" / "b"
    package = _package(folder)
    _safetensors(folder / f"{package.stem}.safetensors", "b")
    (folder / "config.json").write_bytes(b'{"model_type": "bert"}')
    ids = _models(project)
    want = ids[f"demo/b/{package.stem}.safetensors"]
    assert ids[f"demo/b/{package.name}/Manifest.json"] == want
    assert _subject(package, project) == want
    # ``..`` in the paths: the file system is asked
    given = folder / ".." / "b" / package.name
    assert _subject(given, folder / ".." / "..") == want
    copied = tmp_path / "away" / package.name
    shutil.copytree(package, copied)
    shutil.copy(folder / "README.md", copied.parent)
    assert _subject(copied, project) == want


def test_a_copy_of_two_models_of_the_same_bytes(tmp_path: Path) -> None:
    """The name says which; where it does not, the copy is of none."""
    project = _project(tmp_path / "p", "a", "b")
    first, second = (project / "demo" / f / "m.safetensors" for f in "ab")
    second.unlink()
    second = second.with_name("n.safetensors")
    second.write_bytes(first.read_bytes())
    away = tmp_path / "away"
    away.mkdir()
    (away / "README.md").write_bytes(_CARD.format("x").encode())
    for name in ("m", "n"):
        shutil.copyfile(first, away / f"{name}.safetensors")
    ids = _models(project)
    want = ids["demo/b/n.safetensors"]
    assert _subject(away / "n.safetensors", project) == want
    _safetensors(project / "demo" / "c" / "m.safetensors", "a")
    with pytest.raises(CodedFileNotFoundError):
        enrich_model(away / "m.safetensors", project_target=project)


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs the right to make a symlink")
def test_a_folder_above_a_linked_one_is_the_file_systems(tmp_path: Path) -> None:
    project = _project(tmp_path / "p", "b")
    (tmp_path / "far" / "deep").mkdir(parents=True)
    _safetensors(tmp_path / "far" / "m.safetensors", "far")
    (project / "demo" / "b" / "lk").symlink_to(tmp_path / "far" / "deep", True)
    given = os.path.join(project, "demo", "b", "lk", "..", "m.safetensors")
    with pytest.raises(CodedFileNotFoundError):
        enrich_model(given, project_target=project)


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs the right to make a symlink")
@pytest.mark.parametrize("src", [False, True], ids=["flat", "src"])
def test_a_file_listed_twice_through_a_linked_folder(tmp_path: Path, src: bool) -> None:
    """setuptools lists the files of both folders, which are on disk the same:
    two models of one file."""
    project = _project(tmp_path / "p", "a")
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
    ids = _models(project)
    assert len(set(ids.values())) == 2
    got = {f: _subject(package / f / "m.safetensors", project) for f in "ac"}
    first = ids["demo/a/m.safetensors"]
    assert got == {"a": first, "c": first if src else ids["demo/c/m.safetensors"]}


def test_a_model_directory_that_holds_model_files(tmp_path: Path) -> None:
    """It is the model that lists its marker file, never one of a model file
    beside that in it."""
    project = _project(tmp_path / "p", "a")
    saved = copy_directory_fixture(AiModelFormat.TF_SAVEDMODEL, project / "demo" / "b")
    (saved.parent / "README.md").write_bytes(_CARD.format("saved").encode())
    _safetensors(saved / "a.safetensors", "inner")
    alone = _subject(saved, project)  # the SBOM lists the files in it only
    assert alone.endswith(f"#AIPackage-{saved.name}-1")
    assert alone not in _models(project).values()
    (saved / "a.safetensors").unlink()
    shutil.copy(fixture_path(AiModelFormat.ONNX), saved / "a.onnx")
    _safetensors(saved / "model.safetensors", "whole")
    (saved / "config.json").write_bytes(b'{"model_type": "bert"}')
    ids = _models(project)
    want = ids[f"demo/b/{saved.name}/saved_model.pb"]
    assert want == ids[f"demo/b/{saved.name}/model.safetensors"]
    assert want != ids[f"demo/b/{saved.name}/a.onnx"]
    assert _subject(saved, project) == want
    copied = tmp_path / "away" / saved.name
    shutil.copytree(saved, copied)
    shutil.copy(saved.parent / "README.md", copied.parent)
    assert _subject(copied, project) == want


def test_a_file_the_build_takes_from_elsewhere(tmp_path: Path) -> None:
    """Hatchling's ``force-include``: equal bytes, told apart by the place."""
    project = _project(tmp_path / "p", "c")
    include = "[tool.hatch.build.targets.wheel.force-include]\n"
    for folder in "ab":
        model = tmp_path / "out" / folder / "m.safetensors"
        _safetensors(model, "one")
        (model.parent / "README.md").write_bytes(_CARD.format(folder).encode())
        include += f"'../out/{folder}/m.safetensors' = 'demo/{folder}/m.safetensors'\n"
    with (project / "pyproject.toml").open("ab") as config:
        config.write(include.encode())
    ids = _models(project)
    for folder in "ab":
        model = tmp_path / "out" / folder / "m.safetensors"
        assert _subject(model, project) == ids[f"demo/{folder}/m.safetensors"]


def test_a_file_that_cannot_be_read_for_its_hash_is_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    project = _project(tmp_path / "p", "a")
    other = tmp_path / "n.safetensors"
    _safetensors(other, "other")

    def refuse(path: Path) -> bytes:
        raise OSError(errno.EIO, os.strerror(errno.EIO), str(path))

    monkeypatch.setattr(_model_local, "sha256_digest", refuse)
    enrich_model(other, project_target=project)
    assert "[file-unreadable]" in capfd.readouterr().err


def test_a_copied_directorys_file_is_hashed_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Also where several models of the project share the others."""
    project = _project(tmp_path / "p", "c")
    for folder in "ab":
        package = _package(project / "demo" / folder)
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


def test_a_registry_does_not_overrule_the_projects_sbom(tmp_path: Path) -> None:
    """One id held for two files goes to one of them; a file the project
    leaves out is none of its models, whatever the registry holds."""
    project = _project(tmp_path / "p", "a", "b", "c")
    with (project / "pyproject.toml").open("ab") as config:
        config.write(b'[tool.hatch.build]\nexclude = ["demo/c/**"]\n')
    path = tmp_path / "ids.json"
    registry = IdRegistry("https://example.org/ids", path=path)
    registry.generate([project / "demo"], tmp_path)
    keys = [(AI_PACKAGE_TYPE, f"p/demo/{f}/m.safetensors") for f in "ab"]
    one, two = (registry.elements[key] for key in keys)
    registry.elements[keys[1]] = RegistryEntry(one.spdx_id, two.sha256)
    registry.save()
    ids = _models(project, id_registry=path)
    want = ids["demo/b/m.safetensors"]
    assert ids["demo/a/m.safetensors"] == one.spdx_id != want
    model = project / "demo" / "b" / "m.safetensors"
    assert _subject(model, project, id_registry=path) == want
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
    project = _project(tmp_path / "p", "a", "b")
    enrich_model(project / "demo/b/m.safetensors", project_target=project)
    assert calls == ["scan", "cleanup", "enrich"]


def test_a_file_changed_since_the_registry_was_made(tmp_path: Path) -> None:
    """The registry's id is of the old content: the SBOM has a new one."""
    project = _project(tmp_path / "p", "a", "b")
    path = tmp_path / "ids.json"
    registry = IdRegistry("https://example.org/ids", path=path)
    registry.generate([project / "demo"], tmp_path)
    registry.save()
    model = project / "demo" / "b" / "m.safetensors"
    held = registry.elements[AI_PACKAGE_TYPE, "p/demo/b/m.safetensors"].spdx_id
    _safetensors(model, "retrained")
    ids = _models(project, id_registry=path)
    want = ids["demo/b/m.safetensors"]
    assert want != held
    assert _subject(model, project, id_registry=path) == want


@pytest.mark.parametrize("folders", [("a",), ("a", "b")], ids=["one", "two"])
def test_a_file_that_is_no_model_of_the_project_is_refused(
    tmp_path: Path, folders: tuple[str, ...]
) -> None:
    project = _project(tmp_path / "p", *folders)
    other = tmp_path / "m.safetensors"
    _safetensors(other, "other")
    with pytest.raises(CodedFileNotFoundError) as raised:
        enrich_model(other, project_target=project)
    assert code_of(raised.value) == "input-not-found/project-model"
    assert "FILE=demo/a/m.safetensors" in str(raised.value)


def test_a_file_of_a_name_the_project_has_not_is_not_refused(tmp_path: Path) -> None:
    project = _project(tmp_path / "p", "a")
    other = tmp_path / "n.safetensors"
    _safetensors(other, "other")
    (tmp_path / "README.md").write_bytes(_CARD.format("x").encode())
    assert _subject(other, project).endswith("#AIPackage-n-1")


def test_the_models_beside_it_are_read_in_silence(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    project = _project(tmp_path / "p", "a", "b")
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
