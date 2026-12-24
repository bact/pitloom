# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Edges of the project producer's file list
(:mod:`pitloom.extract.scanner_project`): the ``config.json`` beside a model
file when the list or the disk disagrees with it, and a model directory whose
files the list places apart, renames, lists twice or leaves out, each
compared with the wheel that holds the same files.

See also: tests/extract/scanner/test_scanner_project.py (the layouts),
tests/extract/model_directory/test_model_directory_naming.py.
"""

from __future__ import annotations

import hashlib
import logging
import shutil
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.lfs_pointer import LfsPointer
from pitloom.core.project import ProjectFile
from pitloom.extract._model_directory_walk import LFS_POINTER
from pitloom.extract.scanner_project import (
    project_candidates,
    project_directories,
    scan_project_for_ai_models,
)
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import directory_fixture, unread_files
from tests._symlink import CAN_SYMLINK
from tests._wheel_models import write_model_wheel

pytestmark = pytest.mark.platform

_CONFIG = b'{"model_type": "gpt2"}'
_PACKAGE = AiModelFormat.COREML_PACKAGE
_OPENVINO = AiModelFormat.OPENVINO


def _model_config(files: list[ProjectFile], root: Path) -> bool:
    """Whether the first listed file has a Hugging Face ``config.json``."""
    candidate = next(iter(project_candidates(root, files)))
    ask = candidate.beside.model_config
    assert ask is not None
    return ask()


def _write(root: Path, name: str, data: bytes) -> None:
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_bytes(data)


def test_a_listed_config_is_read_where_it_is_on_disk(tmp_path: Path) -> None:
    _write(tmp_path, "src/c.json", _CONFIG)
    files = [
        ProjectFile("m.bin", "pkg/m.bin"),
        ProjectFile("src/c.json", "pkg/config.json"),
    ]
    assert _model_config(files, tmp_path)  # the control: the same list, read


@pytest.mark.parametrize(
    "layout",
    ["listed-twice", "listed-not-on-disk", "listed-directory"],
)
def test_a_config_that_cannot_be_read_beside_the_model_is_none(
    tmp_path: Path, layout: str
) -> None:
    _write(tmp_path, "a/config.json", _CONFIG)
    _write(tmp_path, "b/config.json", _CONFIG)
    (tmp_path / "d" / "config.json").mkdir(parents=True)
    files = [ProjectFile("m.bin", "pkg/m.bin")]
    if layout == "listed-twice":  # two files the build would clash on
        files += [
            ProjectFile("a/config.json", "pkg/config.json"),
            ProjectFile("b/config.json", "pkg/config.json"),
        ]
    elif layout == "listed-not-on-disk":
        files.append(ProjectFile("gone/config.json", "pkg/config.json"))
    else:
        files.append(ProjectFile("d/config.json", "pkg/config.json"))
    assert not _model_config(files, tmp_path)


def _package(root: Path) -> list[str]:
    """The fixture package copied to ``assets/m`` of *root*; its members."""
    source = directory_fixture(_PACKAGE)
    shutil.copytree(source, root / "assets" / "m")
    return sorted(
        p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()
    )


def _listing(rels: list[str], physical: str = "assets/m") -> list[ProjectFile]:
    return [ProjectFile(f"{physical}/{rel}", f"pkg/m.mlpackage/{rel}") for rel in rels]


def test_a_directory_member_gone_or_a_pointer_is_listed_as_such(
    tmp_path: Path,
) -> None:
    """A member that vanished has no size; a Git LFS pointer is not measured
    and keeps its size; an ordinary one keeps its digests."""
    rels = _package(tmp_path)
    assert len(rels) >= 3
    gone, pointer, plain = rels[0], rels[1], rels[2]
    (tmp_path / "assets" / "m" / gone).unlink()
    files = _listing(rels)
    files = [
        ProjectFile(
            f.physical_path,
            f.distribution_path,
            digest_sha256="1" * 64,
            digest_sha512="2" * 128,
            lfs_pointer=LfsPointer("3" * 64, 7)
            if f.physical_path.endswith(pointer)
            else None,
        )
        for f in files
    ]
    directories = project_directories(tmp_path, files)
    assert len(directories) == 1
    found = directories[0]
    rows = {row.name: row for row in found.files()}
    assert rows[gone].size is None
    assert rows[gone].sha256 == "1" * 64  # the list's digests stand
    assert rows[pointer].unmeasured == LFS_POINTER
    assert (rows[pointer].sha256, rows[pointer].lfs_oid) == (None, "3" * 64)
    assert rows[pointer].size == (tmp_path / "assets" / "m" / pointer).stat().st_size
    assert rows[plain].unmeasured is None
    assert rows[plain].size == (tmp_path / "assets" / "m" / plain).stat().st_size


def _digested(root: Path, files: list[ProjectFile]) -> list[ProjectFile]:
    """*files* with the digests of their content on disk under *root*."""
    found = []
    for pf in files:
        data = (root / pf.physical_path).read_bytes()
        digests = hashlib.sha256(data).hexdigest(), hashlib.sha512(data).hexdigest()
        found.append(ProjectFile(pf.physical_path, pf.distribution_path, *digests))
    return found


def _routes(
    root: Path, files: list[ProjectFile]
) -> tuple[list[AiModelMetadata], list[AiModelMetadata]]:
    """The models of the project *files* under *root*, and of a wheel that
    holds each of them at its distribution path."""
    members = {
        pf.distribution_path: (root / pf.physical_path).read_bytes() for pf in files
    }
    wheel = write_model_wheel(root / "dist", members)
    return (
        scan_project_for_ai_models(
            root, files, scan_usage=False, usage_hint=lambda: False
        ),
        scan_wheel_for_ai_models(
            wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=1 << 20
        ),
    )


def _said(model: AiModelMetadata) -> tuple[object, ...]:
    """What a route says of *model*: its place, format and files."""
    info = model.format_info
    return (
        info.file_path_relative,
        info.model_format,
        sorted((f.name, f.role) for f in model.member_files),
    )


@pytest.mark.parametrize("layout", ["one-place", "two-places", "member-renamed"])
def test_a_project_and_its_wheel_list_an_assembled_directory_alike(
    tmp_path: Path, layout: str
) -> None:
    """A force-include that assembles ``pkg/m.mlpackage`` from two source
    directories, or renames one member: the list says which file is the
    marker, as the wheel's member list does, so both routes list one model,
    the directory, and the unread model file in it is a file of it."""
    rels = _package(tmp_path)
    files = _listing(rels)
    marker = next(i for i, rel in enumerate(rels) if rel == "Manifest.json")
    inner = next(i for i, rel in enumerate(rels) if rel.endswith(".mlmodel"))
    if layout == "two-places":
        _write(tmp_path, "elsewhere/Manifest.json", b"")
        shutil.move(
            tmp_path / "assets" / "m" / "Manifest.json",
            tmp_path / "elsewhere" / "Manifest.json",
        )
        files[marker] = ProjectFile(
            "elsewhere/Manifest.json", files[marker].distribution_path
        )
    elif layout == "member-renamed":
        files[inner] = ProjectFile(files[inner].physical_path, "pkg/m.mlpackage/w.bin")
    project, wheel = _routes(tmp_path, _digested(tmp_path, files))
    assert [_said(model) for model in project] == [_said(model) for model in wheel]
    [model] = project
    assert model.format_info.model_format is _PACKAGE
    assert model.format_info.file_path_relative == "pkg/m.mlpackage"
    assert len(model.member_files) == len(rels)
    found = project_directories(tmp_path, files)
    placed = layout == "one-place"  # else no one directory on disk is it
    shown = "assets/m" if placed else "pkg/m.mlpackage"
    assert [d.physical_path for d in found] == [shown]
    assert [d.read_path is not None for d in found] == [placed]


@pytest.mark.parametrize("marker", ["left-out", "gone", "a-directory"])
def test_a_directory_whose_marker_is_left_out_or_cannot_be_read_is_no_model(
    tmp_path: Path, marker: str
) -> None:
    """The marker is on disk and the build leaves it out: the wheel holds no
    model directory, so the project lists none; nor does it when the listed
    marker is gone from the disk, or is no file there."""
    rels = _package(tmp_path)
    assert len(project_directories(tmp_path, _listing(rels))) == 1  # control
    if marker == "left-out":
        rels = [rel for rel in rels if rel != "Manifest.json"]
    else:
        (tmp_path / "assets" / "m" / "Manifest.json").unlink()
    if marker == "a-directory":
        (tmp_path / "assets" / "m" / "Manifest.json").mkdir()
    assert not project_directories(tmp_path, _listing(rels))


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
def test_a_linked_directory_is_no_model_directory_in_a_git_urls_clone(
    tmp_path: Path,
) -> None:
    rels = _package(tmp_path)
    (tmp_path / "link").symlink_to(tmp_path / "assets" / "m", target_is_directory=True)
    linked = _listing(rels, "link")
    assert len(project_directories(tmp_path, linked)) == 1  # a project's own link
    with reading_remote_clone(str(tmp_path)):
        assert not project_directories(tmp_path, linked)
        assert len(project_directories(tmp_path, _listing(rels))) == 1  # the real one


def test_a_path_listed_twice_in_a_model_directory_keeps_the_last_and_says_so(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A force-include onto a file of the directory (a list no build
    writes): the directory is still the model, by the last listed marker,
    the one the document's file of that path is, said in one ``WARNING:``."""
    rels = _package(tmp_path)
    _write(tmp_path, "other/Manifest.json", b"not a manifest")
    over = ProjectFile("other/Manifest.json", "pkg/m.mlpackage/Manifest.json")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        assert len(project_directories(tmp_path, [over, *_listing(rels)])) == 1
    [said] = caplog.records
    assert getattr(said, CODE_ATTR, None) == "file-discovery-conflict"
    assert said.getMessage().startswith("DIR=")
    assert said.getMessage().endswith(
        ": two files map to wheel path pkg/m.mlpackage/Manifest.json; "
        "kept 'assets/m/Manifest.json', dropped 'other/Manifest.json'"
    )
    caplog.clear()
    # The last listed is no manifest: no model directory, by the same rule.
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        assert not project_directories(tmp_path, [*_listing(rels), over])
    assert len(caplog.records) == 1


def test_a_listed_file_beside_a_model_is_measured_where_the_list_places_it(
    tmp_path: Path,
) -> None:
    """A force-include maps an OpenVINO IR's weights from another directory
    than its ``.xml``: the file the list places beside it is the one
    measured (here a Git LFS pointer, so not measured), never the file
    that happens to lie beside the ``.xml`` on disk."""
    pair = unread_files(_OPENVINO)
    pointer = (
        f"version https://git-lfs.github.com/spec/v1\noid sha256:{'3' * 64}\nsize 7\n"
    )
    _write(tmp_path, "a/openvino_model.xml", pair["openvino_model.xml"].read_bytes())
    _write(tmp_path, "a/openvino_model.bin", b"another file, not the listed one")
    _write(tmp_path, "b/weights.bin", pointer.encode())
    files = [
        ProjectFile("a/openvino_model.xml", "pkg/openvino_model.xml"),
        ProjectFile(
            "b/weights.bin",
            "pkg/openvino_model.bin",
            lfs_pointer=LfsPointer("3" * 64, 7),
        ),
    ]
    [model] = scan_project_for_ai_models(
        tmp_path, files, scan_usage=False, usage_hint=lambda: False
    )
    [weights] = model.member_files
    assert (weights.name, weights.sha256) == ("openvino_model.bin", None)
    assert weights.unmeasured == LFS_POINTER
