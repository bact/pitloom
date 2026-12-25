# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Edges of a model named on its own (:mod:`pitloom.extract._model_named`): a
file that cannot be looked at, a folder that is no model, a listing or a
sub-listing that fails, a sibling spelt in another case, a read file
under a name no model has, and a ``config.json`` beside it that cannot be
read.

See also: tests/extract/model_grouping/test_model_grouping_scan.py (the
grouping), tests/extract/model_directory/test_model_directory_naming.py.
"""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from unittest import mock

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.path_confine import OutsideRootError
from pitloom.extract import _beside, _model_named, _model_named_check
from pitloom.extract._beside import open_regular
from pitloom.extract._model_grouping import ScanPlan
from pitloom.extract._model_named import (
    named_plan,
    read_model_directory,
    require_model_file,
)
from pitloom.extract.model_target import read_model_file
from pitloom.extract.scanner_project import local_model_candidate
from pitloom.messages import code_of
from tests._model_fixtures import (
    copy_directory_fixture,
    directory_fixture,
    fixture_path,
)
from tests.extract.model_grouping._grouping_fixtures import (
    CODE,
    codes,
    hf_folder,
    put_read,
)

pytestmark = pytest.mark.platform

_F = AiModelFormat


def _failing_os(
    monkeypatch: pytest.MonkeyPatch, module: ModuleType = _model_named, **raises: object
) -> None:
    """Make ``os.<name>`` (``path_<name>`` for ``os.path``) of the module under
    test fail as given; the rest of ``os`` is the real one."""
    fake = mock.MagicMock(spec=os, wraps=os)
    for name, effect in raises.items():
        target = fake.path if name.startswith("path_") else fake
        getattr(target, name.removeprefix("path_")).side_effect = effect
    monkeypatch.setattr(module, "os", fake)


def test_a_file_that_cannot_be_looked_at_is_not_called_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = tmp_path / "m.safetensors"
    model.write_bytes(b"x")
    require_model_file(model, "m.safetensors")  # the control: it is there
    denied = PermissionError(13, "Permission denied")
    _failing_os(monkeypatch, _model_named_check, stat=denied)
    with pytest.raises(OSError) as caught:
        require_model_file(model, "m.safetensors")
    assert code_of(caught.value) == "file-unreadable"
    assert str(caught.value).startswith("FILE=m.safetensors: ")


def test_a_folder_that_is_no_model_directory_is_refused(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("x", encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        read_model_directory(tmp_path, shown="folder")
    assert code_of(caught.value) == "model-wrong-format"
    assert "folder" in str(caught.value)


def test_a_model_directory_beside_too_many_files_is_still_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its folder holds a Hugging Face config, so it is looked at for other
    serialisations; over the cap nothing is grouped, said once, and the
    directory is still the model."""
    folder = tmp_path / "hf"
    folder.mkdir()
    (folder / "config.json").write_text('{"model_type": "gpt2"}', encoding="utf-8")
    (folder / "a.safetensors").write_bytes(b"x")
    shutil.copytree(directory_fixture(_F.COREML_PACKAGE), folder / "m.mlpackage")
    monkeypatch.setattr(_model_named, "MAX_SIBLINGS", 0)
    with caplog.at_level(logging.INFO):
        meta = read_model_directory(folder / "m.mlpackage", shown="hf/m.mlpackage")
    assert meta.format_info.model_format is _F.COREML_PACKAGE
    assert codes(r for r in caplog.records if r.levelno >= logging.WARNING) == [
        "over-cap"
    ]


def test_a_folder_that_vanished_groups_nothing(tmp_path: Path) -> None:
    folder = hf_folder(tmp_path / "hf", _F.FLAX)
    path = folder / "model.safetensors"
    candidate = local_model_candidate(path)
    ask = candidate.beside.model_config
    assert ask is not None and ask()
    assert len(named_plan(path, candidate, _F.SAFETENSORS).candidates) > 1  # control
    shutil.rmtree(folder)
    assert named_plan(path, candidate, _F.SAFETENSORS) == ScanPlan()


def test_a_folder_whose_subfolders_cannot_be_listed_still_groups_its_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = hf_folder(tmp_path / "hf", _F.FLAX)
    path = folder / "model.safetensors"
    candidate = local_model_candidate(path)
    wanted = named_plan(path, candidate, _F.SAFETENSORS)
    monkeypatch.setattr(
        _model_named, "child_directories", mock.Mock(side_effect=PermissionError)
    )
    plan = named_plan(path, candidate, _F.SAFETENSORS)
    assert len(plan.candidates) == len(wanted.candidates) > 1
    assert not plan.directories


def _is_file(*_paths: object) -> bool:
    return True


def _is_other(*_paths: object) -> bool:
    return False


def _cannot_tell(*_paths: object) -> bool:
    raise OSError("gone")


@pytest.mark.parametrize(
    ("samefile", "kept"),
    [
        pytest.param(_is_file, False, id="same-file"),
        pytest.param(_is_other, True, id="other-file"),
        pytest.param(_cannot_tell, True, id="cannot-tell"),
    ],
)
def test_a_sibling_in_another_case_is_left_out_only_when_it_is_the_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    samefile: Callable[..., bool],
    kept: bool,
) -> None:
    """A name that differs from the file's only in case is the file itself
    only on a file system that ignores case (asked of the file system, never
    assumed); when that cannot be asked it is a file of its own."""
    folder = hf_folder(tmp_path / "hf")
    path = folder / "model.safetensors"
    candidate = local_model_candidate(path)
    monkeypatch.setattr(
        _model_named,
        "scan_candidate_names",
        lambda _folder, _shown_of, _where: ["MODEL.safetensors"],
    )
    _failing_os(monkeypatch, path_samefile=samefile)
    plan = named_plan(path, candidate, _F.SAFETENSORS)
    assert len(plan.candidates) == (2 if kept else 1)


def _named(
    root: Path,
    container: AiModelFormat,
    fmt: AiModelFormat,
    name: str,
    caplog: pytest.LogCaptureFixture,
) -> tuple[AiModelMetadata, list[str]]:
    """The read *fmt* fixture as *name*, named in a *container* under *root*
    that holds a Hugging Face config, a Flax and a ``rust_model.ot`` file:
    its model, and its lines with the file and *root* named ``<...>``."""
    folder = copy_directory_fixture(container, root)
    hf_folder(folder, _F.FLAX, _F.RUST_OT, weights=False)
    path = put_read(fmt, folder, name)
    caplog.clear()
    with caplog.at_level(logging.INFO):
        model = read_model_file(path)
    lines = [
        r.getMessage().replace(str(root), "<ROOT>").replace(name, "<FILE>")
        for r in caplog.records
    ]
    assert CODE in codes(caplog.records)  # the lines are those of a grouping
    return model, lines


@pytest.mark.parametrize("odd", ["weights.dat", "weights", "last.ckpt"])
@pytest.mark.parametrize("fmt", [_F.SAFETENSORS, _F.HDF5, _F.NUMPY], ids=str)
@pytest.mark.parametrize("container", [_F.TF_SAVEDMODEL, _F.ORBAX], ids=str)
def test_a_read_file_under_an_odd_name_is_grouped_as_under_its_own(
    container: AiModelFormat,
    fmt: AiModelFormat,
    odd: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A file given by name is read whatever it is called, so in a
    container its bytes list the same files (the container's own and the
    unread ones beside it) and say the same lines as under the name its
    format gives it."""
    usual = fixture_path(fmt).name
    model, lines = _named(tmp_path / "odd", container, fmt, odd, caplog)
    twin, twin_lines = _named(tmp_path / "usual", container, fmt, usual, caplog)
    assert odd != usual
    assert model.format_info.model_format is twin.format_info.model_format
    assert model.member_files == twin.member_files
    assert {str(container), "flax", "rust_ot"} <= {
        f.serialisation.model_format for f in model.member_files if f.serialisation
    }
    assert lines == twin_lines


@pytest.mark.parametrize(
    "raised",
    [PermissionError(13, "Permission denied"), OutsideRootError()],
    ids=["denied", "outside-clone"],
)
def test_a_config_beside_a_named_file_that_cannot_be_read_is_no_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, raised: OSError
) -> None:
    model = tmp_path / "model.safetensors"
    model.write_bytes(b"")
    (tmp_path / "config.json").write_bytes(b'{"model_type": "gpt2"}')

    def configured() -> bool:
        ask = local_model_candidate(model).beside.model_config
        assert ask is not None
        return ask()

    assert configured()  # the control: read, it is a model's
    refused = mock.create_autospec(open_regular, side_effect=raised)
    monkeypatch.setattr(_beside, "open_regular", refused)
    assert not configured()
    refused.assert_called_once_with(tmp_path / "config.json", folder=tmp_path)
