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
from typing import Any, NamedTuple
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
_TREE = "taskkill.exe /F /T /PID 4321"
_END = "end 11 1"


class _Windows(NamedTuple):
    """The stand-in ``kernel32`` and, in order, what the kill did: the
    tree's ``taskkill`` and the job's end."""

    api: Any
    done: list[str]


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


def _install(monkeypatch: pytest.MonkeyPatch, api: Any) -> _Windows:
    done: list[str] = []

    def run(argv: list[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        done.append(" ".join(argv))
        return subprocess.CompletedProcess(argv, 0)

    def end(job: int, status: int) -> int:
        done.append(f"end {job} {status}")
        return 1

    api.TerminateJobObject.side_effect = end
    monkeypatch.setattr(process_kill, "POSIX", False)
    monkeypatch.setattr(process_kill, "kernel32", api)
    monkeypatch.setattr(process_kill, "taskkill_path", lambda: "taskkill.exe")
    monkeypatch.setattr(process_kill, "run_command", run)
    return _Windows(api, done)


@pytest.fixture(name="windows")
def _windows(monkeypatch: pytest.MonkeyPatch) -> _Windows:
    """The Windows branch on this OS, with a stand-in ``kernel32``."""
    return _install(monkeypatch, _fake_kernel32())


def _proc(pid: int = 4321) -> Any:
    proc = mock.create_autospec(subprocess.Popen, instance=True)
    proc.pid = pid
    return proc


def test_a_program_in_its_job_is_killed_by_tree_then_job_and_let_go_once(
    windows: _Windows,
) -> None:
    """The tree first (a launcher's child, started before the job, is
    found by parent id), then the job (what the tree misses)."""
    api, proc = windows.api, _proc()
    with contained(proc):
        api.OpenProcess.assert_called_once_with(_ACCESS, False, 4321)
        api.AssignProcessToJobObject.assert_called_once_with(_JOB, _PROCESS)
        api.CloseHandle.assert_called_once_with(_PROCESS)  # the process's
        kill_tree(proc)
        assert windows.done == [_TREE, _END]
        proc.kill.assert_not_called()
    assert api.CloseHandle.call_args_list == [mock.call(_PROCESS), mock.call(_JOB)]
    close_job(proc)  # once only
    assert api.CloseHandle.call_count == 2
    kill_tree(proc)  # no job left: the tree and the process alone
    assert windows.done == [_TREE, _END, _TREE]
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
def test_a_job_the_system_refuses_leaves_the_tree_kill(
    made: dict[str, Any], closed: list[int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every handle opened is closed, none kept: the kill is taskkill's
    and the process's own."""
    windows = _install(monkeypatch, _fake_kernel32(**made))
    proc = _proc()
    contain(proc)
    assert [c.args[0] for c in windows.api.CloseHandle.call_args_list] == closed
    kill_tree(proc)
    assert windows.done == [_TREE]
    proc.kill.assert_called_once_with()
    close_job(proc)
    assert len(windows.api.CloseHandle.call_args_list) == len(closed)


def test_a_job_the_system_will_not_end_leaves_the_process_kill(
    windows: _Windows,
) -> None:
    windows.api.TerminateJobObject.side_effect = None
    windows.api.TerminateJobObject.return_value = 0
    proc = _proc()
    with contained(proc):
        kill_tree(proc)
    windows.api.TerminateJobObject.assert_called_once_with(_JOB, 1)
    assert windows.done == [_TREE]
    proc.kill.assert_called_once_with()


def test_an_interrupt_while_contained_kills_and_leaks_no_handle(
    windows: _Windows,
) -> None:
    """Ctrl-C in the assignment: both handles closed, the program killed
    (the block that would kill it is never entered)."""
    windows.api.AssignProcessToJobObject.side_effect = KeyboardInterrupt
    proc = _proc()
    with pytest.raises(KeyboardInterrupt), contained(proc):
        pytest.fail("the block is not entered")
    api = windows.api
    assert api.CloseHandle.call_args_list == [mock.call(_PROCESS), mock.call(_JOB)]
    assert windows.done == [_TREE]
    proc.kill.assert_called_once_with()
    close_job(proc)
    assert api.CloseHandle.call_count == 2


def test_an_interrupt_after_the_job_is_kept_ends_it_and_closes_it(
    windows: _Windows, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ctrl-C once the job is recorded: the kill reaches the job, whose
    handle is closed."""
    real_contain = process_kill.contain

    def interrupted(proc: subprocess.Popen[bytes]) -> None:
        real_contain(proc)
        raise KeyboardInterrupt

    monkeypatch.setattr(process_kill, "contain", interrupted)
    proc = _proc()
    with pytest.raises(KeyboardInterrupt), contained(proc):
        pytest.fail("the block is not entered")
    assert windows.done == [_TREE, _END]
    assert windows.api.CloseHandle.call_args_list[-1] == mock.call(_JOB)


def test_a_kill_refused_while_contained_still_raises_the_interrupt(
    windows: _Windows, monkeypatch: pytest.MonkeyPatch
) -> None:
    windows.api.AssignProcessToJobObject.side_effect = KeyboardInterrupt
    proc = _proc()
    proc.kill.side_effect = PermissionError("refused")
    monkeypatch.setattr(process_kill, "taskkill_path", lambda: None)
    with pytest.raises(KeyboardInterrupt), contained(proc):
        pytest.fail("the block is not entered")


def test_on_posix_or_without_kernel32_no_job_is_made(
    windows: _Windows, monkeypatch: pytest.MonkeyPatch
) -> None:
    api, proc = windows.api, _proc()
    monkeypatch.setattr(process_kill, "POSIX", True)
    contain(proc)
    api.CreateJobObjectW.assert_not_called()
    monkeypatch.setattr(process_kill, "POSIX", False)
    monkeypatch.setattr(process_kill, "kernel32", None)
    with contained(proc):
        kill_tree(proc)
    api.CreateJobObjectW.assert_not_called()
    assert windows.done == [_TREE]
    proc.kill.assert_called_once_with()


def test_the_functions_are_bound_with_their_types() -> None:
    """Each argument and result at its Windows type: a handle untyped would
    be cut to 32 bits."""
    handle, dword, boolean = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_long
    expected = {
        "CreateJobObjectW": ([ctypes.c_void_p, ctypes.c_wchar_p], handle),
        "OpenProcess": ([dword, boolean, dword], handle),
        "AssignProcessToJobObject": ([handle, handle], boolean),
        "TerminateJobObject": ([handle, ctypes.c_uint], boolean),
        "CloseHandle": ([handle], boolean),
    }
    library = mock.NonCallableMock(spec=list(expected))
    assert bind_kernel32(library) is library
    bound = {
        name: (getattr(library, name).argtypes, getattr(library, name).restype)
        for name in expected
    }
    assert bound == expected


def test_stop_ends_the_job_before_it_closes_it(
    windows: _Windows, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(process_kill, "taskkill_path", lambda: None)
    proc = bounded_run.start(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        env=os.environ,
        discard_output=True,
    )

    def end(job: int, status: int) -> int:
        del job, status
        proc.kill()  # the stand-in job's end
        return 1

    windows.api.TerminateJobObject.side_effect = end
    bounded_run.stop(proc)
    names = [c[0] for c in windows.api.mock_calls]
    assert names.index("TerminateJobObject") < len(names) - 1
    assert windows.api.mock_calls[-1] == mock.call.CloseHandle(_JOB)
    assert proc.returncode is not None


def test_after_its_exit_the_job_of_a_bounded_run_is_ended(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """As POSIX kills the group: what an exited program left is ended."""
    ended: list[subprocess.Popen[bytes]] = []
    monkeypatch.setattr(bounded_run, "POSIX", False)
    monkeypatch.setattr(bounded_run, "end_job", ended.append)
    proc = bounded_run.start([sys.executable, "-c", "print('out')"], env=os.environ)
    try:
        done = bounded_run.capture_started(proc, 30, stdout_limit=100, stderr_limit=100)
    finally:
        bounded_run.stop(proc)
    assert done.status == 0
    assert ended == [proc]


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


def test_a_git_run_whose_job_raises_kills_git(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ctrl-C while git is put in its job: it is killed, not left to
    ``Popen.__exit__``, which waits a quarter of a second at most."""
    killed: list[subprocess.Popen[bytes]] = []
    real_kill = process_kill.kill_tree

    def interrupted(_proc: subprocess.Popen[bytes]) -> None:
        raise KeyboardInterrupt

    def kill(proc: subprocess.Popen[bytes]) -> None:
        killed.append(proc)
        real_kill(proc)

    monkeypatch.setattr(process_kill, "contain", interrupted)
    monkeypatch.setattr(process_kill, "kill_tree", kill)
    capture = _git_run._capture  # pylint: disable=protected-access
    with pytest.raises(KeyboardInterrupt):
        capture([sys.executable, "-c", "import time; time.sleep(30)"], 60)
    assert len(killed) == 1
    assert killed[0].wait(10) != 0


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


#: As a console-script launcher or a venv redirector does: puts itself in
#: a job of its own that lets its children leave silently (nested in the
#: job it was started in), starts a child that so leaves it, prints the
#: child's id and exits. Any step the system refuses exits 3.
_SILENT_LAUNCHER = textwrap.dedent(
    """
    import ctypes, subprocess, sys
    from ctypes import wintypes

    class Limits(ctypes.Structure):  # JOBOBJECT_BASIC_LIMIT_INFORMATION
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", ctypes.c_uint32),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", ctypes.c_uint32),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", ctypes.c_uint32),
            ("SchedulingClass", ctypes.c_uint32),
        ]

    class Extended(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        _fields_ = [
            ("BasicLimitInformation", Limits),
            ("IoInfo", ctypes.c_uint64 * 6),  # IO_COUNTERS
            ("MemoryLimitsAndPeaks", ctypes.c_size_t * 4),
        ]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.POINTER(Extended), wintypes.DWORD
    ]
    k.SetInformationJobObject.restype = wintypes.BOOL
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k.AssignProcessToJobObject.restype = wintypes.BOOL

    def check(ok, what):
        if not ok:
            sys.stderr.write(f"{what}: {ctypes.get_last_error()}")
            sys.exit(3)

    job = k.CreateJobObjectW(None, None)
    check(job, "create")
    # JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK via JobObjectExtendedLimitInformation
    limits = Extended(BasicLimitInformation=Limits(LimitFlags=0x1000))
    check(k.SetInformationJobObject(job, 9, ctypes.pointer(limits),
                                    ctypes.sizeof(limits)), "limits")
    check(k.AssignProcessToJobObject(job, k.GetCurrentProcess()), "assign")
    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(20)"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(child.pid)
    """
)


@windows_only
def test_on_windows_a_silent_breakaway_from_a_launchers_job_stays_in_ours() -> None:
    """A child leaving a launcher's job silently moves up to the first job
    that permits no breakaway: the program's own, ended after its exit."""
    proc = bounded_run.start(
        [sys.executable, "-c", _SILENT_LAUNCHER],
        env=os.environ,
        stdin=subprocess.DEVNULL,
    )
    try:
        done = bounded_run.capture_started(
            proc, 15, stdout_limit=100, stderr_limit=1000
        )
    finally:
        bounded_run.stop(proc)
    assert (done.status, done.stderr) == (0, b"")
    assert done.stdout is not None
    assert wait_pid_gone(int(done.stdout), 10)
