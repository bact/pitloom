# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which licence files are a model's own: those right in the folder given as
the target, or in the folder of a project the model is in.

See also: tests/assemble/test_model_licences.py (what the SBOM holds).
"""

from __future__ import annotations

import logging
import os
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelFormatInfo, AiModelMetadata
from pitloom.core.claim.outcome_names import REASON_OUTSIDE_PROJECT
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.stated_licence import LicenceFilesRead
from pitloom.extract._license_detect import LICENSE_FILES_MAX, read_license_sources
from pitloom.extract._model_licence_files import (
    read_project_licences,
    read_target_licences,
    say_licence_beside,
)
from tests._root_licence import MIT_TEXT
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform

_MODULE = "pitloom.extract._model_licence_files"
_POINTER = (
    b"version https://git-lfs.github.com/spec/v1\n"
    b"oid sha256:" + b"0" * 64 + b"\nsize 12\n"
)


def _write(folder: Path, *names: str, data: bytes = MIT_TEXT) -> Path:
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)
    return folder


def _labels(folder: Path) -> list[str]:
    return [one.source.label for one in read_target_licences(folder).stated]


def test_only_the_licence_files_right_in_the_target_folder(tmp_path: Path) -> None:
    folder = _write(tmp_path / "repo" / "m", "LICENSE", "COPYING", "docs/LICENSE")
    _write(folder, "NOTICE", "LICENSE.py")
    _write(folder.parent, "LICENSE")
    _write(folder, "CITATION.cff", data=b"license: ISC\n")
    _write(folder, "codemeta.json", data=b'{"license": "ISC"}')
    assert _labels(folder) == ["LICENSE", "COPYING"]
    assert read_target_licences(folder).tried.labels == ("LICENSE", "COPYING")


def _why(found: LicenceFilesRead) -> list[tuple[str, str | None]]:
    """The outcome and the reason of each file not read."""
    return [(one.outcome, one.reason) for one in found.tried.outcomes]


_LEFT = (cm.OUTCOME_REFUSED, REASON_OUTSIDE_PROJECT)


def test_a_pointer_is_recorded_and_not_read(tmp_path: Path) -> None:
    found = read_target_licences(_write(tmp_path, "LICENSE", data=_POINTER))
    (outcome,) = found.tried.outcomes
    assert (found.stated, outcome.source.label) == ((), "LICENSE")
    assert outcome.source.kind == cm.KIND_POINTER


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
def test_a_link_out_is_not_read_but_into_the_hub_cache(tmp_path: Path) -> None:
    _write(tmp_path, "else/LICENSE", "models--o--n/blobs/abc")
    cached = tmp_path / "models--o--n" / "snapshots" / "r"
    for folder, target in (
        (tmp_path / "m", "../else/LICENSE"),
        (cached, "../../blobs/abc"),
    ):
        folder.mkdir(parents=True)
        (folder / "LICENSE").symlink_to(Path(target))  # Windows follows no "/"
    out = read_target_licences(tmp_path / "m")
    assert (out.stated, _why(out)) == ((), [_LEFT])
    assert _labels(cached) == ["LICENSE"]
    # in a clone nothing out of the folder is read, wherever it leads
    with reading_remote_clone(str(cached)):
        assert not _labels(cached)


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
@pytest.mark.parametrize("in_clone", [False, True])
def test_a_link_out_is_said_to_leave_the_model(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, *, in_clone: bool
) -> None:
    folder = _write(_write(tmp_path, "LICENSE") / "m", "model")
    (folder / "LICENSE").symlink_to(Path("../LICENSE"))
    clone = reading_remote_clone(str(tmp_path)) if in_clone else nullcontext()
    with caplog.at_level(logging.WARNING), clone:
        assert not _labels(folder)
    assert [r.getMessage() for r in caplog.records] == [
        "FILE=LICENSE: a link out of the model's directory; not read, "
        "so Pitloom concludes no licence"
    ]


def _beside(caplog: pytest.LogCaptureFixture, model: Path, shown: str) -> list[str]:
    """What is said of a licence file beside *model*, named *shown*."""
    caplog.clear()
    with caplog.at_level(logging.INFO):
        say_licence_beside(model, shown)
    return [r.getMessage().split(": ")[0] for r in caplog.records]


def test_a_licence_file_beside_the_model_named_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first of them, for a file or a model that is a directory; nothing where
    there is none or a blank one, or the folder cannot be listed."""
    _write(tmp_path, "a/m.gguf", "a/COPYING", "a/LICENSE", "s/m/saved_model.pb")
    _write(tmp_path, "s/LICENSE", "e/m.gguf", "e/COPYING")
    _write(tmp_path, "e/LICENSE", "f/LICENSE", "f/m.gguf", data=b" \n")
    _write(tmp_path, "b/LICENSE.gguf", "b/x.mlpackage/LICENSE", "c/COPYING")
    _write(tmp_path, "c/LICENSE/f", "c/x.mlpackage/f", "NOTICE")
    assert _beside(caplog, tmp_path / "a/m.gguf", "a/m.gguf") == ["FILE=a/LICENSE"]
    assert not _beside(caplog, tmp_path / "a/m.gguf", "a/m.gguf")  # once
    assert _beside(caplog, tmp_path / "s/m", "s/m") == ["FILE=s/LICENSE"]
    assert _beside(caplog, tmp_path / "e/m.gguf", "e/m.gguf") == ["FILE=e/COPYING"]
    assert not _beside(caplog, tmp_path / "f/m.gguf", "f/m.gguf")
    assert not _beside(caplog, tmp_path / "b/LICENSE.gguf", "LICENSE.gguf")
    assert not _beside(caplog, tmp_path / "gone" / "m.gguf", "m.gguf")
    with monkeypatch.context() as patch:  # one that cannot be read is not blank
        patch.setattr(f"{_MODULE}.os.path.getsize", Mock(side_effect=OSError))
        assert _beside(caplog, tmp_path / "f/m.gguf", "f/m.gguf") == ["FILE=f/LICENSE"]
    monkeypatch.chdir(tmp_path / "c" / "x.mlpackage")
    (line,) = _beside(caplog, Path("."), ".")
    assert line == f"FILE={os.path.join('..', 'COPYING')}"


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
def test_a_link_beside_a_model_of_a_clone_is_not_followed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = _write(_write(tmp_path, "LICENSE") / "m", "m.gguf")
    (folder / "LICENSE").symlink_to(Path("../LICENSE"))
    with reading_remote_clone(str(folder)):
        assert not _beside(caplog, folder / "m.gguf", "m.gguf")
    assert _beside(caplog, folder / "m.gguf", "m.gguf") == ["FILE=LICENSE"]


def test_files_past_the_limit_name_the_folder_of_a_clone(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    count = LICENSE_FILES_MAX + 1
    folder = _write(tmp_path / "models", *(f"LICENSE-{n}" for n in range(count)))
    with caplog.at_level(logging.WARNING), reading_remote_clone(str(tmp_path)):
        assert len(_labels(folder)) == LICENSE_FILES_MAX
    (line,) = [r.getMessage() for r in caplog.records]
    assert line.startswith("DIR=models: ")
    assert str(tmp_path) not in line


def _of_project(project: Path, *paths: str | None) -> list[list[str] | None]:
    """The licence files, by label, of each model at *paths* in *project*."""
    models = [
        AiModelMetadata(format_info=AiModelFormatInfo(physical_path=path))
        for path in paths
    ]
    read_project_licences(models, project)
    files = [model.licence_files for model in models]
    return [[s.source.label for s in one.stated] if one else None for one in files]


def test_the_folder_a_model_of_a_project_is_in(tmp_path: Path) -> None:
    _write(tmp_path, "LICENSE", "p/LICENSE", "p/__init__.py", "w/LICENSE", "w/s/m")
    _write(tmp_path, "w/bad/LICENSE", data=_POINTER)
    found = _of_project(
        tmp_path,
        "m.gguf",  # the project's own files
        "p/m.gguf",  # a package's
        "w/a.gguf",
        "w/b.gguf",
        "w/s/m",
        "gone/m.gguf",
        str(tmp_path / "w" / "a.gguf"),  # of a build, by its absolute path
        None,
    )
    assert found == [None, None, ["w/LICENSE"], ["w/LICENSE"], None, None, None, None]
    model = AiModelMetadata(format_info=AiModelFormatInfo(physical_path="w/bad/m"))
    read_project_licences([model], tmp_path)
    assert model.licence_files is not None
    (outcome,) = model.licence_files.tried.outcomes
    assert outcome.source.label == "w/bad/LICENSE"


def test_a_model_that_is_a_directory_has_its_own_files_too(tmp_path: Path) -> None:
    """Those in it first, also where the folder around it is not the model's."""
    _write(tmp_path, "LICENSE", "m.mlpackage/LICENSE")
    _write(tmp_path, "w/LICENSE", "w/s/LICENSE", "p/__init__.py", "p/s/LICENSE")
    found = _of_project(tmp_path, "m.mlpackage", "w/s", "p/s")
    assert found == [
        ["m.mlpackage/LICENSE"],
        ["w/s/LICENSE", "w/LICENSE"],
        ["p/s/LICENSE"],
    ]
    folder = tmp_path / "w"
    given = read_target_licences(folder, folder / "s")
    assert [one.source.label for one in given.stated] == ["s/LICENSE", "LICENSE"]
    assert given.tried.labels == ("s/LICENSE", "LICENSE")
    itself = read_target_licences(folder, folder)
    assert [one.source.label for one in itself.stated] == ["LICENSE"]


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
def test_a_link_out_of_the_target_in_a_directory_model(tmp_path: Path) -> None:
    _write(tmp_path, "LICENSE", "m/s/model")
    (tmp_path / "m" / "s" / "LICENSE").symlink_to(Path("../../LICENSE"))
    found = read_target_licences(tmp_path / "m", tmp_path / "m" / "s")
    assert (found.stated, _why(found)) == ((), [_LEFT])


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
def test_a_link_to_nothing_in_a_models_folder(tmp_path: Path) -> None:
    folder = _write(tmp_path / "m", "model")
    (folder / "LICENSE").symlink_to("gone")
    found = read_target_licences(folder)
    unreadable = (cm.OUTCOME_FAILED, cm.REASON_FILE_UNREADABLE)
    assert (found.stated, _why(found)) == ((), [unreadable])


def test_models_of_one_folder_share_one_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(tmp_path, "w/LICENSE")
    asked: list[Path] = []

    def spy(folder: Path, **kwargs: object) -> object:
        asked.append(folder)
        return read_license_sources(folder, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(f"{_MODULE}.read_license_sources", spy)
    assert _of_project(tmp_path, "w/a", "w/b") == [["w/LICENSE"], ["w/LICENSE"]]
    assert asked == [tmp_path / "w"]
