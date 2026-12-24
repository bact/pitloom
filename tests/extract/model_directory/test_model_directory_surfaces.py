# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A directory that is a model (a Core ML ``.mlpackage`` or ``.mlmodelc``, a
SavedModel, an Orbax checkpoint) on every surface: ``loom model DIR``, ``loom
model`` on its parent folder, the library's model route, a project, the
Hatchling hook and a wheel give one ``ai_AIPackage`` named after the
directory that ``contains`` each file in it; a model file inside it (the
``model.mlmodel`` of an ``.mlpackage``) is a file of it, never a model of its
own. Beside a read model file and a ``config.json`` it is another
serialisation of that model. The SBOM is schema-valid, the same bytes
whatever the order things are found in, and the ID registry gives the
directory's package a stable id.

See also: test_directory_formats.py (the recogniser) and
test_model_directory_walk.py (the files of a directory on disk).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    generate,
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.model_member import LINK_OUT_OF_FOLDER
from pitloom.extract import scanner_project
from pitloom.extract._model_directory import DirectoryCandidate
from pitloom.extract.model_target import resolve_sbom_target
from pitloom.id_registry import AI_PACKAGE_TYPE, FILE_TYPE
from pitloom.logging_config import CODE_ATTR
from tests._loom_child import run_loom
from tests._model_fixtures import (
    DIRECTORY_FIXTURES,
    DIRECTORY_FORMATS,
    UNREAD_DIRECTORY_FORMATS,
    copy_directory_fixture,
    directory_fixture,
    fixture_path,
    unread_files,
    write_model_project,
)
from tests._path_leak import assert_no_path
from tests._spdx3_validate import assert_spdx3_valid
from tests._symlink import CAN_SYMLINK
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom
from tests.extract.model_grouping._grouping_fixtures import make_hf_folder
from tests.registry_helpers import make_registry

pytestmark = pytest.mark.platform

_F = AiModelFormat
_SURFACES = [
    "cli-dir",
    "cli-folder",
    "library-model",
    "library",
    "project",
    "hook",
    "wheel",
]
_OWN = "Files of the model directory"
_OTHER = "Other serialisations of the model, not read"


def _codes(caplog: pytest.LogCaptureFixture, code: str) -> int:
    return sum(getattr(r, CODE_ATTR, None) == code for r in caplog.records)


def _members(folder: Path, prefix: str) -> dict[str, bytes]:
    return {
        f"{prefix}{p.relative_to(folder).as_posix()}": p.read_bytes()
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


def _write(surface: str, fmt: AiModelFormat, tmp_path: Path) -> Path:
    """The SBOM *surface* writes of *fmt*'s fixture directory, alone in its
    folder."""
    out = tmp_path / "out.spdx3.json"
    if surface.startswith(("cli", "library")):
        directory = copy_directory_fixture(fmt, tmp_path / "models")
        target = directory.parent if surface == "cli-folder" else directory
        if surface == "library-model":
            generate_model_sbom(target, output_path=out)
        elif surface == "library":
            generate(target, output_path=out)
        else:
            done = run_loom(["model", str(target), "-o", str(out)], tmp_path)
            assert done.returncode == 0, done.stderr
            unread = fmt in UNREAD_DIRECTORY_FORMATS
            assert done.stderr.count(b"[no-reader]") == unread
    elif surface == "wheel":
        source = directory_fixture(fmt)
        members = _members(source, f"demo/{source.name}/")
        members["demo/__init__.py"] = b""
        generate_wheel_sbom(
            write_model_wheel(tmp_path / "dist", members), output_path=out
        )
    else:
        project = write_model_project(tmp_path / "proj", [])
        copy_directory_fixture(fmt, project / "demo")
        if surface == "project":
            generate_project_sbom(project, output_path=out, offline=True)
        else:
            build_data: dict[str, Any] = {}
            hook = make_hook(str(project), {})
            hook.initialize("standard", build_data)
            staged_file = staged_sbom(build_data)
            assert staged_file is not None
            shutil.copyfile(staged_file, out)
            hook.finalize("standard", build_data, "")
    return out


def _contained(
    graph: list[dict[str, Any]], package: dict[str, Any], comment: str
) -> list[dict[str, Any]]:
    by_id = {e.get("spdxId"): e for e in graph}
    [relationship] = [
        e
        for e in graph
        if e.get("type") == "Relationship"
        and e.get("from") == package["spdxId"]
        and e.get("comment") == comment
    ]
    return [by_id[i] for i in relationship["to"]]


def _tail(name: str, directory: str) -> str:
    return name[name.index(directory + "/") :]


@pytest.mark.parametrize("surface", _SURFACES)
@pytest.mark.parametrize("fmt", DIRECTORY_FORMATS, ids=str)
def test_every_surface_lists_the_directory_as_one_model(
    tmp_path: Path, surface: str, fmt: AiModelFormat
) -> None:
    out = _write(surface, fmt, tmp_path)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    source = directory_fixture(fmt)
    [package] = [e for e in graph if e.get("type") == "ai_AIPackage"]
    assert package["name"] == source.name.split(".")[0]
    read = fmt not in UNREAD_DIRECTORY_FORMATS and surface != "wheel"
    assert package.get("software_packageVersion") == ("1.0.0" if read else None)
    assert "verifiedUsing" not in package  # no single file: its files carry it
    files = _contained(graph, package, _OWN)
    expected = sorted(
        f"{source.name}/{p.relative_to(source).as_posix()}"
        for p in source.rglob("*")
        if p.is_file()
    )
    assert sorted(_tail(f["name"], source.name) for f in files) == expected
    if surface != "wheel":  # a wheel's own file elements carry RECORD's
        assert all(len(f["verifiedUsing"]) == 2 for f in files)
    assert_no_path(tmp_path, out.read_text(encoding="utf-8"))
    assert_spdx3_valid(out)


@pytest.mark.parametrize("surface", ["cli-dir", "project", "wheel"])
def test_a_model_file_inside_a_model_directory_is_no_model(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Both Core ML fixtures hold a ``model.mlmodel`` that alone is a Core ML
    model: inside its directory it is only a file of the directory's model."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        out = _write(surface, _F.COREML_PACKAGE, tmp_path)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    assert [e["name"] for e in graph if e.get("type") == "ai_AIPackage"] == ["tiny"]
    assert _codes(caplog, "no-reader") == (surface == "wheel")  # else read
    not_on_disk = "is read only as one directory on disk"
    assert (not_on_disk in caplog.text) == (surface == "wheel")


@pytest.mark.parametrize("surface", ["cli-file", "cli-folder", "project", "wheel"])
def test_beside_a_read_model_the_directory_is_another_serialization(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    out = tmp_path / "out.json"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        if surface == "wheel":
            staged = make_hf_folder(tmp_path / "staged")
            copy_directory_fixture(_F.COREML_PACKAGE, staged)
            generate_wheel_sbom(
                write_model_wheel(tmp_path / "dist", _members(staged, "demo/")),
                output_path=out,
            )
        elif surface == "project":
            project = write_model_project(tmp_path / "proj", [])
            make_hf_folder(project / "demo")
            copy_directory_fixture(_F.COREML_PACKAGE, project / "demo")
            generate_project_sbom(project, output_path=out, offline=True)
        else:
            folder = make_hf_folder(tmp_path / "hf")
            copy_directory_fixture(_F.COREML_PACKAGE, folder)
            target = folder if surface == "cli-folder" else folder / "model.safetensors"
            generate_model_sbom(target, output_path=out)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    [package] = [e for e in graph if e.get("type") == "ai_AIPackage"]
    assert package["name"] == "model"
    files = _contained(graph, package, _OTHER)
    assert sorted(_tail(f["name"], "tiny.mlpackage") for f in files) == [
        "tiny.mlpackage/Data/com.apple.CoreML/model.mlmodel",
        "tiny.mlpackage/Data/com.apple.CoreML/weights/weight.bin",
        "tiny.mlpackage/Manifest.json",
    ]
    assert {f["comment"] for f in files} == {
        "File of tiny.mlpackage, another serialisation of the model, format "
        "coreml_package, not read"
    }
    # The judgement that they are one model is the primary's claim.
    assert (
        "other_serialization: Source: " in package["comment"]
        and "Technique: same-folder-grouping | Basis: inferred" in package["comment"]
    )
    assert _codes(caplog, "no-reader") == 0
    assert _codes(caplog, "serialization-ambiguous") == 1
    assert_spdx3_valid(out)


def test_a_directory_beside_no_read_model_is_its_own(tmp_path: Path) -> None:
    """Beside an unread file, another directory or a GGUF file (which
    describes itself), or with no ``config.json``, a directory is its own
    model: the three ``.mlmodelc`` of a pipeline are not one model."""
    folder = make_hf_folder(tmp_path / "hf")
    (folder / "model.safetensors").unlink()
    for name in ("Encoder", "Decoder"):
        shutil.copytree(
            directory_fixture(_F.COREML_COMPILED), folder / f"{name}.mlmodelc"
        )
    project = write_model_project(tmp_path / "proj", [])
    shutil.copytree(folder, project / "demo" / "hf")
    out = tmp_path / "p.json"
    generate_project_sbom(project, output_path=out, offline=True)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    names = sorted(e["name"] for e in graph if e.get("type") == "ai_AIPackage")
    assert names == ["Decoder", "Encoder"]


def test_a_named_directory_beside_a_read_model_is_listed_as_named(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    directory = copy_directory_fixture(_F.COREML_PACKAGE, folder)
    out = tmp_path / "out.json"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        generate_model_sbom(directory, output_path=out)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    [package] = [e for e in graph if e.get("type") == "ai_AIPackage"]
    assert package["name"] == "tiny"
    named = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "serialization-ambiguous"
    ]
    assert len(named) == 1 and "model.safetensors" in named[0]
    # Named itself, it is the model, read: no claim of a grouping.
    assert package["software_packageVersion"] == "1.0.0"
    assert "same-folder-grouping" not in package["comment"]


def test_loom_model_dir_precedence_both_ways(tmp_path: Path) -> None:
    """A folder that is a model directory is that model, even with a model
    file inside it; a folder that is not is read for its one model,
    a subdirectory that is no model directory left alone."""
    saved = copy_directory_fixture(_F.TF_SAVEDMODEL, tmp_path / "a")
    shutil.copyfile(
        Path(__file__).parents[2] / "fixtures/aimodels/tflite/tiny.tflite",
        saved / "tiny.tflite",
    )
    found = resolve_sbom_target(saved, subject="saved", mode="model")
    assert found.model is not None
    assert (found.model.path, found.model.model_format) == (saved, _F.TF_SAVEDMODEL)
    plain = tmp_path / "b"
    (plain / "not-a-model").mkdir(parents=True)
    shutil.copyfile(saved / "tiny.tflite", plain / "tiny.tflite")
    found = resolve_sbom_target(plain, subject="plain", mode="model")
    assert found.model is not None
    assert (found.model.path, found.model.model_format) == (
        plain / "tiny.tflite",
        _F.TFLITE,
    )
    # Its parent holds the directory as its one model.
    found = resolve_sbom_target(tmp_path / "a", subject="a", mode="model")
    assert found.model is not None and found.model.path == saved


def test_two_directories_in_a_folder_are_ambiguous(tmp_path: Path) -> None:
    for fmt in (_F.COREML_PACKAGE, _F.COREML_COMPILED):
        copy_directory_fixture(fmt, tmp_path / "f")
    done = run_loom(["model", str(tmp_path / "f")], tmp_path)
    assert done.returncode == 1
    assert done.stderr.count(b"[model-ambiguous]") == 3  # two INFO, one ERROR


@pytest.mark.parametrize("with_file", [False, True], ids=["directories", "mixed"])
def test_an_ambiguous_folder_names_a_directory_as_one(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, with_file: bool
) -> None:
    """The lines of a folder of several models call a model directory one,
    never a file; a model file beside one is "a model file"."""
    folder = tmp_path / "f"
    copy_directory_fixture(_F.COREML_PACKAGE, folder)
    if with_file:
        shutil.copyfile(
            unread_files(_F.RUST_OT)["rust_model.ot"], folder / "rust_model.ot"
        )
    else:
        copy_directory_fixture(_F.COREML_COMPILED, folder)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        with pytest.raises(ValueError) as refused:
            resolve_sbom_target(folder, subject="f", mode="model")
    package = "FILE=tiny.mlpackage: one of several AI models, a model directory"
    first, second = (
        ("FILE=rust_model.ot: one of several AI models, a model file", package)
        if with_file
        else (
            "FILE=tiny.mlmodelc: one of several AI models, a model directory",
            package,
        )
    )
    assert [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "model-ambiguous"
    ] == [first, second]
    assert str(refused.value) == (
        "'f': several AI models (2 files or model directories); name one"
    )


def test_a_read_file_beside_a_bundle_is_the_model_and_names_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A Core ML ``.mlmodel`` is read: beside an ``.mlpackage``
    it is the folder's model, and the bundle is named, not listed."""
    folder = tmp_path / "f"
    copy_directory_fixture(_F.COREML_PACKAGE, folder)
    shutil.copyfile(fixture_path(_F.COREML), folder / "x.mlmodel")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = resolve_sbom_target(folder, subject="f", mode="model")
    assert found.model is not None
    assert (found.model.path, found.model.model_format) == (
        folder / "x.mlmodel",
        _F.COREML,
    )
    assert "of formats with no reader (tiny.mlpackage)" in caplog.text


def test_a_folder_with_no_model_is_called_a_directory(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_bytes(b"# hi\n")
    with pytest.raises(ValueError) as refused:
        resolve_sbom_target(tmp_path, subject="d", mode="model")
    assert str(refused.value) == (
        "'d': neither an AI model directory of a supported format nor holding an "
        "AI model file of one"
    )


def test_the_bytes_do_not_depend_on_the_order_things_are_found_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")

    def sbom(root: Path) -> bytes:
        project = write_model_project(root, [])
        make_hf_folder(project / "demo")
        for fmt in DIRECTORY_FIXTURES:
            copy_directory_fixture(fmt, project / "demo" / "more")
        copy_directory_fixture(_F.COREML_PACKAGE, project / "demo")
        out = root / "out.json"
        generate_project_sbom(project, output_path=out, offline=True)
        return out.read_bytes()

    first = sbom(tmp_path / "one")
    calls: list[int] = []
    real: Callable[..., list[DirectoryCandidate]] = scanner_project.project_directories

    def reversed_directories(*args: Any) -> list[DirectoryCandidate]:
        found = real(*args)
        calls.append(len(found))
        return found[::-1]

    monkeypatch.setattr(scanner_project, "project_directories", reversed_directories)
    real_candidates = scanner_project.project_candidates
    monkeypatch.setattr(
        scanner_project,
        "project_candidates",
        lambda *a, **k: iter(list(real_candidates(*a, **k))[::-1]),
    )
    assert sbom(tmp_path / "two") == first
    assert calls == [5]  # the order really changed


def test_the_registry_gives_the_directory_package_a_stable_id(tmp_path: Path) -> None:
    project = write_model_project(tmp_path / "proj", [])
    copy_directory_fixture(_F.COREML_PACKAGE, project / "demo")
    registry = make_registry(project_root=project)
    registry.generate([project / "demo"], project)
    held = registry.get(AI_PACKAGE_TYPE, "demo/tiny.mlpackage")
    assert held is not None
    nested = "demo/tiny.mlpackage/Data/com.apple.CoreML/model.mlmodel"
    assert registry.get(AI_PACKAGE_TYPE, nested) is None
    assert registry.get(FILE_TYPE, nested) is not None
    ids = set()
    for run in ("one", "two"):
        out = tmp_path / f"{run}.json"
        generate_project_sbom(
            project, output_path=out, offline=True, id_registry=registry
        )
        graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
        ids |= {e["spdxId"] for e in graph if e.get("type") == "ai_AIPackage"}
    assert ids == {held.spdx_id}


def test_a_bundle_with_no_valid_manifest_changes_nothing(tmp_path: Path) -> None:
    """An ``.mlpackage`` whose manifest is not one is no model directory: a
    scan lists what it listed before, the ``model.mlmodel`` in it a Core ML
    model of its own."""
    project = write_model_project(tmp_path / "proj", [])
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, project / "demo")
    (bundle / "Manifest.json").write_bytes(b'{"fileFormatVersion": 1}')
    out = tmp_path / "p.json"
    generate_project_sbom(project, output_path=out, offline=True)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    [package] = [e for e in graph if e.get("type") == "ai_AIPackage"]
    assert package["name"] == "model"  # model.mlmodel
    assert not [e for e in graph if e.get("comment") == _OWN]


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
def test_a_file_not_measured_is_listed_with_why(tmp_path: Path) -> None:
    directory = copy_directory_fixture(_F.TF_SAVEDMODEL, tmp_path / "m")
    (directory / "gone.bin").symlink_to(directory / "nowhere")
    (tmp_path / "secret").write_bytes(b"s")
    (directory / "out.bin").symlink_to(tmp_path / "secret")
    out = tmp_path / "out.json"
    generate_model_sbom(directory, output_path=out)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    files = {e["name"]: e for e in graph if e.get("type") == "software_File"}
    gone, outside = files["tiny_savedmodel/gone.bin"], files["tiny_savedmodel/out.bin"]
    assert "verifiedUsing" not in gone
    assert gone["comment"] == "Not measured: dangling symbolic link"
    # a link out of the model directory is not followed: listed with why
    assert "verifiedUsing" not in outside
    assert outside["comment"] == f"Not measured: {LINK_OUT_OF_FOLDER}"
    assert "verifiedUsing" in files["tiny_savedmodel/saved_model.pb"]
    assert_spdx3_valid(out)
