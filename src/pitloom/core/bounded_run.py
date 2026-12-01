# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Run another program with a time limit and bounded output: the one
spawn, read and kill path of every program Pitloom starts and reads back
(``git`` for a Git URL, the Model Provenance Kit for ``--provenance-scan``).

:func:`capture` starts an argv list (never a shell) in its own process
group (POSIX: its own session, so a kill reaches what it started), reads
its standard output in chunks up to a cap (the program is killed once it
writes more), drains its standard error to its end keeping the first or
the last bytes up to another cap, and kills the whole group when the
wall-clock limit passes or the caller is interrupted (Ctrl-C). A caller
that must tell a program the system will not start from one that failed
after it started calls :func:`start` and :func:`capture_started` itself:
only the first raises for the start. The limit
covers the read, the drain and the wait for the exit; once the program's
exit is collected (seen without reaping where ``os.waitid`` can, else
reaped), the timer kills nothing, so a run that ended in time is never
reported as killed, and no kill is sent to an id that may name another
process. A kill of a group whose
processes are gone is no error: Linux answers ``ESRCH``, macOS ``EPERM``
for the group of a process that has exited and is not yet reaped. Windows
has no process group to kill: ``taskkill /F /T`` ends the process tree
(found below ``%SystemRoot%\\System32`` first), then the process itself.

Not covered: a descendant that leaves the process group (``setsid``) and
keeps a pipe open keeps the read waiting until it exits; nothing here can
reach it.

See also: :mod:`pitloom.extract.remote._git_run` (git, with its size watch
of the checkout) and :mod:`pitloom.enrich.provenance_kit._runner` (the
kit). :mod:`pitloom.core._models_wheel_build_kill` kills a PEP 517 build,
which writes to a file rather than a pipe, with a grace period.
"""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess  # nosec B404
import threading
from collections import deque
from collections.abc import Callable, Iterator, Mapping
from contextlib import AbstractContextManager
from shutil import which as _which
from subprocess import run as run_command  # nosec B404
from threading import Timer
from typing import IO, Any, Literal, NamedTuple, cast

__all__ = [
    "POSIX",
    "Captured",
    "capture",
    "capture_started",
    "kill_group",
    "kill_tree",
    "start",
    "taskkill_path",
]

#: Whether a program runs in its own process group, killed as one;
#: elsewhere (Windows) ``taskkill`` ends the process tree.
POSIX = os.name == "posix"

#: Seconds ``taskkill`` may take to end a process tree.
TASKKILL_SECONDS = 10.0

#: Seconds the drain of a killed program's standard error may take to end
#: before its pipe is closed.
DRAIN_SECONDS = 10.0

#: Seconds the thread of a cancelled time limit may take to end.
TIMER_END_SECONDS = 1.0

#: Bytes read from a pipe at a time.
READ_CHUNK = 64 * 1024

#: Which bytes of a standard error over its cap are kept: the first ones
#: (``head``) or the last ones (``tail``, where a failing program says why).
StderrKeep = Literal["head", "tail"]

#: ``os.waitid`` where the platform has it (Linux; macOS from Python 3.13),
#: else ``None``: imported here so a test can take it away from this module
#: alone.
waitid: Callable[..., Any] | None = getattr(os, "waitid", None)

#: What watches a running process (the size of a directory it writes), as
#: a context manager entered once it has started.
Watch = Callable[[subprocess.Popen[bytes]], AbstractContextManager[None]]


class Captured(NamedTuple):
    """What a program run by :func:`capture` did.

    Attributes:
        status: Its exit status; ``None`` when it was killed for time.
        stdout: Its standard output; ``None`` when it wrote more than the
            cap (it was then killed).
        stderr: The first (or, kept as ``tail``, the last) bytes of its
            standard error, up to the cap.
        stderr_dropped: How many bytes of its standard error were past the
            cap (read and dropped: after the first ones kept, or before
            the last ones).
    """

    status: int | None
    stdout: bytes | None
    stderr: bytes
    stderr_dropped: int = 0


def taskkill_path() -> str | None:
    """The path of Windows' ``taskkill`` (``%SystemRoot%\\System32`` first, so
    a copy in the current folder is not run), or ``None`` when there is none."""
    root = os.environ.get("SystemRoot")
    if root:
        candidate = os.path.join(root, "System32", "taskkill.exe")
        if os.path.isfile(candidate):
            return candidate
    return _which("taskkill")


def kill_group(pid: int) -> None:
    """SIGKILL the process group *pid* leads (POSIX only); a group that is
    gone is no error (``ESRCH``, or ``EPERM`` on macOS for the group of a
    process that has exited and is not yet reaped)."""
    if not POSIX:  # pragma: no cover -- POSIX-only helper
        return
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def kill_tree(proc: subprocess.Popen[bytes]) -> None:
    """Kill *proc* and what it started (a helper that holds the pipe
    open): its process group on POSIX, its process tree elsewhere."""
    if POSIX:
        kill_group(proc.pid)
        return
    # The tree first: once *proc* is gone, taskkill cannot find its children.
    taskkill = taskkill_path()
    if taskkill is not None:
        # A non-zero exit means the process is already gone.
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            run_command(  # nosec B603: argv list, no shell
                [taskkill, "/F", "/T", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=TASKKILL_SECONDS,
            )
    proc.kill()


class _Sink:
    """The first or the last *limit* bytes read from a stream (*keep*), and
    a count of the rest."""

    def __init__(self, limit: int, keep: StderrKeep = "head") -> None:
        self.limit = limit
        self.keep: StderrKeep = keep
        self.chunks: deque[bytes] = deque()
        self.kept = 0
        self.total = 0

    def drain(self, stream: IO[bytes]) -> None:
        """Read *stream* to its end, keeping :attr:`limit` bytes of it, its
        first or its last: a program cannot fill the disk or memory with its
        messages (kept as ``tail``, at most one read chunk more than
        :attr:`limit` is held at a time)."""
        while block := stream.read(READ_CHUNK):
            self.total += len(block)
            if self.keep == "tail":
                self.chunks.append(block)
                self.kept += len(block)
                # The oldest chunk goes once the others hold the limit.
                while self.chunks and self.kept - len(self.chunks[0]) >= self.limit:
                    self.kept -= len(self.chunks.popleft())
                continue
            room = max(self.limit - self.kept, 0)
            if room:
                self.chunks.append(block[:room])
                self.kept += min(room, len(block))

    @property
    def dropped(self) -> int:
        """How many bytes read are not in :meth:`data`."""
        return max(self.total - self.limit, 0)

    def data(self) -> bytes:
        """The bytes kept: the first :attr:`limit`, or the last."""
        joined = b"".join(self.chunks)
        return joined[max(len(joined) - self.limit, 0) :]


def _await_exit_unreaped(pid: int) -> bool:
    """Wait for the child *pid* to exit without reaping it, where the
    platform can (:data:`waitid`): the id then still names its process
    group, so a kill of the group cannot reach a later process given the
    same id. Returns whether it waited; elsewhere (or when the wait fails)
    it returns ``False`` at once, and a kill reaches what the program
    started while it runs."""
    if waitid is None:
        return False
    try:
        waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT)
    except OSError:
        return False
    return True


def _exited_unreaped(pid: int) -> bool:
    """Whether the child *pid*, not reaped, has exited, asked without
    waiting or reaping (:data:`waitid`); ``False`` where it cannot be asked
    so."""
    if waitid is None:
        return False
    try:
        return waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT | os.WNOHANG) is not None
    except OSError:  # already reaped: nothing left to kill
        return True


class _Expiry:
    """The time limit of one run of *proc*: :meth:`expire` (the timer's
    function) kills it unless its run is collected (:meth:`collected`), or
    it has ended on its own with its standard error drained (*drain*
    finished); whether it killed is :attr:`killed`. One lock orders the
    timer and the caller, so a kill never follows the collection.

    Where :data:`waitid` sees the exit before the reap (Linux; macOS from
    Python 3.13), the run is collected before its id is given back, so no
    kill can reach another process. Elsewhere it is collected once
    reaped: on Windows the process handle the caller holds keeps the id
    from being given again; on a POSIX system without :data:`waitid` a
    timer firing while the caller's wait reaps a program that has just
    exited can still send its kill, a window of microseconds."""

    def __init__(self, proc: subprocess.Popen[bytes], drain: threading.Thread) -> None:
        self.proc = proc
        self.drain = drain
        self.lock = threading.Lock()
        self.done = False
        self.killed = False

    def _ended(self) -> bool:
        """Whether the program has ended on its own and said all it had to
        say: its standard error drained, and its exit seen (without reaping
        where :data:`waitid` can; else :meth:`subprocess.Popen.poll`, which
        reaps: only once the drain is over, when nothing is left to kill)."""
        if self.drain.is_alive():
            return False
        if POSIX and waitid is not None:
            return _exited_unreaped(self.proc.pid)
        return self.proc.poll() is not None

    def expire(self) -> None:
        """Kill the program for time, unless its run is over."""
        with self.lock:
            if self.done or self.proc.returncode is not None or self._ended():
                return
            self.killed = True
            kill_tree(self.proc)

    def collected(self) -> None:
        """Mark the run over: from now on :meth:`expire` kills nothing."""
        with self.lock:
            self.done = True


@contextlib.contextmanager
def _watched(proc: subprocess.Popen[bytes], watch: Watch | None) -> Iterator[None]:
    """*watch* of *proc* while the block runs (nothing when ``None``)."""
    if watch is None:
        yield
        return
    with watch(proc):
        yield


def _read_capped(
    proc: subprocess.Popen[bytes], limit: int, watch: Watch | None
) -> bytes | None:
    """The standard output of *proc*, read to its end under *watch*; past
    *limit* bytes, ``None``, *proc*'s tree killed."""
    chunks: list[bytes] = []
    size = 0
    stdout = cast(IO[bytes], proc.stdout)  # a pipe: set by PIPE
    with _watched(proc, watch):
        while block := stdout.read(READ_CHUNK):
            size += len(block)
            if size > limit:
                kill_tree(proc)
                return None
            chunks.append(block)
    return b"".join(chunks)


def _settle_drain(drain: threading.Thread) -> None:
    """Wait, at most :data:`DRAIN_SECONDS`, for the drain of a program that
    was just killed to reach the end of its standard error: its pipe is
    closed on the way out, and a read of a closed pipe would fail in the
    thread. A drain never started is left as it is."""
    if drain.is_alive():
        drain.join(DRAIN_SECONDS)


def _end_timer(timer: Timer) -> None:
    """Wait, at most :data:`TIMER_END_SECONDS`, for the thread of *timer*,
    cancelled once its run is collected, to end: it wakes at once and calls
    nothing, or its :meth:`_Expiry.expire` finds the run collected and kills
    nothing (one already killing held the lock the collection waited for),
    so no thread of the run outlives it. A timer never started is left as
    it is."""
    if timer.is_alive():
        timer.join(TIMER_END_SECONDS)


def _collect(expiry: _Expiry, *, kill_group_after: bool) -> int:
    """The exit status of the program *expiry* times, once its output is
    read: still under the timer, so a program that closed its output and
    runs on, or a helper holding its standard error, is killed when the
    time passes. Its exit seen unreaped, its id still names its group: the
    kills here reach no other process. With *kill_group_after* (POSIX),
    what it left running in its group is killed."""
    proc = expiry.proc
    seen = POSIX and _await_exit_unreaped(proc.pid)
    if kill_group_after and POSIX:
        kill_group(proc.pid)
    expiry.drain.join()
    if seen:
        expiry.collected()
    status = proc.wait()
    expiry.collected()
    return status


def start(
    command: list[str],
    *,
    env: Mapping[str, str],
    cwd: str | None = None,
    stdin: int | None = None,
    discard_output: bool = False,
) -> subprocess.Popen[bytes]:
    """Start *command* (an argv list, no shell) in *env* and *cwd*, as
    :func:`capture` runs it: its own process group (POSIX), both outputs
    piped, *stdin* passed on (``subprocess.DEVNULL`` for none; the default
    inherits the caller's). Hand it to :func:`capture_started` at once:
    until then nothing bounds or kills it. With *discard_output*, both
    outputs go to ``subprocess.DEVNULL`` instead: a start that only proves
    the system starts it, which the caller kills at once (:func:`kill_tree`)
    and never hands to :func:`capture_started`.

    Raises:
        OSError: The system did not start it (not found, no permission, a
            format it does not run); nothing runs.
    """
    output = subprocess.DEVNULL if discard_output else subprocess.PIPE
    return subprocess.Popen(  # nosec B603: argv list, no shell
        command,
        stdin=stdin,
        stdout=output,
        stderr=output,
        env=dict(env),
        cwd=cwd,
        # Its own process group, so a kill reaches what it started (a
        # helper holds the pipe open).
        start_new_session=POSIX,
    )


# pylint: disable-next=too-many-arguments
def capture(
    command: list[str],
    seconds: float,
    *,
    env: Mapping[str, str],
    stdout_limit: int,
    stderr_limit: int,
    cwd: str | None = None,
    stdin: int | None = None,
    watch: Watch | None = None,
    kill_group_after: bool = False,
    stderr_keep: StderrKeep = "head",
) -> Captured:
    """Run *command* (an argv list, no shell) in *env* and *cwd* for at most
    *seconds*, reading at most *stdout_limit* bytes of its standard output
    and keeping *stderr_limit* bytes of its standard error: the first ones,
    or with *stderr_keep* ``tail`` the last ones: :func:`start`, then
    :func:`capture_started`, whose docstring has the rest.

    Raises:
        OSError: The system did not start it, or a read or a kill failed
            after the start.
    """
    return capture_started(
        start(command, env=env, cwd=cwd, stdin=stdin),
        seconds,
        stdout_limit=stdout_limit,
        stderr_limit=stderr_limit,
        watch=watch,
        kill_group_after=kill_group_after,
        stderr_keep=stderr_keep,
    )


# pylint: disable-next=too-many-arguments
def capture_started(
    proc: subprocess.Popen[bytes],
    seconds: float,
    *,
    stdout_limit: int,
    stderr_limit: int,
    watch: Watch | None = None,
    kill_group_after: bool = False,
    stderr_keep: StderrKeep = "head",
) -> Captured:
    """Bound the run of *proc* (as :func:`start` returned it) to *seconds*,
    reading at most *stdout_limit* bytes of its standard output and keeping
    *stderr_limit* bytes of its standard error: the first ones, or with
    *stderr_keep* ``tail`` the last ones.

    The process group (the process tree on Windows) is killed when the
    time passes, when the output passes its cap, and when the caller is
    interrupted (any :class:`BaseException` while it runs, which is then
    re-raised, once the drain of its standard error is over). The time
    covers the read, the drain of its standard error (a helper holding it
    open is killed with the group) and the wait for its exit; a timer that
    fires once the run is collected kills nothing (:class:`_Expiry`), and
    the run is reported as killed for time only when the timer's kill came
    first. *watch* is entered once it has
    started, around the read (it may kill it). With *kill_group_after*,
    what it left running in its process group after its own exit is
    killed too (POSIX only: on Windows an exited process no longer anchors
    its tree).

    Raises:
        OSError: A read or a kill failed: the program had started.
    """
    with proc:
        errors = _Sink(stderr_limit, stderr_keep)
        drain = threading.Thread(
            target=errors.drain, args=(cast(IO[bytes], proc.stderr),), daemon=True
        )
        expiry = _Expiry(proc, drain)
        timer = Timer(seconds, expiry.expire)
        try:
            # Started inside the try: a Ctrl-C landing in a thread's start()
            # must kill the program.
            timer.start()
            drain.start()
            out = _read_capped(proc, stdout_limit, watch)
            status = _collect(expiry, kill_group_after=kill_group_after)
        except BaseException:  # Ctrl-C must not leave the program running
            if proc.returncode is None:
                kill_tree(proc)
            _settle_drain(drain)
            raise
        finally:
            # Waits for a timer already firing: none fires after this.
            expiry.collected()
            timer.cancel()
            _end_timer(timer)
    if expiry.killed:
        return Captured(None, None, errors.data(), errors.dropped)
    return Captured(status, out, errors.data(), errors.dropped)
