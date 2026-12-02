# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The shared bounded run of another program: standard error kept up to its
cap and the rest counted, a time limit that kills it, and what it leaves
running after its own exit killed with ``kill_group_after``.

The kill of a process tree on each OS is here too.

See also: tests/extract/remote/test_git_hardening.py and
tests/extract/remote/test_git_edges.py (git through it) and
tests/enrich/provenance_kit/test_runner.py (the kit through it).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import contextlib
import os
import stat
import subprocess  # nosec B404
import sys
import threading
import types
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from pitloom.core import bounded_run
from pitloom.core.bounded_run import (
    POSIX,
    StderrKeep,
    capture,
    kill_tree,
    taskkill_path,
)
from tests._pid import wait_pid_gone

pytestmark = pytest.mark.platform  # processes

_ENV = dict(os.environ)


#: A program that starts a child holding no pipe and writes its pid.
_LEAVES_A_CHILD = (
    "import subprocess, sys\n"
    "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'],"
    " stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
    "open({pid_file!r}, 'w').write(str(c.pid))\n"
)


def _python(code: str) -> list[str]:
    return [sys.executable, "-c", code]


def test_standard_error_is_capped_and_the_rest_counted() -> None:
    done = capture(
        _python("import sys; sys.stderr.write('e' * 5000); print('out')"),
        60,
        env=_ENV,
        stdout_limit=100,
        stderr_limit=1000,
    )
    assert done.status == 0 and done.stdout is not None
    assert done.stdout.strip() == b"out"
    assert (len(done.stderr), done.stderr_dropped) == (1000, 4000)


def test_a_program_that_closes_its_output_and_runs_on_is_stopped() -> None:
    """The time limit covers the wait for its exit, not only the read."""
    done = capture(
        _python("import os, time; os.close(1); time.sleep(600)"),
        2,
        env=_ENV,
        stdout_limit=100,
        stderr_limit=100,
    )
    assert done.status is None and done.stdout is None


@pytest.mark.skipif(not POSIX, reason="a POSIX process group")
def test_what_a_program_leaves_running_is_killed(tmp_path: Path) -> None:
    pid_file = tmp_path / "pid"
    done = capture(
        _python(_LEAVES_A_CHILD.format(pid_file=str(pid_file))),
        60,
        env=_ENV,
        stdout_limit=10,
        stderr_limit=10,
        kill_group_after=True,
    )
    assert done.status == 0
    assert wait_pid_gone(int(pid_file.read_text(encoding="utf-8")), 30)


@pytest.mark.parametrize(
    ("keep", "kept"),
    [("head", b"a" * 1000), ("tail", b"z" * 1000)],
    ids=["head", "tail"],
)
def test_standard_error_keeps_its_first_or_its_last_bytes(
    keep: StderrKeep, kept: bytes
) -> None:
    """A tail spans read chunks; a head is the default (git's)."""
    code = (
        "import sys; w = sys.stderr.buffer.write; "
        "w(b'a' * 200000); w(b'm' * 100000); w(b'z' * 1000)"
    )
    done = capture(
        _python(code),
        60,
        env=_ENV,
        stdout_limit=100,
        stderr_limit=1000,
        stderr_keep=keep,
    )
    assert done.status == 0
    assert (done.stderr, done.stderr_dropped) == (kept, 300000)


class _FiringTimer:
    """A timer that never fires on its own: a test fires it (:meth:`fire`),
    or, made with ``on_cancel``, it fires as it is cancelled, as a timer
    whose time passes just after the program's exit, before the caller can
    cancel it."""

    made: list[_FiringTimer] = []
    on_cancel = False

    def __init__(self, _seconds: float, function: Callable[[], None]) -> None:
        self.function = function
        _FiringTimer.made.append(self)

    def start(self) -> None:
        """Starts nothing."""

    def fire(self) -> None:
        self.function()

    def cancel(self) -> None:
        if self.on_cancel:
            self.fire()


@pytest.fixture(name="timer")
def _timer(monkeypatch: pytest.MonkeyPatch) -> type[_FiringTimer]:
    """:class:`_FiringTimer` as the timer of the module under test only, and
    a spy on its kills."""
    _FiringTimer.made = []
    _FiringTimer.on_cancel = False
    monkeypatch.setattr(
        bounded_run,
        "threading",
        types.SimpleNamespace(**{**vars(threading), "Timer": _FiringTimer}),
    )
    return _FiringTimer


@pytest.mark.parametrize("waitid", [True, False], ids=["waitid", "no-waitid"])
def test_a_timer_firing_after_the_exit_kills_nothing(
    timer: type[_FiringTimer], monkeypatch: pytest.MonkeyPatch, waitid: bool
) -> None:
    """The run ended in time: no kill (of an id that may name another
    process by now), and its status and output are kept."""
    kills: list[int] = []
    monkeypatch.setattr(bounded_run, "kill_tree", lambda proc: kills.append(proc.pid))
    if not waitid:
        monkeypatch.setattr(bounded_run, "waitid", None)
    timer.on_cancel = True
    done = capture(
        _python("print('out')"), 60, env=_ENV, stdout_limit=100, stderr_limit=100
    )
    assert len(timer.made) == 1  # it fired: the guard was exercised
    assert (done.status, kills) == (0, [])
    assert done.stdout is not None and done.stdout.strip() == b"out"


def test_a_timer_firing_during_the_run_kills_it(timer: type[_FiringTimer]) -> None:
    """Fired while the program runs: killed, and said so (``None``)."""

    @contextlib.contextmanager
    def fire_now(_proc: subprocess.Popen[bytes]) -> Iterator[None]:
        timer.made[0].fire()
        yield

    done = capture(
        _python("import time; time.sleep(600)"),
        60,
        env=_ENV,
        stdout_limit=100,
        stderr_limit=100,
        watch=fire_now,
    )
    assert (done.status, done.stdout) == (None, None)


@pytest.mark.skipif(not POSIX, reason="a POSIX process group")
def test_what_is_left_running_is_killed_without_os_waitid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """macOS before Python 3.13 has no os.waitid: the run still completes,
    its output read, and what it left running is killed."""
    monkeypatch.setattr(bounded_run, "waitid", None)
    pid_file = tmp_path / "pid"
    done = capture(
        _python(_LEAVES_A_CHILD.format(pid_file=str(pid_file)) + "print('out')\n"),
        60,
        env=_ENV,
        stdout_limit=100,
        stderr_limit=100,
        kill_group_after=True,
    )
    assert done.status == 0
    assert done.stdout is not None and done.stdout.strip() == b"out"
    assert wait_pid_gone(int(pid_file.read_text(encoding="utf-8")), 30)


def _finished_thread() -> threading.Thread:
    thread = threading.Thread(target=lambda: None)
    thread.start()
    thread.join()
    return thread


@pytest.mark.parametrize("waitid", [True, False], ids=["waitid", "no-waitid"])
def test_the_timer_spares_a_program_that_ended_on_its_own(
    monkeypatch: pytest.MonkeyPatch, waitid: bool
) -> None:
    """Exited, its standard error drained, not yet collected by the caller:
    nothing is killed; with os.waitid it is not even reaped (its id still
    names its group for the caller's own kill)."""
    if waitid and bounded_run.waitid is None:
        pytest.skip("no os.waitid here")
    if not waitid:
        monkeypatch.setattr(bounded_run, "waitid", None)
    with subprocess.Popen(_python("pass"), start_new_session=POSIX) as proc:
        if waitid:
            assert bounded_run.waitid is not None
            bounded_run.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOWAIT)
        else:
            assert wait_pid_gone(proc.pid, 30) or proc.poll() is not None
        # pylint: disable-next=protected-access
        expiry = bounded_run._Expiry(proc, _finished_thread())
        expiry.expire()
        assert not expiry.killed
        assert (proc.returncode is None) == waitid
        assert proc.wait() == 0


def test_the_timer_kills_a_program_that_runs_on_after_its_output() -> None:
    sleeper = _python("import time; time.sleep(600)")
    # Its own group, as capture() starts one: the kill is of the group.
    with subprocess.Popen(sleeper, start_new_session=POSIX) as proc:
        # pylint: disable-next=protected-access
        expiry = bounded_run._Expiry(proc, _finished_thread())
        expiry.expire()
        assert expiry.killed and proc.wait() != 0


#: Where ``os.waitid`` and its constants exist (Linux; macOS from 3.13).
_HAS_WAITID = POSIX and bounded_run.waitid is not None


def _waitid_raising(*_args: object) -> None:
    raise ChildProcessError("no such child")


def _waitid_answering(*_args: object) -> object:
    return object()


def _waitid_not_yet(*_args: object) -> None:
    return None


@pytest.mark.parametrize(
    ("fake", "waited", "exited"),
    [
        pytest.param(None, False, False, id="no-waitid"),
        pytest.param(
            _waitid_raising,
            False,
            True,
            id="child-gone",
            marks=pytest.mark.skipif(not _HAS_WAITID, reason="no os.waitid"),
        ),
        pytest.param(
            _waitid_answering,
            True,
            True,
            id="exited",
            marks=pytest.mark.skipif(not _HAS_WAITID, reason="no os.waitid"),
        ),
        pytest.param(
            _waitid_not_yet,
            True,
            False,
            id="running",
            marks=pytest.mark.skipif(not _HAS_WAITID, reason="no os.waitid"),
        ),
    ],
)
def test_the_unreaped_exit_is_asked_as_the_platform_answers(
    monkeypatch: pytest.MonkeyPatch,
    fake: Callable[..., object] | None,
    waited: bool,
    exited: bool,
) -> None:
    """Wait (a failed wait: not waited, the kill then reaches the group
    while it runs) and ask (an id already reaped: nothing left to kill; a
    still running child: not exited; no waitid: unknown, so not exited)."""
    monkeypatch.setattr(bounded_run, "waitid", fake)
    # pylint: disable=protected-access
    assert bounded_run._await_exit_unreaped(1) is waited
    assert bounded_run._exited_unreaped(1) is exited


@pytest.mark.skipif(not _HAS_WAITID, reason="no os.waitid")
def test_a_failing_waitid_does_not_fail_the_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(bounded_run, "waitid", _waitid_raising)
    done = capture(
        _python("print('out')"), 60, env=_ENV, stdout_limit=100, stderr_limit=100
    )
    assert done.status == 0
    assert done.stdout is not None and done.stdout.strip() == b"out"


class _Interrupt(BaseException):
    """An interrupt of the caller (Ctrl-C) that is no ``Exception``."""


@pytest.mark.parametrize("ended", [True, False], ids=["exited", "running"])
def test_an_interrupt_kills_only_a_program_still_running(
    monkeypatch: pytest.MonkeyPatch, ended: bool
) -> None:
    """Interrupted after the program was waited for, its id may be another
    process's: no kill. Still running (its output closed): killed."""
    kills: list[int] = []
    real_kill = bounded_run.kill_tree

    def spy(proc: subprocess.Popen[bytes]) -> None:
        kills.append(proc.pid)
        real_kill(proc)

    def interrupted(expiry: bounded_run._Expiry, *, kill_group_after: bool) -> int:
        assert not kill_group_after
        if ended:
            expiry.proc.wait()
        raise _Interrupt

    monkeypatch.setattr(bounded_run, "kill_tree", spy)
    monkeypatch.setattr(bounded_run, "_collect", interrupted)
    code = "import os, time; os.close(1); time.sleep(600)"
    with pytest.raises(_Interrupt):
        capture(
            _python("pass" if ended else code),
            60,
            env=_ENV,
            stdout_limit=100,
            stderr_limit=100,
        )
    assert len(kills) == (0 if ended else 1)


# --- kill_tree: the process tree, on each OS ---------------------------------

_not_windows = pytest.mark.skipif(sys.platform == "win32", reason="a process group")


@_not_windows
def test_killing_a_process_that_is_already_gone_is_harmless() -> None:
    """A deadline that fires as git exits finds no process group: no error."""
    with subprocess.Popen(  # nosec B603: fixed argv
        [sys.executable, "-c", "pass"], start_new_session=True
    ) as proc:
        proc.wait()
        kill_tree(proc)


@_not_windows
@pytest.mark.parametrize("error", [ProcessLookupError, PermissionError])
def test_a_process_group_that_cannot_be_signalled_is_gone(
    error: type[OSError], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Killing the group of a process that has just exited is no failure
    (macOS says EPERM, Linux ESRCH)."""

    def refuse(_pid: int, _signal: int) -> None:
        raise error

    monkeypatch.setattr(os, "killpg", refuse)
    with subprocess.Popen(  # nosec B603: fixed argv
        [sys.executable, "-c", "pass"]
    ) as proc:
        kill_tree(proc)


def _gone(argv: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[bytes]:
    return subprocess.CompletedProcess(argv, 128)


def _hangs(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
    raise subprocess.TimeoutExpired(argv, kwargs["timeout"])


def _missing(_argv: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[bytes]:
    raise FileNotFoundError("taskkill")


@pytest.mark.parametrize(
    ("taskkill", "answer"),
    [
        ("taskkill.exe", lambda argv, **_: subprocess.CompletedProcess(argv, 0)),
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
    """``taskkill /F /T`` ends git and git-remote-https, within a bounded
    time; ``proc.kill()`` follows whatever taskkill did, or without it."""
    calls: list[object] = []

    def run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        calls.append((argv, kwargs["timeout"], kwargs["check"]))
        return answer(argv, **kwargs)

    proc = mock.create_autospec(subprocess.Popen, instance=True)
    proc.pid = 4321
    proc.kill.side_effect = lambda: calls.append("kill")
    monkeypatch.setattr(bounded_run, "POSIX", False)
    monkeypatch.setattr(bounded_run, "taskkill_path", lambda: taskkill)
    monkeypatch.setattr(bounded_run, "run_command", run)
    kill_tree(proc)
    tree = [(["taskkill.exe", "/F", "/T", "/PID", "4321"], 10.0, False)]
    assert calls == (tree if taskkill else []) + ["kill"]


def test_taskkill_is_found_below_the_system_root_or_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``%SystemRoot%\\System32`` first, then ``PATH``; ``None`` without
    either."""
    name = "taskkill.exe" if sys.platform == "win32" else "taskkill"
    on_path, root = tmp_path / "bin", tmp_path / "root"
    on_path.mkdir()
    (root / "System32").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)  # Windows looks in the current folder first
    monkeypatch.setenv("PATH", str(on_path))
    monkeypatch.delenv("SystemRoot", raising=False)
    assert taskkill_path() is None
    found = on_path / name
    found.write_bytes(b"")
    found.chmod(found.stat().st_mode | stat.S_IEXEC)
    assert Path(taskkill_path() or "") == found
    monkeypatch.setenv("SystemRoot", str(root))
    assert Path(taskkill_path() or "") == found
    below_root = root / "System32" / "taskkill.exe"
    below_root.write_bytes(b"")
    assert taskkill_path() == str(below_root)
