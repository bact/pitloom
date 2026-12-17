# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A program run with a time limit and bounded output
(:mod:`pitloom.core.bounded_run`): what is kept of its outputs, what is
killed and when, and that no wait is without a bound, a kill the system
refuses included.

See also: :mod:`tests.enrich.provenance_kit.test_runner_hardening` (the
same through the kit's runner).
"""

# pylint: disable=missing-function-docstring,protected-access

from __future__ import annotations

import io
import os
import subprocess  # nosec B404
import sys
import time
from pathlib import Path
from typing import IO

import pytest

from pitloom.core import bounded_run
from pitloom.core.bounded_run import (
    POSIX,
    NotStopped,
    StderrKeep,
    capture_started,
    start,
    stop,
)
from pitloom.core.internal_error import InternalError
from tests._pid import wait_pid_gone

pytestmark = pytest.mark.platform  # processes

_ENV = dict(os.environ)
_SLEEPS = "import time; time.sleep(600)"

#: A program that starts a child holding no pipe, writes its pid, then
#: runs the code after it.
_LEAVES_A_CHILD = (
    "import subprocess, sys, time\n"
    "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'],"
    " stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
    "open({pid_file!r}, 'w').write(str(c.pid))\n"
)


def _python(code: str) -> list[str]:
    return [sys.executable, "-c", code]


def _run(
    code: str,
    seconds: float = 60,
    *,
    out: int = 1000,
    err: int = 1000,
    after: bool = False,
    keep: StderrKeep = "head",
) -> bounded_run.Captured:
    proc = start(_python(code), env=_ENV, stdin=subprocess.DEVNULL)
    try:
        return capture_started(
            proc,
            seconds,
            stdout_limit=out,
            stderr_limit=err,
            kill_group_after=after,
            stderr_keep=keep,
        )
    finally:
        stop(proc)


def test_both_outputs_and_the_status_are_read() -> None:
    done = _run("import sys; print('out'); sys.stderr.write('err'); sys.exit(3)")
    assert (done.status, done.stdout.strip() if done.stdout else None) == (3, b"out")
    assert (done.stderr, done.stderr_dropped) == (b"err", 0)


@pytest.mark.parametrize(
    ("keep", "kept"), [("head", b"aaaa"), ("tail", b"bbbb")], ids=["head", "tail"]
)
def test_standard_error_keeps_its_first_or_its_last_bytes(
    keep: StderrKeep, kept: bytes
) -> None:
    """Over two read chunks, so the tail drops a whole chunk too."""
    code = "import sys; sys.stderr.write('a' * 100000 + 'b' * 100000)"
    done = _run(code, err=4, keep=keep)
    assert (done.status, done.stderr, done.stderr_dropped) == (0, kept, 199996)


def test_output_over_its_cap_stops_the_program() -> None:
    code = "import sys\nwhile True: sys.stdout.write('x' * 65536)"
    started = time.monotonic()
    done = _run(code, out=100000)
    assert done.stdout is None and done.status is not None and done.status != 0
    assert time.monotonic() - started < 30


def test_the_time_limit_kills_what_the_program_started(tmp_path: Path) -> None:
    pid_file = tmp_path / "pid"
    code = _LEAVES_A_CHILD.format(pid_file=str(pid_file)) + "time.sleep(600)\n"
    proc = start(_python(code), env=_ENV, stdin=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 30
        while not pid_file.is_file() or not pid_file.read_text(encoding="ascii"):
            assert time.monotonic() < deadline
            time.sleep(0.01)
        done = capture_started(proc, 0.2, stdout_limit=10, stderr_limit=10)
    finally:
        stop(proc)
    assert (done.status, done.stdout) == (None, None)
    assert wait_pid_gone(proc.pid)
    assert wait_pid_gone(int(pid_file.read_text(encoding="ascii")))


def test_a_program_that_closes_its_output_and_runs_on_is_stopped() -> None:
    code = "import os, time; os.close(1); os.close(2); time.sleep(600)"
    done = _run(code, 0.5)
    assert (done.status, done.stdout) == (None, None)


@pytest.mark.skipif(not POSIX, reason="an exited process anchors no tree on Windows")
@pytest.mark.parametrize("waitid", [True, False], ids=["waitid", "poll"])
def test_what_a_program_leaves_running_is_killed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, waitid: bool
) -> None:
    if not waitid:
        monkeypatch.setattr(bounded_run, "waitid", None)
    pid_file = tmp_path / "pid"
    done = _run(_LEAVES_A_CHILD.format(pid_file=str(pid_file)), after=True)
    assert done.status == 0
    assert wait_pid_gone(int(pid_file.read_text(encoding="ascii")))


def _refuse_kills(monkeypatch: pytest.MonkeyPatch, seconds: float) -> list[int]:
    """Make every kill of this module do nothing, as a kill the system
    refuses, and the wait after one *seconds*; the pids asked for."""
    asked: list[int] = []
    monkeypatch.setattr(bounded_run, "kill_tree", lambda proc: asked.append(proc.pid))
    monkeypatch.setattr(bounded_run, "REFUSED_KILL_WAIT_SECONDS", seconds)
    return asked


def test_a_kill_the_system_refuses_is_reported_within_a_bound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The run ends: a refused kill is waited for a bounded time, then
    raised, the program left as it is."""
    real_kill = bounded_run.kill_tree
    asked = _refuse_kills(monkeypatch, 0.3)
    # Ends by itself in a minute: a wait with no bound fails then, not later.
    lasting = "import time; time.sleep(60)"
    proc = start(_python(lasting), env=_ENV, stdin=subprocess.DEVNULL)
    started = time.monotonic()
    try:
        with pytest.raises(NotStopped, match="still running 0.3 seconds"):
            capture_started(proc, 0.1, stdout_limit=10, stderr_limit=10)
        assert time.monotonic() - started < 20
        assert asked == [proc.pid] and proc.poll() is None  # left running
        stop(proc)  # refused again: returns, within the same bound
        assert time.monotonic() - started < 20 and proc.poll() is None
    finally:
        real_kill(proc)
        proc.wait(30)


def test_a_failing_kill_is_waited_for_not_raised(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing(_proc: object) -> None:
        raise PermissionError("no")

    real_kill = bounded_run.kill_tree
    monkeypatch.setattr(bounded_run, "kill_tree", failing)
    monkeypatch.setattr(bounded_run, "REFUSED_KILL_WAIT_SECONDS", 0.2)
    proc = start(_python(_SLEEPS), env=_ENV, stdin=subprocess.DEVNULL)
    try:
        with pytest.raises(NotStopped):
            capture_started(proc, 0.1, stdout_limit=10, stderr_limit=10)
        stop(proc)
    finally:
        real_kill(proc)
        proc.wait(30)


@pytest.mark.parametrize("running", [True, False], ids=["running", "exited"])
def test_an_interrupt_kills_a_program_still_running(
    monkeypatch: pytest.MonkeyPatch, running: bool
) -> None:
    real_kill = bounded_run.kill_tree
    killed: list[int] = []

    def kill(proc: subprocess.Popen[bytes]) -> None:
        killed.append(proc.pid)
        real_kill(proc)

    def interrupted(proc: subprocess.Popen[bytes], *_args: object) -> bool:
        if not running:
            proc.wait(30)
        raise KeyboardInterrupt

    monkeypatch.setattr(bounded_run, "kill_tree", kill)
    monkeypatch.setattr(bounded_run, "_await_end", interrupted)
    code = _SLEEPS if running else "pass"
    proc = start(_python(code), env=_ENV, stdin=subprocess.DEVNULL)
    with pytest.raises(KeyboardInterrupt):
        capture_started(proc, 60, stdout_limit=10, stderr_limit=10)
    assert killed == ([proc.pid] if running else [])
    assert proc.returncode is not None
    assert proc.stdout is None or proc.stdout.closed


def test_an_interrupt_is_raised_when_the_kill_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def interrupted(*_args: object) -> bool:
        raise KeyboardInterrupt

    real_kill = bounded_run.kill_tree
    _refuse_kills(monkeypatch, 0.2)
    monkeypatch.setattr(bounded_run, "_await_end", interrupted)
    proc = start(_python(_SLEEPS), env=_ENV, stdin=subprocess.DEVNULL)
    try:
        with pytest.raises(KeyboardInterrupt):
            capture_started(proc, 60, stdout_limit=10, stderr_limit=10)
    finally:
        real_kill(proc)
        proc.wait(30)


def test_stop_ends_a_running_program_and_takes_an_exited_one() -> None:
    proc = start(_python(_SLEEPS), env=_ENV, stdin=subprocess.DEVNULL)
    stop(proc)
    assert proc.returncode is not None and wait_pid_gone(proc.pid)
    assert proc.stdout is not None and proc.stdout.closed
    stop(proc)  # again: nothing to do
    probe = start(_python("print('x')"), env=_ENV, discard_output=True)
    assert probe.stdout is None and probe.stderr is None
    stop(probe)
    assert probe.returncode is not None


def test_a_program_the_system_will_not_start_raises(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        start([str(tmp_path / "absent" / "program")], env=_ENV)


@pytest.mark.skipif(not POSIX, reason="process groups are POSIX")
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
    monkeypatch.setattr(bounded_run, "killpg", killpg)
    bounded_run.kill_group(4242)
    assert asked == [4242]


@pytest.mark.skipif(not POSIX, reason="os.waitid is POSIX")
@pytest.mark.parametrize(
    ("answer", "exited"),
    [("raises", True), ("something", True), ("nothing", False)],
)
def test_an_exit_is_asked_without_reaping(
    monkeypatch: pytest.MonkeyPatch, answer: str, exited: bool
) -> None:
    def waitid(*_args: object) -> object:
        if answer == "raises":
            raise ChildProcessError
        return object() if answer == "something" else None

    proc = start(_python(_SLEEPS), env=_ENV, stdin=subprocess.DEVNULL)
    try:
        with monkeypatch.context() as patched:
            patched.setattr(bounded_run, "waitid", waitid)
            assert bounded_run._has_exited(proc) is exited
    finally:
        stop(proc)
    assert bounded_run._has_exited(proc) is True  # its status is collected


def test_taskkill_is_found_below_the_system_root_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "System32").mkdir()
    own = tmp_path / "System32" / "taskkill.exe"
    own.write_bytes(b"")
    monkeypatch.setenv("SystemRoot", str(tmp_path))
    assert bounded_run.taskkill_path() == str(own)
    monkeypatch.setenv("SystemRoot", str(tmp_path / "absent"))
    monkeypatch.setattr(bounded_run, "_which", lambda name: f"found-{name}")
    assert bounded_run.taskkill_path() == "found-taskkill"
    monkeypatch.delenv("SystemRoot")
    assert bounded_run.taskkill_path() == "found-taskkill"


def test_a_tree_is_killed_with_taskkill_where_there_is_no_group(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The Windows branch, run on every OS: taskkill for the tree (also
    when it fails, or there is none), then the process itself."""
    ran: list[list[str]] = []

    def run_command(argv: list[str], **_kwargs: object) -> None:
        ran.append(argv)
        raise subprocess.TimeoutExpired(argv, 1)

    monkeypatch.setattr(bounded_run, "POSIX", False)
    monkeypatch.setattr(bounded_run, "run_command", run_command)
    for taskkill in ("tk", None):
        monkeypatch.setattr(bounded_run, "taskkill_path", lambda found=taskkill: found)
        proc = start(_python(_SLEEPS), env=_ENV, stdin=subprocess.DEVNULL)
        bounded_run.kill_tree(proc)
        assert proc.wait(30) != 0
        stop(proc)
        if taskkill:
            assert ran == [["tk", "/F", "/T", "/PID", str(proc.pid)]]


def test_a_read_the_system_refuses_ends_its_reader_quietly() -> None:
    """A pipe the program's end closed (Windows) is the end of the stream;
    a bug of Pitloom's own in a reader is not hidden with it."""

    def _refused(_stream: IO[bytes]) -> None:
        raise OSError(9, "Bad file descriptor")

    def _bug(_stream: IO[bytes]) -> None:
        raise InternalError("a reader's own bug")

    stream = io.BytesIO(b"left unread")
    # pylint: disable-next=protected-access
    bounded_run._quietly(_refused, stream)
    assert stream.closed
    stream = io.BytesIO()
    with pytest.raises(InternalError, match="a reader's own bug"):
        # pylint: disable-next=protected-access
        bounded_run._quietly(_bug, stream)
    assert stream.closed
