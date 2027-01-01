# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The directory a repository is fetched into, and the git that writes to it,
when a signal ends the command.

See also: ``test_git_fetch_cleanup.py`` (the library's removal).
"""

from __future__ import annotations

import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from pitloom.core.process_kill import POSIX
from pitloom.extract.remote import _git_dirs
from pitloom.messages import SURFACE_CLI, SURFACE_LIBRARY, advice_surface

pytestmark = pytest.mark.platform


@pytest.mark.parametrize("command", [True, False], ids=["command", "library"])
def test_only_the_command_takes_the_signal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: bool
) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    before = signal.getsignal(signal.SIGTERM)
    surface = SURFACE_CLI if command else SURFACE_LIBRARY
    with advice_surface(surface), _git_dirs.checkout_dir() as path:
        (path / "f").write_bytes(b"")
        assert (signal.getsignal(signal.SIGTERM) is not before) is command
    assert signal.getsignal(signal.SIGTERM) is before
    assert not list(tmp_path.iterdir())


def test_a_failed_fetch_removes_the_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    with pytest.raises(RuntimeError), advice_surface(SURFACE_CLI):
        with _git_dirs.checkout_dir() as path:
            (path / "f").write_bytes(b"")
            raise RuntimeError
    assert not list(tmp_path.iterdir())


def test_what_runs_is_stopped_with_its_directory(tmp_path: Path) -> None:
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    code = "import time; time.sleep(60)"
    with subprocess.Popen(
        [sys.executable, "-c", code], cwd=cwd, start_new_session=POSIX
    ) as proc:
        with _git_dirs.noted(proc, str(cwd)):
            _git_dirs.stop_running()
            assert proc.poll() is not None
        _git_dirs.stop_running()  # nothing is noted any more
    # Windows lets go of a killed program's directory a moment later.
    assert not cwd.exists() or not POSIX
