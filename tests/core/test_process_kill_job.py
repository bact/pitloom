# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Windows job object a started program is put in
(:func:`pitloom.core.process_kill.contain`), ended as one by the kill and
let go of once: every branch run on every OS against a stand-in of
``kernel32``, and on Windows against the real one.

See also: :mod:`tests.core.test_process_kill` (the kill on POSIX and the
``taskkill`` fall back) and :mod:`tests.core.test_bounded_run` (the bounded
run that starts and stops with it).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import ctypes
import os
import subprocess  # nosec B404
import sys
import textwrap
import time
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from pitloom.core import bounded_run, process_kill
from pitloom.core.process_kill import (
    Kernel32,
    bind_kernel32,
    close_job,
    contain,
    contained,
    kill_tree,
)
from pitloom.extract.remote import _git_run
from tests._pid import wait_pid_gone

pytestmark = pytest.mark.platform  # processes

_WINDOWS = sys.platform == "win32"
windows_only = pytest.mark.skipif(not _WINDOWS, reason="job objects are Windows'")

_JOB = 11
_PROCESS = 22
#: ``PROCESS_SET_QUOTA | PROCESS_TERMINATE``.
_ACCESS = 0x0101


def _fake_kernel32(
    *, job: int | None = _JOB, process: int | None = _PROCESS, assign: int = 1
) -> Any:
    api = mock.create_autospec(Kernel32, instance=True)
    api.CreateJobObjectW.return_value = job
    api.OpenProcess.return_value = process
    api.AssignProcessToJobObject.return_value = assign
    api.TerminateJobObject.return_value = 1
    api.CloseHandle.return_value = 1
    return api


@pytest.fixture(name="windows")
def _windows(monkeypatch: pytest.MonkeyPatch) -> Any:
    """The Windows branch on this OS, with a stand-in ``kernel32`` and no
    ``taskkill``: a kill that reaches no job ends the process alone."""
    api = _fake_kernel32()
    monkeypatch.setattr(process_kill, "POSIX", False)
    monkeypatch.setattr(process_kill, "kernel32", api)
    monkeypatch.setattr(process_kill, "taskkill_path", lambda: None)
    return api


def _proc(pid: int = 4321) -> Any:
    proc = mock.create_autospec(subprocess.Popen, instance=True)
    proc.pid = pid
    return proc


def test_a_program_in_its_job_is_killed_by_the_job_and_let_go_of_once(
    windows: Any,
) -> None:
    proc = _proc()
    with contained(proc):
        windows.OpenProcess.assert_called_once_with(_ACCESS, False, 4321)
        windows.AssignProcessToJobObject.assert_called_once_with(_JOB, _PROCESS)
        windows.CloseHandle.assert_called_once_with(_PROCESS)  # the process's
        kill_tree(proc)
        windows.TerminateJobObject.assert_called_once_with(_JOB, 1)
        proc.kill.assert_not_called()
    assert windows.CloseHandle.call_args_list == [
        mock.call(_PROCESS),
        mock.call(_JOB),
    ]
    close_job(proc)  # once only
    assert windows.CloseHandle.call_count == 2
    kill_tree(proc)  # no job left: the process alone
    windows.TerminateJobObject.assert_called_once()
    proc.kill.assert_called_once_with()


@pytest.mark.parametrize(
    ("made", "closed"),
    [
        ({"job": None}, []),
        ({"process": None}, [_JOB]),
        ({"assign": 0}, [_PROCESS, _JOB]),
    ],
    ids=["no-job", "not-opened", "not-assigned"],
)
def test_a_job_the_system_refuses_falls_back_to_the_tree_kill(
    made: dict[str, Any],
    closed: list[int],
    windows: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every handle opened is closed, none kept: the kill is taskkill's."""
    api = _fake_kernel32(**made)
    monkeypatch.setattr(process_kill, "kernel32", api)
    del windows
    proc = _proc()
    contain(proc)
    assert [c.args[0] for c in api.CloseHandle.call_args_list] == closed
    ran: list[list[str]] = []

    def run(argv: list[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        ran.append(argv)
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(process_kill, "taskkill_path", lambda: "taskkill.exe")
    monkeypatch.setattr(process_kill, "run_command", run)
    kill_tree(proc)
    api.TerminateJobObject.assert_not_called()
    assert ran == [["taskkill.exe", "/F", "/T", "/PID", "4321"]]
    proc.kill.assert_called_once_with()
    close_job(proc)
    assert len(api.CloseHandle.call_args_list) == len(closed)


def test_a_job_the_system_will_not_end_falls_back_to_the_tree_kill(
    windows: Any,
) -> None:
    windows.TerminateJobObject.return_value = 0
    proc = _proc()
    with contained(proc):
        kill_tree(proc)
    windows.TerminateJobObject.assert_called_once_with(_JOB, 1)
    proc.kill.assert_called_once_with()


def test_a_handle_is_closed_when_the_assignment_raises(windows: Any) -> None:
    """An interrupt inside the assignment leaks neither handle."""
    windows.AssignProcessToJobObject.side_effect = KeyboardInterrupt
    proc = _proc()
    with pytest.raises(KeyboardInterrupt):
        contain(proc)
    assert windows.CloseHandle.call_args_list == [
        mock.call(_PROCESS),
        mock.call(_JOB),
    ]
    close_job(proc)
    assert windows.CloseHandle.call_count == 2


def test_on_posix_or_without_kernel32_no_job_is_made(
    windows: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    proc = _proc()
    monkeypatch.setattr(process_kill, "POSIX", True)
    contain(proc)
    windows.CreateJobObjectW.assert_not_called()
    monkeypatch.setattr(process_kill, "POSIX", False)
    monkeypatch.setattr(process_kill, "kernel32", None)
    with contained(proc):
        kill_tree(proc)
    windows.CreateJobObjectW.assert_not_called()
    proc.kill.assert_called_once_with()


def test_the_functions_are_bound_with_their_types() -> None:
    """A handle typed ``HANDLE`` both ways: an untyped one is cut to 32
    bits."""
    names = (
        "CreateJobObjectW",
        "OpenProcess",
        "AssignProcessToJobObject",
        "TerminateJobObject",
        "CloseHandle",
    )
    library = mock.NonCallableMock(spec=names)
    assert bind_kernel32(library) is library
    handle = ctypes.c_void_p
    assert library.CreateJobObjectW.restype is handle
    assert library.OpenProcess.restype is handle
    assert library.AssignProcessToJobObject.argtypes == [handle, handle]
    assert library.TerminateJobObject.argtypes[0] is handle
    assert library.CloseHandle.argtypes == [handle]
    for name in names[2:]:
        assert getattr(library, name).restype is ctypes.c_long  # BOOL


def test_the_bounded_run_and_git_put_each_program_in_a_job_and_close_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[tuple[str, int]] = []
    # Each module's own name: git's goes through contained().
    for module in (bounded_run, process_kill):
        monkeypatch.setattr(
            module, "contain", lambda proc: seen.append(("contain", proc.pid))
        )
        monkeypatch.setattr(
            module, "close_job", lambda proc: seen.append(("close", proc.pid))
        )
    proc = bounded_run.start(
        [sys.executable, "-c", "pass"], env=os.environ, discard_output=True
    )
    assert seen == [("contain", proc.pid)]
    bounded_run.stop(proc)
    assert seen == [("contain", proc.pid), ("close", proc.pid)]
    seen.clear()
    capture = _git_run._capture  # pylint: disable=protected-access
    status, _out, _err = capture([sys.executable, "-c", "pass"], 30)
    assert status == 0
    assert [what for what, _pid in seen] == ["contain", "close"]


def test_a_start_whose_job_raises_stops_the_program(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ctrl-C between the start and its job does not leave it running."""
    stopped: list[subprocess.Popen[bytes]] = []
    real_stop = bounded_run.stop

    def interrupted(_proc: subprocess.Popen[bytes]) -> None:
        raise KeyboardInterrupt

    def stop(proc: subprocess.Popen[bytes]) -> None:
        stopped.append(proc)
        real_stop(proc)

    monkeypatch.setattr(bounded_run, "contain", interrupted)
    monkeypatch.setattr(bounded_run, "stop", stop)
    with pytest.raises(KeyboardInterrupt):
        bounded_run.start(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            env=os.environ,
            discard_output=True,
        )
    assert len(stopped) == 1
    assert stopped[0].returncode is not None


#: Starts a child that starts a grandchild and exits: the grandchild,
#: orphaned, is in no process tree below the program, only in its job.
_ORPHANING = textwrap.dedent(
    """
    import subprocess, sys
    grandchild = "import time; time.sleep(30)"
    child = (
        "import subprocess, sys; "
        f"p = subprocess.Popen([sys.executable, '-c', {grandchild!r}], "
        "stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, "
        "stderr=subprocess.DEVNULL); "
        "print(p.pid)"
    )
    out = subprocess.run(
        [sys.executable, "-c", child], capture_output=True, check=True
    ).stdout
    with open(sys.argv[1] + ".part", "w", encoding="ascii") as record:
        record.write(out.decode("ascii").strip())
    import os, time
    os.replace(sys.argv[1] + ".part", sys.argv[1])
    time.sleep(30)
    """
)


def _recorded_pid(record: Path, limit: float = 30.0) -> int:
    deadline = time.monotonic() + limit
    while time.monotonic() < deadline:
        if record.exists():  # written whole, then renamed
            return int(record.read_text(encoding="ascii"))
        time.sleep(0.05)
    raise AssertionError("the program never recorded its grandchild")


@windows_only
def test_on_windows_a_process_outside_the_tree_is_killed_with_the_job(
    tmp_path: Path,
) -> None:
    """The case ``taskkill /T`` misses: a process whose parent has exited
    (as one started while the kill runs is missed). The real
    ``kernel32``, nested in whatever job runs the tests."""
    assert process_kill.kernel32 is not None
    record = tmp_path / "pid"
    proc = bounded_run.start(
        [sys.executable, "-c", _ORPHANING, str(record)],
        env=os.environ,
        stdin=subprocess.DEVNULL,
        discard_output=True,
    )
    try:
        grandchild = _recorded_pid(record)
    finally:
        bounded_run.stop(proc)
    assert proc.returncode is not None
    assert wait_pid_gone(grandchild)
