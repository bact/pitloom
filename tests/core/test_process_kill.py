# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one kill of a program Pitloom started and of what that program
started (:mod:`pitloom.core.process_kill`): the process group on POSIX,
``taskkill`` for the tree elsewhere, and that a group or a process already
gone is no error.

See also: :mod:`tests.core.test_bounded_run` (the bounded run that kills
with it) and :mod:`tests.extract.remote.test_git_edges` (git, which kills
with it too).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import os
import stat
import subprocess  # nosec B404
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from pitloom.core import bounded_run, process_kill
from pitloom.core.process_kill import POSIX, kill_group, kill_tree, taskkill_path
from pitloom.extract.remote import _git_run

pytestmark = pytest.mark.platform  # processes

posix_only = pytest.mark.skipif(not POSIX, reason="process groups are POSIX")


def test_the_bounded_run_and_git_kill_with_the_one_kill() -> None:
    """No copy: both callers hold this module's function."""
    assert vars(bounded_run)["kill_tree"] is kill_tree
    assert vars(_git_run)["kill_tree"] is kill_tree
    assert vars(bounded_run)["kill_group"] is kill_group


@posix_only
def test_killing_a_process_that_is_already_gone_is_harmless() -> None:
    """A deadline that fires as the program exits finds no process group."""
    with subprocess.Popen(  # nosec B603
        [sys.executable, "-c", "pass"], start_new_session=True
    ) as proc:
        proc.wait()
        kill_tree(proc)


@posix_only
@pytest.mark.parametrize(
    "error", [ProcessLookupError, PermissionError], ids=["ESRCH-linux", "EPERM-macos"]
)
def test_a_kill_of_a_group_that_is_gone_is_no_error(
    monkeypatch: pytest.MonkeyPatch, error: type[OSError]
) -> None:
    asked: list[int] = []

    def killpg(pid: int, _sig: int) -> None:
        asked.append(pid)
        raise error

    # The module's own name for it: os.killpg is every thread's.
    monkeypatch.setattr(process_kill, "killpg", killpg)
    kill_group(4242)
    proc = mock.create_autospec(subprocess.Popen, instance=True)
    proc.pid = 4343
    kill_tree(proc)
    assert asked == [4242, 4343]
    proc.kill.assert_not_called()


# One signature for all four, so a list of them is one type to every mypy.
def _killed(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
    del kwargs
    return subprocess.CompletedProcess(argv, 0)


def _gone(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
    del kwargs
    return subprocess.CompletedProcess(argv, 128)


def _hangs(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
    raise subprocess.TimeoutExpired(argv, kwargs["timeout"])


def _missing(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
    del argv, kwargs
    raise FileNotFoundError("taskkill")


@pytest.mark.parametrize(
    ("taskkill", "answer"),
    [
        ("taskkill.exe", _killed),
        ("taskkill.exe", _gone),
        ("taskkill.exe", _hangs),
        ("taskkill.exe", _missing),
        (None, _gone),
    ],
    ids=["killed", "already-gone", "hangs", "fails-to-start", "no-taskkill"],
)
def test_off_posix_the_process_tree_is_killed_then_the_process(
    taskkill: str | None,
    answer: Callable[..., subprocess.CompletedProcess[bytes]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The Windows branch, run on every OS: ``taskkill /F /T`` ends the
    tree within a bounded time, with no standard input; ``proc.kill()``
    follows whatever taskkill did, or without it."""
    calls: list[object] = []

    def run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        calls.append((argv, kwargs["timeout"], kwargs["check"], kwargs["stdin"]))
        return answer(argv, **kwargs)

    proc = mock.create_autospec(subprocess.Popen, instance=True)
    proc.pid = 4321
    proc.kill.side_effect = lambda: calls.append("kill")
    monkeypatch.setattr(process_kill, "POSIX", False)
    monkeypatch.setattr(process_kill, "taskkill_path", lambda: taskkill)
    monkeypatch.setattr(process_kill, "run_command", run)
    kill_tree(proc)
    tree = [
        (["taskkill.exe", "/F", "/T", "/PID", "4321"], 10.0, False, subprocess.DEVNULL)
    ]
    assert calls == (tree if taskkill else []) + ["kill"]


@pytest.mark.parametrize("root", [None, "", " "], ids=["unset", "blank", "space"])
def test_taskkill_is_never_looked_up_on_path_or_in_the_current_folder(
    root: str | None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no usable ``SystemRoot``, only ``C:\\Windows`` is looked in: a
    ``taskkill`` on ``PATH`` or in the current folder is never run."""
    for folder in (tmp_path / "bin", tmp_path):
        folder.mkdir(exist_ok=True)
        for name in ("taskkill", "taskkill.exe"):
            planted = folder / name
            planted.write_bytes(b"")
            planted.chmod(planted.stat().st_mode | stat.S_IEXEC)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    if root is None:
        monkeypatch.delenv("SystemRoot", raising=False)
    else:
        monkeypatch.setenv("SystemRoot", root)
    found = taskkill_path()
    assert found is None or found == os.path.join(
        "C:\\Windows", "System32", "taskkill.exe"
    )


def test_taskkill_is_the_one_below_the_system_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "root"
    (root / "System32").mkdir(parents=True)
    monkeypatch.setenv("SystemRoot", str(root))
    assert taskkill_path() is None
    below_root = root / "System32" / "taskkill.exe"
    below_root.write_bytes(b"")
    assert taskkill_path() == str(below_root)
    assert os.path.isabs(taskkill_path() or "")
