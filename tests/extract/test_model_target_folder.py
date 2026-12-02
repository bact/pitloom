# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The models of one folder (:func:`pitloom.extract.model_target.model_files_in`):
the models of other formats beside its one model are named only while they
are few, several models of a format Pitloom reads are all listed, and a
folder whose only candidate cannot be read is refused as that file; a
folder over the candidate cap is refused unread.

See also: tests/extract/test_model_target.py (the rule).
"""

from __future__ import annotations

import logging
import os
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.quote_source import quote_source
from pitloom.extract import _model_folder
from pitloom.extract.model_target import model_files_in, resolve_model_file
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import code_of
from pitloom.messages.files import Cap, over_cap_of
from tests._model_fixtures import copy_directory_fixture, fixture_path, unread_files

pytestmark = pytest.mark.platform

_F = AiModelFormat
_NO_PART_OF = "are no part of its model and not listed"


def _unlisted(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if _NO_PART_OF in r.getMessage()]


def test_other_models_are_named_only_while_they_are_few(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    gguf = fixture_path(_F.GGUF)
    shutil.copyfile(gguf, tmp_path / gguf.name)
    for fmt in (_F.TFLITE, _F.FLAX):
        for name, source in unread_files(fmt).items():
            shutil.copyfile(source, tmp_path / name)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert [m.shown for m in model_files_in(tmp_path)] == [gguf.name]
    assert len(_unlisted(caplog)) == 1  # the input does name them
    caplog.clear()
    monkeypatch.setattr(_model_folder, "MAX_FOLDER_CANDIDATES", 1)
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        assert [m.shown for m in model_files_in(tmp_path)] == [gguf.name]
    assert not _unlisted(caplog)  # over the cap: the model is read as it was
    assert "over 1 other model files: none named" in caplog.text


def test_several_models_of_a_read_format_are_all_listed_and_none_named(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    for name in ("a.gguf", "b.gguf"):
        shutil.copyfile(fixture_path(_F.GGUF), tmp_path / name)
    shutil.copyfile(unread_files(_F.TFLITE)["tiny.tflite"], tmp_path / "t.tflite")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert [m.shown for m in model_files_in(tmp_path)] == ["a.gguf", "b.gguf"]
    assert not _unlisted(caplog)


def test_a_folder_whose_only_candidate_is_unreadable_is_refused_as_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "only.gguf").write_bytes(b"x")

    def denied(_candidate: Any) -> Any:
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(_model_folder, "sniff_model_format", denied)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        with pytest.raises(ValueError) as caught:
            model_files_in(tmp_path)
    assert code_of(caught.value) == "file-unreadable"
    assert "only.gguf" in str(caught.value)
    assert "Permission denied" in str(caught.value)
    assert [getattr(r, CODE_ATTR, None) for r in caplog.records] == ["file-unreadable"]


def test_a_container_marker_in_a_python_package_is_not_the_folders_model(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A folder named as the model that holds a container's marker (a
    SavedModel) is that model directory, unless it is a Python package: then
    it is none (said once, why) and the folder holds no model."""
    folder = copy_directory_fixture(_F.TF_SAVEDMODEL, tmp_path)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = resolve_model_file(folder, subject="saved")
    assert found.model_format is _F.TF_SAVEDMODEL  # the control: no package marker
    assert os.path.samefile(found.path, folder)
    caplog.clear()
    (folder / "__init__.py").write_bytes(b"")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        with pytest.raises(ValueError) as caught:
            resolve_model_file(folder, subject="saved")
    assert code_of(caught.value) == "model-wrong-format"
    (record,) = [
        r
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "serialization-ambiguous/marker"
    ]
    assert record.getMessage().startswith("FILE=saved: holds a ")
    assert "Python package" in record.getMessage()


def test_a_folder_over_the_candidate_cap_is_refused_unread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(_model_folder, "MAX_FOLDER_CANDIDATES", 2)
    for name in ("a.bin", "b.bin"):
        (tmp_path / name).write_bytes(b"x")
    (tmp_path / "c.txt").write_bytes(b"x")  # not a candidate: not counted
    assert not model_files_in(tmp_path)
    (tmp_path / "c.bin").write_bytes(b"x")
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        with pytest.raises(ValueError) as caught:
            model_files_in(tmp_path, subject="d")
    assert code_of(caught.value) == "model-ambiguous/over-cap"
    assert str(caught.value) == (
        "'d': more than 2 files that could be AI models, none read; name one file"
    )
    (record,) = caplog.records
    assert record.getMessage() == (
        "DIR=d: larger than the 2-entry model-candidate cap; no file read"
    )
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert over_cap_of(record) == (
        Cap(2, "entry", "model-candidate", "DIR"),
        "no file read",
    )


def test_the_cap_names_the_folder_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(_model_folder, "MAX_FOLDER_CANDIDATES", 0)
    (tmp_path / "a.bin").write_bytes(b"x")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        with pytest.raises(ValueError) as caught:
            model_files_in(tmp_path)
    where = quote_source(str(tmp_path))
    assert str(caught.value) == (
        f"{where}: more than 0 files that could be AI models, none read; name one file"
    )
    assert caplog.messages == [
        f"DIR={tmp_path}: larger than the 0-entry model-candidate cap; no file read"
    ]
