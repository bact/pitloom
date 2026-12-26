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
import sys
import tempfile
from pathlib import Path

import pytest

from pitloom.core.program_lookup import path_lookup
from pitloom.extract.remote import _git_run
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


@pytest.mark.skipif(sys.platform == "win32", reason="a symbolic link")
def test_nor_through_a_linked_temporary_directory(
    ran: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As macOS's: git compares the ceiling with the real path."""
    link = ran.parent / "link"
    link.symlink_to(os.getcwd(), target_is_directory=True)
    monkeypatch.setattr(tempfile, "tempdir", str(link))
    _run_probe()
    assert not ran.exists()


@pytest.mark.skipif(sys.platform == "win32", reason="a shell script")
def test_a_git_in_the_current_directory_is_not_run(
    ran: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    planted = Path("git")
    planted.write_bytes(f"#!/bin/sh\necho ran > '{ran}'\n".encode())
    planted.chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep + os.environ["PATH"])
    assert "git version" in GitRunner().run(["version"], "version", echo=False)
    assert not ran.exists()


def test_git_is_looked_up_on_path_alone() -> None:
    """:func:`shutil.which` tries the current directory first on Windows."""
    # pylint: disable-next=protected-access
    assert _git_run._which is path_lookup


def test_a_relative_path_of_gits_keeps_its_meaning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "own").write_bytes(b"[probe]\n\tname = found\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "own")
    asked = ["config", "--global", "probe.name"]
    assert GitRunner().run(asked, "config", echo=False) == "found\n"
