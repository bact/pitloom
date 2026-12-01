# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Finding the Model Provenance Kit's executable: ``provenancekit`` on
``PATH`` (not one only in the current directory), or the file
``--provenance-kit-command`` names. The kit is a fake
(:mod:`tests._fake_kit`).

See also: :mod:`tests.enrich.provenance_kit.test_runner` (the runs) and
:mod:`tests.enrich.provenance_kit.test_runner_hardening` (a batch file).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import os
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
)
from pitloom.core.base_model import BaseModelReference
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit import _kit_executable
from pitloom.enrich.provenance_kit._kit_executable import find_kit
from pitloom.enrich.provenance_kit._runner import KitRunner
from pitloom.messages import CodedFileNotFoundError, code_of
from tests._fake_kit import write_fake_kit
from tests._model_fixtures import make_hf_folder

pytestmark = pytest.mark.platform  # processes, paths, an environment

_BASE = "distilbert/distilgpt2"


def _model() -> AiModelMetadata:
    return AiModelMetadata(
        name="ft",
        format_info=AiModelFormatInfo(
            file_name="model.safetensors",
            physical_path="ft/model.safetensors",
            model_format=AiModelFormat.SAFETENSORS,
        ),
        base_models=[BaseModelReference(_BASE)],
    )


def test_no_kit_on_path_is_said_once_and_runs_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    runner = KitRunner.create(ProvenanceScanOptions(), offline=False)
    folder = make_hf_folder(tmp_path / "ft")
    assert runner.reports_for(_model(), folder) == []
    assert [m for m in caplog.messages if "PATH" in m] == [
        "provenancekit is not on PATH; no provenance scan run"
    ]
    assert [getattr(r, "pitloom_code", None) for r in caplog.records] == [
        "provenance-kit-missing"
    ]


def test_the_kit_is_found_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kit = write_fake_kit(tmp_path / "bin")
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    found = find_kit(None)
    assert found is not None and os.path.samefile(found, kit)


@pytest.mark.parametrize("on_path", [False, True], ids=["cwd-only", "also-on-path"])
def test_one_in_the_current_directory_only_is_not_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, on_path: bool
) -> None:
    """Windows' lookup tries the current directory first: a project's own
    provenancekit there is not taken, unless PATH names that directory."""
    planted = write_fake_kit(tmp_path / "project")
    monkeypatch.chdir(tmp_path / "project")
    path = tmp_path / ("project" if on_path else "empty")
    monkeypatch.setenv("PATH", str(path))
    monkeypatch.setattr(_kit_executable, "which", lambda _name: str(planted))
    assert (find_kit(None) is not None) == on_path


@pytest.mark.parametrize("command", ["absent-kit", "."], ids=["missing", "a-directory"])
def test_a_command_that_is_no_file_stops_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(CodedFileNotFoundError) as caught:
        KitRunner.create(ProvenanceScanOptions(command=command), offline=False)
    assert code_of(caught.value) == "input-not-found"
    assert f"provenance kit command not found: '{command}'" in str(caught.value)
