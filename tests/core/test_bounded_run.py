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

import contextlib
import io
import os
import signal
import subprocess  # nosec B404
import sys
import time
from pathlib import Path
from typing import IO

import pytest

from pitloom.core import bounded_run, process_kill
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
#: Ends by itself in seconds: a wait with no bound fails then, not later,
#: and a test that lost its kill leaves no sleeper behind for long.
_SLEEPS = "import time; time.sleep(20)"
#: The longest a bounded wait of these tests may take, the sleeper's own
#: end well after it.
_PROMPT = 12.0

#: A program that starts a child holding no pipe, writes its pid, then
#: runs the code after it.
_LEAVES_A_CHILD = (
    "import subprocess, sys, time\n"
    "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)'],"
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
    keep: StderrKeep = "head",
) -> bounded_run.Captured:
    proc = start(_python(code), env=_ENV, stdin=subprocess.DEVNULL)
    try:
        return capture_started(
            proc,
            seconds,
            stdout_limit=out,
            stderr_limit=err,
            stderr_keep=keep,
        )
    finally:
        stop(proc)


def test_both_outputs_and_the_status_are_read() -> None:
    done = _run("import sys; print('out'); sys.stderr.write('err'); sys.exit(3)")
    assert (done.status, done.stdout.strip() if done.stdout else None) == (3, b"out")
    assert (done.stderr, done.stderr_dropped) == (b"err", 0)


def test_without_process_groups_an_exit_ends_the_job_not_a_group(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Windows: no group to kill once the program exits; its job is ended
    instead."""
    killed: list[int] = []
    ended: list[subprocess.Popen[bytes]] = []
    monkeypatch.setattr(bounded_run, "POSIX", False)
    monkeypatch.setattr(bounded_run, "kill_group", killed.append)
    monkeypatch.setattr(bounded_run, "end_job", ended.append)
    assert _run("print('out')").status == 0
    assert not killed
    assert len(ended) == 1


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
    code = _LEAVES_A_CHILD.format(pid_file=str(pid_file)) + "time.sleep(20)\n"
    proc = start(_python(code), env=_ENV, stdin=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 30
        while not pid_file.is_file() or not pid_file.read_text(encoding="ascii"):
            assert time.monotonic() < deadline
            time.sleep(0.01)
        started = time.monotonic()
        done = capture_started(proc, 0.2, stdout_limit=10, stderr_limit=10)
        elapsed = time.monotonic() - started
    finally:
        stop(proc)
    assert (done.status, done.stdout) == (None, None)
    assert elapsed < _PROMPT
    assert wait_pid_gone(proc.pid)
    assert wait_pid_gone(int(pid_file.read_text(encoding="ascii")))


def test_a_program_that_closes_its_output_and_runs_on_is_stopped() -> None:
    code = "import os, time; os.close(1); os.close(2); time.sleep(20)"
    started = time.monotonic()
    done = _run(code, 0.5)
    assert (done.status, done.stdout) == (None, None)
    assert time.monotonic() - started < _PROMPT


@pytest.mark.parametrize("waitid", [True, False], ids=["waitid", "poll"])
def test_what_a_program_leaves_running_is_killed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, waitid: bool
) -> None:
    if not waitid:
        monkeypatch.setattr(bounded_run, "waitid", None)
    pid_file = tmp_path / "pid"
    done = _run(_LEAVES_A_CHILD.format(pid_file=str(pid_file)))
    assert done.status == 0
    assert wait_pid_gone(int(pid_file.read_text(encoding="ascii")))


#: A program that writes a report, leaves a child holding its standard
#: output open (in its own group, or with *session*, outside it) and exits.
_LEAVES_ITS_OUTPUT_HELD = (
    "import subprocess, sys\n"
    "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)'],"
    " start_new_session={session})\n"
    "open({pid_file!r}, 'w').write(str(c.pid))\n"
    "sys.stdout.write('report'); sys.stderr.write('said')\n"
)


@pytest.mark.parametrize("session", [False, True], ids=["in-group", "outside"])
def test_a_report_is_kept_when_a_child_holds_the_output_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, session: bool
) -> None:
    """The program's own exit ends the run: a child of its group that holds
    the pipe is killed (its job on Windows), one outside it is waited for a
    short bound only; the report is read either way, well within the time limit."""
    monkeypatch.setattr(bounded_run, "AFTER_EXIT_SECONDS", 0.5)
    pid_file = tmp_path / "pid"
    code = _LEAVES_ITS_OUTPUT_HELD.format(pid_file=str(pid_file), session=session)
    started = time.monotonic()
    try:
        done = _run(code, 15)
        elapsed = time.monotonic() - started
    finally:
        child = int(pid_file.read_text(encoding="ascii"))
        if session or not POSIX:  # not of the group: this test's to end
            with contextlib.suppress(OSError):
                os.kill(child, signal.SIGTERM)
    assert (done.status, done.stdout, done.stderr) == (0, b"report", b"said")
    assert elapsed < 10
    assert wait_pid_gone(child)


class _Asked(BaseException):
    """What a caller's watch raises to end a run."""


def test_what_the_watch_raises_kills_the_program_and_is_raised() -> None:
    """A caller's watch is asked at each look; what it raises (a
    termination signal held for it) ends the run as an interrupt does."""
    looks: list[float] = []

    def watch() -> None:
        looks.append(time.monotonic())
        if len(looks) > 3:
            raise _Asked

    proc = start(_python(_SLEEPS), env=_ENV, stdin=subprocess.DEVNULL)
    started = time.monotonic()
    try:
        with pytest.raises(_Asked):
            capture_started(proc, 15, stdout_limit=10, stderr_limit=10, watch=watch)
        assert time.monotonic() - started < _PROMPT
        assert proc.returncode is not None  # killed and reaped
    finally:
        stop(proc)
    assert wait_pid_gone(proc.pid)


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
    real_kill = process_kill.kill_tree
    asked = _refuse_kills(monkeypatch, 0.3)
    proc = start(_python(_SLEEPS), env=_ENV, stdin=subprocess.DEVNULL)
    started = time.monotonic()
    try:
        with pytest.raises(NotStopped, match="still running 0.3 seconds"):
            capture_started(proc, 0.1, stdout_limit=10, stderr_limit=10)
        assert time.monotonic() - started < _PROMPT
        assert asked == [proc.pid] and proc.poll() is None  # left running
        stop(proc)  # refused again: returns, within the same bound
        assert time.monotonic() - started < _PROMPT and proc.poll() is None
    finally:
        real_kill(proc)
        proc.wait(30)


def test_a_failing_kill_is_waited_for_not_raised(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing(_proc: object) -> None:
        raise PermissionError("no")

    real_kill = process_kill.kill_tree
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
    real_kill = process_kill.kill_tree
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

    real_kill = process_kill.kill_tree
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
