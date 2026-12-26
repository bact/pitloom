# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""git runs without the settings of a repository in the current directory:
one can name a program, which git then runs.

See also: tests/core/test_child_cwd.py (the interpreters).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from pitloom.core import program_lookup
from pitloom.extract.remote._git_run import GitRunner
from pitloom.extract.remote.errors import RemoteSourceError

pytestmark = [
    pytest.mark.platform,
    pytest.mark.skipif(shutil.which("git") is None, reason="needs git"),
]


@pytest.fixture(name="ran")
def _ran(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The current directory is a repository whose settings name a program
    (an alias, run by a call no server is needed for) that writes this
    file."""
    project = tmp_path / "project"
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    monkeypatch.chdir(project)
    ran = tmp_path / "ran"
    code = f"!echo ran > '{ran.as_posix()}'"
    subprocess.run(["git", "config", "alias.probe", code], check=True)
    return ran


def _run_probe() -> None:
    # Unknown to a git that does not read the setting.
    with pytest.raises(RemoteSourceError, match="probe"):
        GitRunner().run(["probe"], "probe", echo=False)


def test_a_repository_in_the_current_directory_is_not_read(ran: Path) -> None:
    _run_probe()
    assert not ran.exists()


def test_nor_one_above_the_directory_git_runs_in(
    ran: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tempfile, "tempdir", os.getcwd())
    _run_probe()
    assert not ran.exists()


def test_the_planted_setting_would_run(ran: Path) -> None:
    subprocess.run(["git", "probe"], check=True)
    assert ran.exists()


@pytest.mark.parametrize("windows", [False, True])
def test_a_git_in_the_current_directory_is_not_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, windows: bool
) -> None:
    for name in ("git", "git.exe", "git.EXE"):
        (tmp_path / name).write_bytes(b"")
        (tmp_path / name).chmod(0o755)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", os.pathsep.join(["", str(tmp_path / "none")]))
    assert program_lookup.path_lookup("git", windows=windows) is None


def test_a_relative_directory_of_path_is_named_in_full(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """git is started in another directory."""
    (tmp_path / "bin").mkdir()
    program = tmp_path / "bin" / "git"
    program.write_bytes(b"")
    program.chmod(0o755)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", "bin")
    found = program_lookup.path_lookup("git", windows=False)
    assert found is not None and os.path.isabs(found)
    assert os.path.samefile(found, program)
