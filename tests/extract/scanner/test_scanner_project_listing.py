# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Edges of the project producer's file list
(:mod:`pitloom.extract.scanner_project`): the ``config.json`` beside a model
file when the list or the disk disagrees with it, and a model directory whose
files the list places apart, renames or leaves out.

See also: tests/extract/scanner/test_scanner_project.py (the layouts),
tests/extract/model_directory/test_model_directory_naming.py.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.lfs_pointer import LfsPointer
from pitloom.core.project import ProjectFile
from pitloom.extract._model_directory_walk import LFS_POINTER
from pitloom.extract.scanner_project import project_candidates, project_directories
from tests._model_fixtures import directory_fixture

pytestmark = pytest.mark.platform

_CONFIG = b'{"model_type": "gpt2"}'
_PACKAGE = AiModelFormat.COREML_PACKAGE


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
    assert rows[pointer].sha256 is None
    assert rows[pointer].size == (tmp_path / "assets" / "m" / pointer).stat().st_size
    assert rows[plain].unmeasured is None
    assert rows[plain].size == (tmp_path / "assets" / "m" / plain).stat().st_size


def test_a_directory_the_list_places_in_two_ways_is_not_found(tmp_path: Path) -> None:
    """One member renamed on its own (its path is not its directory's plus its
    name below it), or two mapped from different folders: no one place on
    disk, so no directory (and no guess)."""
    rels = _package(tmp_path)
    assert len(project_directories(tmp_path, _listing(rels))) == 1  # control
    # Renamed to a name of the same length: cutting it off the path would still
    # leave the real directory, so only the name check tells it is not there.
    renamed = _listing(rels)
    last = "Y" if rels[0].endswith("X") else "X"
    renamed[0] = ProjectFile(
        renamed[0].physical_path, f"pkg/m.mlpackage/{rels[0][:-1]}{last}"
    )
    assert not project_directories(tmp_path, renamed)
    apart = _listing(rels)
    apart[0] = ProjectFile(f"elsewhere/{rels[0]}", apart[0].distribution_path)
    assert not project_directories(tmp_path, apart)
