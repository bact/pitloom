# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Finding the Model Provenance Kit's executable: ``provenancekit`` on
``PATH`` (not one only in the current directory), or the file
``--provenance-kit-command`` names; none, or a named file without execute
permission, stops the run. The kit is a fake (:mod:`tests._fake_kit`).

See also: :mod:`tests.enrich.provenance_kit.test_runner` (the runs) and
:mod:`tests.enrich.provenance_kit.test_runner_hardening` (a batch file).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit import _kit_executable
from pitloom.enrich.provenance_kit._kit_executable import find_kit
from pitloom.enrich.provenance_kit._runner import KitRunner
from pitloom.messages import CodedFileNotFoundError, CodedValueError, code_of
from tests._fake_kit import write_fake_kit

pytestmark = pytest.mark.platform  # processes, paths, an environment

_WINDOWS = sys.platform == "win32"


def test_no_kit_on_path_stops_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    with pytest.raises(CodedFileNotFoundError) as caught:
        KitRunner.create(ProvenanceScanOptions(), offline=False)
    assert code_of(caught.value) == "provenance-kit-missing"
    assert str(caught.value) == (
        "provenancekit is not on PATH; no provenance scan can run"
    )
    assert not caplog.records  # raised, not logged: said once, by its catcher


def test_the_kit_is_found_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kit = write_fake_kit(tmp_path / "kit")
    monkeypatch.setenv("PATH", str(kit.parent))
    assert os.path.samefile(find_kit(None), kit)


@pytest.mark.parametrize("on_path", [False, True], ids=["cwd-only", "also-on-path"])
def test_one_in_the_current_directory_only_is_not_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, on_path: bool
) -> None:
    """Windows' lookup tries the current directory first: a project's own
    provenancekit there is not taken, unless PATH names that directory."""
    planted = write_fake_kit(tmp_path / "project")
    monkeypatch.chdir(planted.parent)
    path = planted.parent if on_path else tmp_path / "empty"
    monkeypatch.setenv("PATH", str(path))
    monkeypatch.setattr(_kit_executable, "which", lambda _name: str(planted))
    if on_path:
        assert os.path.samefile(find_kit(None), planted)
        return
    with pytest.raises(CodedFileNotFoundError) as caught:
        find_kit(None)
    assert code_of(caught.value) == "provenance-kit-missing"


@pytest.mark.parametrize("command", ["absent-kit", "."], ids=["missing", "a-directory"])
def test_a_command_that_is_no_file_stops_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(CodedFileNotFoundError) as caught:
        KitRunner.create(ProvenanceScanOptions(command=command), offline=False)
    assert code_of(caught.value) == "input-not-found"
    assert f"provenance kit command not found: '{command}'" in str(caught.value)


@pytest.mark.skipif(_WINDOWS, reason="Windows keeps no execute permission")
def test_a_named_file_without_execute_permission_is_refused_before_any_run(
    tmp_path: Path,
) -> None:
    kit = write_fake_kit(tmp_path / "kit")
    kit.chmod(0o644)
    with pytest.raises(CodedValueError) as caught:
        KitRunner.create(ProvenanceScanOptions(command=kit), offline=False)
    assert code_of(caught.value) == "provenance-scan-unusable/kit-command"
    assert str(caught.value).endswith(
        ": not run as the provenance kit: no execute permission"
    )


@pytest.mark.parametrize("windows", [False, True], ids=["posix", "windows"])
def test_execute_permission_is_asked_only_off_windows(
    monkeypatch: pytest.MonkeyPatch, windows: bool
) -> None:
    """Dry-run of the Windows rule: an .exe is never asked os.access."""
    asked: list[str] = []

    def _access(path: str, _mode: int) -> bool:
        asked.append(path)
        return False

    monkeypatch.setattr(os, "access", _access)
    # pylint: disable-next=protected-access
    why = _kit_executable._named_refusal("C:\\k\\provenancekit.exe", windows=windows)
    assert (why, len(asked)) == (
        ("no execute permission", 1) if not windows else (None, 0)
    )
