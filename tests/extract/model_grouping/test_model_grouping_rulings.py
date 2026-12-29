# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model of a format with no reader never takes away or changes what a
reader gives. A model file of a format Pitloom reads is
read wherever it lies; a SavedModel marker beside it, or in a Python
package, makes no model directory; a folder's one read model file is its
target; only a Hugging Face model config groups, and never two files of one
format; a project and the wheel built from it group alike; files grouped
under a primary that gives no entry are listed on their own.

See also: tests/extract/model_grouping/test_model_grouping_scan.py (the
grouping on each surface).
"""

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.project import ProjectFile
from pitloom.extract import _model_directory_walk, _model_scan_plan, scanner
from pitloom.extract._beside import open_regular
from pitloom.extract.model_target import resolve_sbom_target
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.id_registry import AI_PACKAGE_TYPE
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import (
    copy_directory_fixture,
    directory_fixture,
    grouped_files,
    write_model_project,
)
from tests._wheel_models import write_model_wheel
from tests.extract.model_grouping._grouping_fixtures import (
    MARKER_CODE,
    codes,
    project_files,
    put_read,
    put_unread,
    scan,
)
from tests.registry_helpers import make_registry

pytestmark = pytest.mark.platform

_F = AiModelFormat
_HF = b'{"model_type": "bert"}\n'
_APP = b'{"theme": "dark", "apiUrl": "x"}\n'


def _summary(models: list[AiModelMetadata]) -> list[tuple[str, str, list[str]]]:
    """Each model's name, format and member file names."""
    return [
        (
            str(m.format_info.file_name),
            str(m.format_info.model_format),
            sorted(f.name for f in grouped_files(m)),
        )
        for m in models
    ]


def _saved_model_in(folder: Path) -> None:
    """The SavedModel fixture's files directly in *folder*."""
    shutil.copytree(directory_fixture(_F.TF_SAVEDMODEL), folder, dirs_exist_ok=True)


def _tree(folder: Path) -> list[ProjectFile]:
    """A project file of each file under *folder*, recursively."""
    files = []
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        rel = path.relative_to(folder).as_posix()
        files.append(ProjectFile(rel, rel))
    return files


def _wheel(folder: Path, tmp_path: Path, leave_out: str = "") -> list[AiModelMetadata]:
    members = {
        p.relative_to(folder).as_posix(): p.read_bytes()
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p.relative_to(folder).as_posix() != leave_out
    }
    wheel = write_model_wheel(tmp_path / "dist", members)
    return scan_wheel_for_ai_models(
        wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=1 << 20
    )


@pytest.mark.parametrize("config", [None, _APP, _HF], ids=["none", "app", "model"])
def test_a_read_model_in_a_python_package_with_a_saved_model_marker_is_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, config: bytes | None
) -> None:
    """``demo/__init__.py``, ``saved_model.pb``, ``variables/`` and
    ``other.safetensors``: the safetensors model is listed, never
    swallowed by a model named ``demo``; ``__init__.py`` is never a file of
    a model. With a Hugging Face config the SavedModel's own files are files
    of the read model; without, they are left alone, said in one ``INFO:``."""
    root = tmp_path / "p"
    demo = root / "demo"
    _saved_model_in(demo)
    (demo / "__init__.py").write_bytes(b"")
    put_read(_F.SAFETENSORS, demo, "other.safetensors")
    if config is not None:
        (demo / "config.json").write_bytes(config)
    for surface in ("project", "wheel"):
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="pitloom"):
            if surface == "project":
                models = scan(root, _tree(root))
            else:
                models = _wheel(root, tmp_path / surface)
        [model] = models
        assert model.format_info.file_name == "other.safetensors"
        names = sorted(f.name for f in grouped_files(model))
        if config == _HF:
            assert names == [
                "saved_model.pb",
                "variables/variables.data-00000-of-00001",
                "variables/variables.index",
            ]
        else:
            assert names == []
            infos = [
                r.getMessage() for r in caplog.records if "marker" in r.getMessage()
            ]
            assert infos == [
                "FILE=demo: holds a marker of the format tf_savedmodel but is a "
                "Python package or project directory; not listed as a model, "
                "its files left as they are"
            ]


@pytest.mark.parametrize("config", [None, _HF], ids=["none", "model"])
def test_a_folder_target_with_a_saved_model_and_a_read_model_reads_the_read_one(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, config: bytes | None
) -> None:
    """``loom model kr``: ``saved_model.pb``, ``variables/``,
    ``model.safetensors``: the safetensors is the target; the
    SavedModel is named once as not listed unless a model config groups it."""
    folder = tmp_path / "kr"
    _saved_model_in(folder)
    put_read(_F.SAFETENSORS, folder, "model.safetensors")
    if config is not None:
        (folder / "config.json").write_bytes(config)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        target = resolve_sbom_target(folder, subject="kr")
    assert target.model is not None
    assert target.model.model_format is _F.SAFETENSORS
    named = [r.getMessage() for r in caplog.records if "no part of" in r.getMessage()]
    assert named == (
        []
        if config
        else [
            "FILE=model.safetensors: the one AI model file of a format Pitloom reads "
            "in its directory; 1 other model(s) there, model directories or of "
            "formats with no reader (kr), are no part of its model and not listed"
        ]
    )


def test_a_read_model_inside_a_bundle_is_a_file_of_it(tmp_path: Path) -> None:
    """An ``.onnx`` directly in an ``.mlpackage``: the outermost model
    directory owns its files, so a scan lists the bundle alone, the ONNX
    file among its files, and ``loom model`` of the bundle is the bundle."""
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, tmp_path / "p")
    put_read(_F.ONNX, bundle, "m.onnx")
    found = _summary(scan(tmp_path / "p", _tree(tmp_path / "p")))
    assert [(name, fmt) for name, fmt, _ in found] == [
        ("tiny.mlpackage", "coreml_package")
    ]
    target = resolve_sbom_target(bundle, subject=bundle.name)
    assert target.model is not None
    assert target.model.model_format is _F.COREML_PACKAGE


def test_many_annotations_beside_a_read_model_are_not_counted(tmp_path: Path) -> None:
    """A Pascal VOC folder: ``model.onnx`` and 1,001 ``.xml`` annotations,
    none with a ``.bin`` beside it: the ONNX model is the target, as
    before, and no cap is passed; nor is it with a lone ``rust_model.ot``
    in the ONNX file's place."""
    folder = tmp_path / "voc"
    put_read(_F.ONNX, folder, "model.onnx")
    for i in range(1001):
        (folder / f"img{i}.xml").write_bytes(b"<annotation/>")
    target = resolve_sbom_target(folder, subject="voc")
    assert target.model is not None and target.model.model_format is _F.ONNX
    (folder / "model.onnx").unlink()
    put_unread(_F.RUST_OT, folder)  # no read model: the unread one is counted
    target = resolve_sbom_target(folder, subject="voc")
    assert target.model is not None and target.model.model_format is _F.RUST_OT


def test_two_files_of_one_format_and_an_app_config_are_two_models(
    tmp_path: Path,
) -> None:
    """``app/``: a detector and a classifier (both Core ML) beside an
    app's ``config.json``: two models; a Hugging Face config does not group
    two files of one format either."""
    folder = tmp_path / "app"
    for name in ("detector.mlmodel", "classifier.mlmodel"):
        put_read(_F.COREML, folder, name)
    for config in (_APP, _HF):
        (folder / "config.json").write_bytes(config)
        assert [n for n, _, _ in _summary(scan(folder))] == [
            "classifier.mlmodel",
            "detector.mlmodel",
        ]


def test_a_project_and_its_wheel_group_alike(tmp_path: Path) -> None:
    """The build leaves ``config.json`` out: the project scan asks its file
    list, as the wheel's members answer, so both list the Flax file as a
    model of its own; with it in the build both group it."""
    folder = tmp_path / "p" / "demo"
    put_read(_F.SAFETENSORS, folder, "model.safetensors")
    put_unread(_F.FLAX, folder)
    (folder / "config.json").write_bytes(_HF)
    root = tmp_path / "p"
    built = [f for f in _tree(root) if f.distribution_path != "demo/config.json"]
    apart = _summary(scan(root, built))
    assert apart == _summary(_wheel(root, tmp_path / "w1", "demo/config.json"))
    assert len(apart) == 2
    together = _summary(scan(root, _tree(root)))
    assert together == _summary(_wheel(root, tmp_path / "w2"))
    assert len(together) == 1


def test_files_grouped_under_a_primary_with_no_entry_are_listed_on_their_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    folder = tmp_path / "hf"
    put_read(_F.SAFETENSORS, folder, "model.safetensors")
    put_unread(_F.FLAX, folder)
    (folder / "config.json").write_bytes(_HF)
    real = scanner._read_confirmed  # pylint: disable=protected-access

    def fail_primary(candidate: object, **kwargs: object) -> AiModelMetadata:
        if getattr(candidate, "distribution_path", "") == "model.safetensors":
            raise OSError(5, "Input/output error")
        return real(candidate, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(scanner, "_read_confirmed", fail_primary)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        models = scan(folder)
    assert [n for n, _, _ in _summary(models)] == ["flax_model.msgpack"]
    assert "no-reader" in codes(caplog.records)


def test_files_under_a_primary_that_also_give_no_entry_are_dropped_not_repeated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The primary gives no entry, so the file it would list is read on its
    own; it gives none either: no model, and each unreadable file said once."""
    folder = tmp_path / "hf"
    put_read(_F.SAFETENSORS, folder, "model.safetensors")
    put_unread(_F.FLAX, folder)
    (folder / "config.json").write_bytes(_HF)
    read: list[str] = []

    def fail(candidate: object, **kwargs: object) -> AiModelMetadata:
        del kwargs  # the real call's keywords
        read.append(getattr(candidate, "distribution_path", ""))
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(scanner, "_read_confirmed", fail)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert not scan(folder)
    assert sorted(read) == ["flax_model.msgpack", "model.safetensors"]  # not vacuous
    assert codes(caplog.records).count("file-unreadable") == 2


def test_the_registry_walk_shares_the_scans_grouping(tmp_path: Path) -> None:
    """``loom id generate`` registers a model package for exactly what a
    scan lists: none for a model directory or a file listed under a read
    sibling, one for the read model and for a model file inside a
    directory of a format Pitloom reads, by one plan of the walk."""
    project = write_model_project(tmp_path / "proj", [])
    models = project / "demo" / "models"
    put_read(_F.SAFETENSORS, models, "model.safetensors")
    put_unread(_F.FLAX, models)
    copy_directory_fixture(_F.COREML_PACKAGE, models)
    (models / "config.json").write_bytes(_HF)
    alone = project / "demo" / "alone"
    copy_directory_fixture(_F.COREML_PACKAGE, alone)
    registry = make_registry(project_root=project)
    registry.generate([project / "demo"], project)
    held = {name for (kind, name) in registry.elements if kind == AI_PACKAGE_TYPE}
    assert held == {"demo/models/model.safetensors", "demo/alone/tiny.mlpackage"}


def test_one_plan_per_scan(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A scan plans every folder once, not once per file."""
    folder = tmp_path / "hf"
    put_read(_F.SAFETENSORS, folder, "model.safetensors")
    for fmt in (_F.FLAX, _F.OPENVINO, _F.RUST_OT):
        put_unread(fmt, folder)
    (folder / "config.json").write_bytes(_HF)
    calls: list[int] = []
    real = _model_scan_plan.plan_scan

    def counted(*args: object, **kwargs: object) -> object:
        calls.append(1)
        return real(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(scanner, "plan_scan", counted)
    assert len(scan(folder, project_files(folder))) == 1
    assert calls == [1]


@pytest.mark.parametrize("named", ["folder", "file"])
def test_a_container_beside_a_read_model_is_walked_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    named: str,
) -> None:
    """``loom model kr`` and ``loom model kr/model.onnx`` beside a SavedModel
    and a Hugging Face config: each file of the SavedModel is read once, and
    its walk's cap is said once, in the ``WARNING:`` a model directory's
    own listing says, and the files read up to it are listed."""
    folder = tmp_path / "kr"
    _saved_model_in(folder)
    put_read(_F.ONNX, folder, "model.onnx")
    (folder / "config.json").write_bytes(_HF)
    opened: list[str] = []
    real = open_regular

    def counted(path: Path, **kwargs: Any) -> Any:
        opened.append(Path(path).name)
        return real(path, **kwargs)

    monkeypatch.setattr(_model_directory_walk, "open_regular", counted)
    monkeypatch.setattr(_model_directory_walk, "MAX_DIRECTORY_FILES", 2)
    target = folder if named == "folder" else folder / "model.onnx"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        text = generate_model_sbom(target, output_path=tmp_path / "out.json")
    assert opened and len(opened) == len(set(opened)) == 2
    said = [r for r in caplog.records if getattr(r, CODE_ATTR, "") == "over-cap"]
    assert [r.levelname for r in said] == ["WARNING"]
    assert (
        said[0]
        .getMessage()
        .endswith(
            "larger than the 2-entry model-directory-files cap; 2 files listed "
            "(by name, depth first), the rest not"
        )
    )
    listed = [
        e["name"]
        for e in json.loads(text)["@graph"]
        if e.get("type") == "software_File" and e["name"] != "config.json"
    ]
    assert len(listed) == 2  # what the walk read, never none


def _container_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == MARKER_CODE
    ]


def test_a_saved_model_beside_only_gguf_says_why_it_is_left(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``saved_model.pb``, ``variables/``, ``model.gguf`` and a Hugging Face
    ``config.json``: the config is a model's, but GGUF describes itself, so
    the line says so, not that no config makes them one model."""
    folder = tmp_path / "p" / "m"
    _saved_model_in(folder)
    put_read(_F.GGUF, folder, "model.gguf")
    (folder / "config.json").write_bytes(_HF)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        [model] = scan(folder.parent, _tree(folder.parent))
    assert model.format_info.model_format is _F.GGUF
    assert grouped_files(model) == []
    assert _container_lines(caplog) == [
        "FILE=m: holds a marker of the format tf_savedmodel beside a model file of "
        "a format that describes itself (GGUF), which the directory's config.json does "
        "not describe; not listed as a model, its files left as they are"
    ]


def test_a_saved_model_whose_primary_gives_no_entry_is_said_after_the_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    folder = tmp_path / "p" / "m"
    _saved_model_in(folder)
    put_read(_F.ONNX, folder, "model.onnx")
    (folder / "config.json").write_bytes(_HF)

    def fail(candidate: object, **kwargs: object) -> AiModelMetadata:
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(scanner, "_read_confirmed", fail)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert not scan(folder.parent, _tree(folder.parent))
    assert _container_lines(caplog) == [
        "FILE=m: holds a marker of the format tf_savedmodel beside m/model.onnx, "
        "whose model would list its files but gave no entry; not listed as a model, "
        "its files left as they are"
    ]
