# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Edges of a model named on its own (:mod:`pitloom.extract._model_named`): a
file that cannot be looked at, a folder that is no model, a listing or a
sub-listing that fails, and a sibling spelt in another case.

See also: tests/extract/model_grouping/test_model_grouping_scan.py (the
grouping), tests/extract/model_directory/test_model_directory_naming.py.
"""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract import _model_named
from pitloom.extract._model_grouping import ScanPlan
from pitloom.extract._model_named import (
    named_plan,
    read_model_directory,
    require_model_file,
)
from pitloom.extract.scanner_project import local_model_candidate
from pitloom.messages import code_of
from tests._model_fixtures import directory_fixture
from tests.extract.model_grouping._grouping_fixtures import codes, hf_folder

pytestmark = pytest.mark.platform

_F = AiModelFormat


def _failing_os(monkeypatch: pytest.MonkeyPatch, **raises: object) -> None:
    """Make ``os.<name>`` (``path_<name>`` for ``os.path``) of the module under
    test fail as given; the rest of ``os`` is the real one."""
    fake = mock.MagicMock(spec=os, wraps=os)
    for name, effect in raises.items():
        target = fake.path if name.startswith("path_") else fake
        getattr(target, name.removeprefix("path_")).side_effect = effect
    monkeypatch.setattr(_model_named, "os", fake)


def test_a_file_that_cannot_be_looked_at_is_not_called_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = tmp_path / "m.safetensors"
    model.write_bytes(b"x")
    require_model_file(model, "m.safetensors")  # the control: it is there
    _failing_os(monkeypatch, stat=PermissionError(13, "Permission denied"))
    with pytest.raises(PermissionError):
        require_model_file(model, "m.safetensors")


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
    assert candidate.model_config is not None and candidate.model_config()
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
        _model_named, "scan_candidate_names", lambda _folder: ["MODEL.safetensors"]
    )
    _failing_os(monkeypatch, path_samefile=samefile)
    plan = named_plan(path, candidate, _F.SAFETENSORS)
    assert len(plan.candidates) == (2 if kept else 1)
