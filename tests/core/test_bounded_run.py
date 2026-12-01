# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The shared bounded run of another program: standard error kept up to its
cap and the rest counted, a time limit that kills it, and what it leaves
running after its own exit killed with ``kill_group_after``.

See also: tests/extract/remote/test_git_hardening.py and
tests/extract/remote/test_git_edges.py (git through it, its kill on each
OS) and tests/enrich/provenance_kit/test_runner.py (the kit through it).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import contextlib
import os
import subprocess  # nosec B404
import sys
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import IO, Any

import pytest

from pitloom.core import bounded_run
from pitloom.core.bounded_run import POSIX, StderrKeep, capture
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

    def is_alive(self) -> bool:
        """No thread: nothing to wait for once cancelled."""
        return False


@pytest.fixture(name="timer")
def _timer(monkeypatch: pytest.MonkeyPatch) -> type[_FiringTimer]:
    """:class:`_FiringTimer` as the timer of the module under test only, and
    a spy on its kills."""
    _FiringTimer.made = []
    _FiringTimer.on_cancel = False
    # The name the module under test calls, not threading's own.
    monkeypatch.setattr(bounded_run, "Timer", _FiringTimer)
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


def test_a_program_the_system_will_not_start_raises_from_start_alone(
    tmp_path: Path,
) -> None:
    """Every OS: a path to nothing. capture() raises what start() raises."""
    absent = [str(tmp_path / "absent")]
    with pytest.raises(FileNotFoundError):
        bounded_run.start(absent, env=_ENV)
    with pytest.raises(FileNotFoundError):
        capture(absent, 60, env=_ENV, stdout_limit=1, stderr_limit=1)


class _HeldTimer(threading.Timer):
    """A time limit's thread that ends only once joined: a run that does
    not join it leaves it alive, with no race against its own end."""

    def __init__(self, interval: float, function: Callable[..., object]) -> None:
        super().__init__(interval, function)
        self.release = threading.Event()

    def run(self) -> None:
        self.release.wait()
        super().run()

    def join(self, timeout: float | None = None) -> None:
        self.release.set()
        super().join(timeout)


@pytest.fixture(name="held_timers")
def _held_timers(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[_HeldTimer]]:
    """Every time limit of the test's runs a :class:`_HeldTimer`, each
    released and ended at teardown."""
    made: list[_HeldTimer] = []

    def _timer(interval: float, function: Callable[..., object]) -> _HeldTimer:
        made.append(_HeldTimer(interval, function))
        return made[-1]

    # The name the module under test calls, not threading's own.
    monkeypatch.setattr(bounded_run, "Timer", _timer)
    yield made
    for timer in made:
        timer.join(5)


@pytest.mark.usefixtures("held_timers")
def test_a_failure_after_the_start_is_raised_by_capture_started(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The program started: what the read raised, as it is, the program
    killed, and its standard error's drain over before its pipe closes
    (a slow drain, so a read of the closed pipe would fail in the thread)."""
    killed: list[int] = []
    kill_tree = bounded_run.kill_tree
    # pylint: disable-next=protected-access
    sink_class = bounded_run._Sink
    drain = sink_class.drain

    def _read(*_args: object) -> bytes:
        raise OSError(5, "Input/output error")

    def _kill(proc: subprocess.Popen[bytes]) -> None:
        killed.append(proc.pid)
        kill_tree(proc)

    drains: list[threading.Thread] = []

    def _slow_drain(sink: Any, stream: IO[bytes]) -> None:
        drains.append(threading.current_thread())
        threading.Event().wait(0.5)
        drain(sink, stream)

    proc = bounded_run.start(_python("import time; time.sleep(600)"), env=_ENV)
    monkeypatch.setattr(bounded_run, "_read_capped", _read)
    monkeypatch.setattr(bounded_run, "kill_tree", _kill)
    monkeypatch.setattr(sink_class, "drain", _slow_drain)
    with pytest.raises(OSError) as caught:
        bounded_run.capture_started(proc, 60, stdout_limit=1, stderr_limit=1)
    assert caught.value.errno == 5 and killed == [proc.pid]
    assert proc.returncode is not None  # killed and reaped
    assert len(drains) == 1 and not drains[0].is_alive()  # the drain ended first
    assert not _timers_of(proc)  # its cancelled time limit's thread too


def _timers_of(proc: subprocess.Popen[bytes]) -> list[threading.Thread]:
    """The live time-limit threads of *proc*'s run (its timer calls the
    ``expire`` of an object holding *proc*)."""
    return [
        thread
        for thread in threading.enumerate()
        if isinstance(thread, threading.Timer)
        and getattr(getattr(thread.function, "__self__", None), "proc", None) is proc
    ]


@pytest.mark.parametrize("fails", [False, True], ids=["ends", "read-fails"])
def test_no_thread_of_a_run_outlives_it(
    monkeypatch: pytest.MonkeyPatch, held_timers: list[_HeldTimer], fails: bool
) -> None:
    """Its time limit's thread is joined once cancelled, on each way out."""
    proc = bounded_run.start(_python("print('x')"), env=_ENV)
    if fails:
        monkeypatch.setattr(
            bounded_run, "_read_capped", _raises(OSError(5, "Input/output error"))
        )
    with contextlib.suppress(OSError):
        bounded_run.capture_started(proc, 60, stdout_limit=10, stderr_limit=10)
    assert len(held_timers) == 1  # the run's own, held until joined
    assert proc.returncode is not None and not _timers_of(proc)


def _raises(error: BaseException) -> Callable[..., Any]:
    def _raise(*_args: object, **_kwargs: object) -> Any:
        raise error

    return _raise
