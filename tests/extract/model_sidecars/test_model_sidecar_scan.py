# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The files beside local models across one scan: each read once for every
model of its folder, said once; what a read raises unexpectedly is no
failure of the model file, on every route; and a model the folder's files
do not describe takes nothing from it, a model directory too.

See also: tests/extract/model_sidecars/test_model_sidecars.py (one read)
and test_model_sidecar_facts.py (the facts).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import logging
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.optional_libraries import missing
from pitloom.core.project import ProjectFile
from pitloom.extract import (
    _model_file_read,
    _model_sidecar_facts,
    _model_sidecars,
)
from pitloom.extract._beside import open_regular
from pitloom.extract._model_named import read_model_directory, read_model_file
from pitloom.extract.ai_model.reader_requirements import REQUIREMENTS
from pitloom.extract.scanner_project import scan_project_for_ai_models
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import (
    copy_directory_fixture,
    make_hf_model_folder,
    unread_files,
)

pytestmark = pytest.mark.platform


def _project_files(root: Path) -> list[ProjectFile]:
    """Every file under *root*, as a build lists it, with its digests."""
    files = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        name, data = path.relative_to(root).as_posix(), path.read_bytes()
        digests = hashlib.sha256(data).hexdigest(), hashlib.sha512(data).hexdigest()
        files.append(ProjectFile(name, name, *digests))
    return files


def test_one_scan_reads_and_says_each_file_once_for_every_model_beside_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Two checkpoints in one folder share the scan's memory: a broken
    file beside them is opened once and warned of once, and both models
    record its outcome."""
    folder = make_hf_model_folder(tmp_path / "hf")
    shutil.copyfile(folder / "model.safetensors", folder / "other.safetensors")
    (folder / "tokenizer.json").write_bytes(b"{")
    opened: list[str] = []

    def counted(path: Path, **kwargs: Any) -> Any:
        opened.append(path.name)
        return open_regular(path, **kwargs)

    monkeypatch.setattr(_model_sidecars, "open_regular", counted)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        models = scan_project_for_ai_models(
            tmp_path,
            _project_files(tmp_path),
            scan_usage=False,
            usage_hint=lambda: False,
        )
    assert len(models) == 2
    assert all(m.type_of_model == "gpt2" for m in models)
    for meta in models:
        assert [o.source.label for o in meta.source_outcome] == ["tokenizer.json"]
    assert sorted(opened) == sorted(set(opened)) == sorted(_model_sidecars.LIMITS)
    codes = [getattr(r, CODE_ATTR) for r in caplog.records if hasattr(r, CODE_ATTR)]
    assert codes.count("json-malformed") == 1


def test_models_not_read_share_the_scan_s_memory_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Two models whose library is missing: the broken file beside them is
    said once, and each records its outcome."""

    def refuse(_: AiModelFormat) -> None:
        raise missing(REQUIREMENTS[AiModelFormat.SAFETENSORS])

    monkeypatch.setattr(_model_file_read, "require_library", refuse)
    folder = make_hf_model_folder(tmp_path / "hf")
    shutil.copyfile(folder / "model.safetensors", folder / "other.safetensors")
    (folder / "config.json").write_bytes(b"{")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        models = scan_project_for_ai_models(
            tmp_path,
            _project_files(tmp_path),
            scan_usage=False,
            usage_hint=lambda: False,
        )
    assert [[o.reason for o in m.source_outcome] for m in models] == [
        ["tool-missing", "source-malformed"]
    ] * 2
    codes = [getattr(r, CODE_ATTR) for r in caplog.records if hasattr(r, CODE_ATTR)]
    assert codes.count("library-missing") == 2  # each model says its own
    assert codes.count("json-malformed") == 1


def _model(folder: Path, route: str) -> Path:
    """The model of *route* in *folder*, a Hugging Face folder."""
    model = folder / "model.safetensors"
    if route == "no-reader-file":
        model.unlink()
        model = folder / "rust_model.ot"
        shutil.copyfile(unread_files(AiModelFormat.RUST_OT)["rust_model.ot"], model)
    elif route == "directory":
        model.unlink()
        model = copy_directory_fixture(AiModelFormat.TF_SAVEDMODEL, folder)
    return model


_ROUTES = ["read-file", "no-reader-file", "directory"]


@pytest.mark.parametrize("route", _ROUTES)
def test_an_unexpected_failure_beside_the_model_is_not_the_model_s(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
) -> None:
    """What a read of a file beside the model raises unexpectedly (memory
    exhausted) goes to the caller, as on every route: the model file is
    not reported unreadable for it."""
    model = _model(make_hf_model_folder(tmp_path / "hf"), route)

    def exhausted(*_: Any, **__: Any) -> Any:
        raise MemoryError

    monkeypatch.setattr(_model_sidecars, "read_sidecar", exhausted)
    read = read_model_directory if route == "directory" else read_model_file
    with caplog.at_level(logging.INFO, logger="pitloom"):
        with pytest.raises(MemoryError):
            read(model)
    codes = {getattr(r, CODE_ATTR, "") for r in caplog.records}
    assert "model-unreadable" not in codes


@pytest.mark.parametrize("route", _ROUTES)
def test_a_model_the_files_do_not_describe_takes_nothing_on_any_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, route: str
) -> None:
    model = _model(make_hf_model_folder(tmp_path / "hf"), route)
    read = read_model_directory if route == "directory" else read_model_file
    assert read(model).type_of_model == "gpt2"  # not vacuous: it takes them
    monkeypatch.setattr(_model_sidecar_facts, "config_describes", lambda *_: False)
    meta = read(model)
    assert meta.type_of_model is None
    assert not any("companion-file" in v for v in meta.provenance.values())
