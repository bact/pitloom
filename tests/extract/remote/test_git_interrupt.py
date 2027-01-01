# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""An interrupted run leaves the command's pipe to the thread that reads it,
kills what git started, and a command that closes its output is still timed
and killed.

See also: test_git_hardening.py (what a server cannot do).
"""

from __future__ import annotations

import io
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import IO, NoReturn

import pytest

from pitloom.core._bounded_read import Sink
from pitloom.core.process_kill import POSIX, kill_tree
from pitloom.extract.remote import _git_dirs, _git_run
from pitloom.extract.remote._git_run import GitRunner, _capture, _drain
from tests._pid import wait_pid_gone
from tests._stand_in_git import fake_git

pytestmark = pytest.mark.platform

#: A git whose helper left its process group and holds the pipe.
_HELD_OUTSIDE_THE_GROUP = """\
import subprocess, sys, time
helper = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True
)
with open(sys.argv[1], "w", encoding="utf-8") as stream:
    stream.write(str(helper.pid))
print("out", flush=True)
"""

#: A command that closes its output and its messages, then runs on.
_CLOSES_AND_RUNS_ON = [
    sys.executable,
    "-c",
    "import os, time; os.close(1); os.close(2); time.sleep(120)",
]


class _Holder:
    """Stands in for ``_drain``: holds the pipe until the run has ended."""

    def __init__(self) -> None:
        self.reading = threading.Event()
        self.returned = threading.Event()
        self.done = threading.Event()
        self.closed: list[bool] = []

    def drain(self, stream: IO[bytes], _keep: list[bytes]) -> None:
        """Hold *stream*, then note whether it was closed meanwhile."""
        with stream:
            self.reading.set()
            self.closed.append(not self.returned.wait(60) or stream.closed)
        self.done.set()

    def check(self) -> None:
        """The run has ended: the pipe was still open, and the reader's."""
        self.returned.set()
        assert self.done.wait(30)
        assert self.closed == [False]


@pytest.fixture(name="holder")
def _holder(monkeypatch: pytest.MonkeyPatch) -> _Holder:
    """A reader that still holds the pipe when the run ends."""
    holder = _Holder()
    monkeypatch.setattr(_git_run, "_drain", holder.drain)
    return holder


@pytest.mark.parametrize("again", [False, True], ids=["once", "again-in-the-kill"])
def test_ctrl_c_leaves_the_pipe_to_the_thread_that_reads_it(
    monkeypatch: pytest.MonkeyPatch, holder: _Holder, again: bool
) -> None:
    """The run ends while the reader still holds the pipe, and does not
    close it, a second Ctrl-C while the command is killed included."""

    def interrupted(*_args: object) -> NoReturn:
        """Where the Ctrl-C lands: once the reader is running."""
        assert holder.reading.wait(30)
        raise KeyboardInterrupt

    def interrupted_kill(proc: subprocess.Popen[bytes]) -> None:
        """Kill *proc*, then get the second Ctrl-C."""
        kill_tree(proc)
        proc.wait(30)
        if again:
            raise KeyboardInterrupt

    monkeypatch.setattr(_git_run, "_await", interrupted)
    monkeypatch.setattr(_git_run, "kill_tree", interrupted_kill)
    with pytest.raises(KeyboardInterrupt):
        _capture([sys.executable, "-c", "import time; time.sleep(120)"], 60)
    holder.check()


@pytest.mark.skipif(not POSIX, reason="sends a signal to a thread")
def test_ctrl_c_while_the_reader_is_awaited_leaves_it_the_pipe(
    monkeypatch: pytest.MonkeyPatch, holder: _Holder
) -> None:
    """A join the signal interrupts marks the thread as ended on Python
    3.10-3.12, though it still reads."""
    main = threading.get_ident()

    sent = threading.Event()

    class Joined(threading.Thread):
        """A thread whose join gets the Ctrl-C."""

        def join(self, timeout: float | None = None) -> None:
            """Have the signal sent once the join has begun."""
            if holder.reading.is_set() and not sent.is_set():
                sent.set()
                sender = threading.Timer(
                    0.05, lambda: signal.pthread_kill(main, signal.SIGINT)
                )
                sender.start()
            super().join(timeout)

    fake = SimpleNamespace(Thread=Joined, Timer=threading.Timer, Event=threading.Event)
    monkeypatch.setattr(_git_run, "threading", fake)
    before = signal.signal(signal.SIGINT, signal.default_int_handler)
    try:
        with pytest.raises(KeyboardInterrupt):
            _capture(_CLOSES_AND_RUNS_ON, 60)
    finally:
        signal.signal(signal.SIGINT, before)
    holder.check()


def test_the_reader_closes_the_pipe_at_its_end() -> None:
    """The pipe left to the reader is not left open."""
    stream = io.BytesIO(b"fatal: no\n")
    keep = Sink(100)
    _drain(stream, keep)
    assert keep.data() == b"fatal: no\n"
    assert stream.closed


def test_a_command_is_noted_while_it_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    """A signal that removes the checkout stops it first."""
    running = _git_dirs._RUNNING  # pylint: disable=protected-access
    noted: list[bool] = []

    def awaited(proc: subprocess.Popen[bytes], *_args: object) -> int:
        noted.append(proc in running)
        return proc.wait(30)

    monkeypatch.setattr(_git_run, "_await", awaited)
    assert _capture([sys.executable, "-c", ""], 60)[0] == 0
    assert noted == [True] and not running


def test_a_command_that_closed_its_output_is_still_timed() -> None:
    """The time limit holds until the command has exited."""
    start = time.monotonic()
    status, out, _ = _capture(_CLOSES_AND_RUNS_ON, 2)
    assert (status, out) == (None, None)
    assert time.monotonic() - start < 60


def test_ctrl_c_kills_a_command_that_closed_its_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A Ctrl-C while the exit is awaited does not wait for the command."""
    started: list[subprocess.Popen[bytes]] = []

    class Interrupted(subprocess.Popen):  # type: ignore[type-arg]
        """A command whose first wait gets the Ctrl-C."""

        def wait(self, timeout: float | None = None) -> int:
            """Raise once, then wait."""
            if self not in started:
                started.append(self)
                raise KeyboardInterrupt
            return super().wait(timeout)

    fake = SimpleNamespace(
        Popen=Interrupted,
        PIPE=subprocess.PIPE,
        TimeoutExpired=subprocess.TimeoutExpired,
    )
    monkeypatch.setattr(_git_run, "subprocess", fake)
    start = time.monotonic()
    with pytest.raises(KeyboardInterrupt):
        _capture(_CLOSES_AND_RUNS_ON, 100)
    assert time.monotonic() - start < 60
    assert started[0].wait(30) != 0


@pytest.mark.skipif(not POSIX, reason="a helper in a session of its own")
@pytest.mark.parametrize("then", ["", "time.sleep(60)"], ids=["exited", "running"])
def test_a_helper_outside_the_group_does_not_keep_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, then: str
) -> None:
    """A kill cannot reach it: the pipe is left to it."""
    monkeypatch.setattr(_git_run, "REFUSED_KILL_WAIT_SECONDS", 0.5)
    pid_file = tmp_path / "pid.txt"
    script = [sys.executable, "-c", _HELD_OUTSIDE_THE_GROUP + then, str(pid_file)]
    start = time.monotonic()
    try:
        status, out, _ = _capture(script, 5)
        assert (status, out) == (None, None)
        assert time.monotonic() - start < 60
    finally:
        if pid_file.exists():
            os.kill(int(pid_file.read_text(encoding="utf-8")), signal.SIGKILL)


@pytest.mark.skipif(not POSIX, reason="a shell script stands in for git")
def test_ctrl_c_kills_what_git_started(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An interrupt of the caller does not leave git (or its helpers) running."""
    pid_file = tmp_path / "pid.txt"
    fake_git(tmp_path, monkeypatch, f"sleep 37 & echo $! > {pid_file}; wait")
    reading = threading.Event()

    def drain(stream: IO[bytes], err: Sink) -> None:
        reading.set()
        _drain(stream, err)

    monkeypatch.setattr(_git_run, "_drain", drain)

    def interrupt(_signum: int, _frame: object) -> None:
        raise KeyboardInterrupt

    def press_ctrl_c() -> None:
        """Interrupt the caller once git has started what must be killed, and
        the caller has the process: git runs before ``Popen()`` returns."""
        reading.wait(60)
        deadline = time.monotonic() + 60
        while not pid_file.exists() or not pid_file.read_text(encoding="utf-8"):
            if time.monotonic() > deadline:  # pragma: no cover
                break
            time.sleep(0.02)
        os.kill(os.getpid(), signal.SIGUSR1)

    previous = signal.signal(signal.SIGUSR1, interrupt)
    presser = threading.Thread(target=press_ctrl_c, daemon=True)
    presser.start()
    try:
        with pytest.raises(KeyboardInterrupt):
            GitRunner().run(["clone"], "clone", echo=False)
    finally:
        signal.signal(signal.SIGUSR1, previous)
        presser.join()
    pid = int(pid_file.read_text(encoding="utf-8"))
    assert wait_pid_gone(pid, 30), f"git's helper {pid} survived the interrupt"


class _StartInterrupted(threading.Thread):
    """A thread whose start() is where the Ctrl-C lands."""

    def start(self) -> None:
        raise KeyboardInterrupt


@pytest.mark.skipif(not POSIX, reason="a shell script stands in for git")
def test_ctrl_c_while_starting_the_reader_still_kills_git(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The interrupt can arrive before the read loop: git must still die."""
    fake_git(tmp_path, monkeypatch, "sleep 37")
    started: list[subprocess.Popen[bytes]] = []

    class Recording(subprocess.Popen):  # type: ignore[type-arg]
        """Popen that remembers the process it started."""

        def __init__(self, *args: object, **kwargs: object) -> None:
            super().__init__(*args, **kwargs)  # type: ignore[call-overload]
            started.append(self)

    # Patch the names the module under test uses, not the shared stdlib.
    monkeypatch.setattr(
        _git_run,
        "subprocess",
        SimpleNamespace(**{**vars(subprocess), "Popen": Recording}),
    )
    monkeypatch.setattr(
        _git_run,
        "threading",
        SimpleNamespace(**{**vars(threading), "Thread": _StartInterrupted}),
    )
    with pytest.raises(KeyboardInterrupt):
        GitRunner().run(["clone"], "clone", echo=False)
    assert started, "git was never started"
    assert wait_pid_gone(started[0].pid, 30), "git survived the interrupt"
