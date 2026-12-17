# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Run another program with a time limit and bounded output, and stop it
whatever happens: the spawn, read and kill path of the Model Provenance
Kit (``--provenance-scan``).

:func:`start` starts an argv list (never a shell) in its own process group
(POSIX: its own session, so a kill reaches what it started).
:func:`capture_started` reads its standard output up to a cap and drains
its standard error to its end, keeping the first or the last bytes up to
another cap, each in a thread of its own, while the calling thread waits
with a deadline: it kills the whole group when the wall-clock limit
passes, when the output passes its cap, or when the caller is interrupted
(Ctrl-C). Every wait is bounded. A kill the system refuses (or a process
that outlives its kill) is waited for at most
:data:`REFUSED_KILL_WAIT_SECONDS`, then reported (:class:`NotStopped`):
the process is left as it is, and a pipe a reader thread still holds is
left to that thread, never closed under it (a close would wait for the
read). :func:`stop` ends a started program on every way out the same way.

A kill of a group whose processes are gone is no error: Linux answers
``ESRCH``, macOS ``EPERM`` for the group of a process that has exited and
is not yet reaped. The calling thread alone kills and reaps, in that
order, so no kill is sent to an id that may name another process: the
exit is seen without reaping where ``os.waitid`` can. Windows has no
process group to kill: ``taskkill /F /T`` ends the process tree (found
below ``%SystemRoot%\\System32`` first), then the process itself.

Not covered: a descendant that leaves the process group (``setsid``) and
keeps a pipe open keeps that pipe's reader thread waiting until it exits;
the run itself still ends at its limit.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (the kit) and
:mod:`pitloom.extract.remote._git_run` (git, with its own size watch of
the checkout).
"""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess  # nosec B404
import threading
from collections import deque
from collections.abc import Callable, Mapping
from shutil import which as _which
from subprocess import run as run_command  # nosec B404
from time import monotonic, sleep
from typing import IO, Any, Final, Literal, NamedTuple

from pitloom.core.internal_error import reraise_internal

__all__ = [
    "POSIX",
    "REFUSED_KILL_WAIT_SECONDS",
    "Captured",
    "NotStopped",
    "capture_started",
    "kill_group",
    "kill_tree",
    "start",
    "stop",
    "taskkill_path",
]

#: Whether a program runs in its own process group, killed as one;
#: elsewhere (Windows) ``taskkill`` ends the process tree.
POSIX: Final = os.name == "posix"

#: Seconds ``taskkill`` may take to end a process tree.
TASKKILL_SECONDS: Final = 10.0

#: Seconds a program may take to be gone once it was killed, and its
#: reader threads to reach the end of its outputs, before it is given up
#: (:class:`NotStopped`): a kill the system refuses cannot hang the run.
REFUSED_KILL_WAIT_SECONDS = 5.0

#: Bytes read from a pipe at a time.
READ_CHUNK: Final = 64 * 1024

#: The first and the longest wait between two looks at whether a program
#: has exited, in seconds; each wait is twice the one before.
_FIRST_POLL_SECONDS: Final = 0.001
_MAX_POLL_SECONDS: Final = 0.05

#: Which bytes of a standard error over its cap are kept: the first ones
#: (``head``) or the last ones (``tail``, where a failing program says why).
StderrKeep = Literal["head", "tail"]

#: ``os.waitid`` where the platform has it (Linux; macOS from Python 3.13),
#: else ``None``: imported here so a test can take it away from this module
#: alone.
waitid: Callable[..., Any] | None = getattr(os, "waitid", None)
#: ``os.killpg`` (POSIX), under this module's own name for the same reason.
killpg: Callable[[int, int], None] | None = getattr(os, "killpg", None)


class NotStopped(OSError):
    """A program that was killed and is still running
    :data:`REFUSED_KILL_WAIT_SECONDS` later: the system refused the kill.
    It is left as it is."""


class Captured(NamedTuple):
    """What a program run under :func:`capture_started` did.

    Attributes:
        status: Its exit status; ``None`` when it was killed for time.
        stdout: Its standard output; ``None`` when it wrote more than the
            cap (it was then killed), or was killed for time.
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
    process that has exited and is not yet reaped). A kill the system
    refuses answers ``EPERM`` too: the caller's bounded wait tells the two
    apart."""
    if killpg is None:  # pragma: no cover -- POSIX-only helper
        return
    try:
        killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def kill_tree(proc: subprocess.Popen[bytes]) -> None:
    """Kill *proc* and what it started (a helper that holds the pipe
    open): its process group on POSIX, its process tree elsewhere.

    Raises:
        OSError: Windows refused to end the process itself.
    """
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


class _Head:
    """The standard output of a program, read up to *limit* bytes: past
    them the read stops and :attr:`over` is set."""

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.chunks: list[bytes] = []
        self.size = 0
        self.over = False

    def read(self, stream: IO[bytes]) -> None:
        """Read *stream* to its end, or until it holds more than
        :attr:`limit` bytes."""
        while block := stream.read(READ_CHUNK):
            self.size += len(block)
            if self.size > self.limit:
                self.over = True
                return
            self.chunks.append(block)

    def data(self) -> bytes:
        """The bytes read."""
        return b"".join(self.chunks)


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


def _quietly(read: Callable[[IO[bytes]], None], stream: IO[bytes]) -> None:
    """*read* of *stream* in a thread of its own, which closes it when the
    read ends: a read the system refuses (the pipe closed by the program's
    end on Windows) ends it, as the end of the stream does. A stream left
    to this thread (:func:`_release`) is so closed by it."""
    try:
        try:
            read(stream)
        finally:
            stream.close()
    except (OSError, ValueError) as exc:
        reraise_internal(exc)


def _has_exited(proc: subprocess.Popen[bytes]) -> bool:
    """Whether *proc* has exited: asked without reaping where
    :data:`waitid` can (its id then still names its process group, so a
    kill of the group reaches no later process), else by
    :meth:`subprocess.Popen.poll`, which reaps."""
    if proc.returncode is not None:
        return True
    if POSIX and waitid is not None:
        try:
            seen = waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOWAIT | os.WNOHANG)
        except OSError:  # already reaped: nothing left to wait for
            return True
        return seen is not None
    return proc.poll() is not None


def _exit_seen(proc: subprocess.Popen[bytes], deadline: float) -> bool:
    """Wait until *proc* has exited or *deadline* (a :func:`time.monotonic`
    time) passes; whether it has exited."""
    wait = _FIRST_POLL_SECONDS
    while not _has_exited(proc):
        left = deadline - monotonic()
        if left <= 0:
            return False
        sleep(min(wait, left))
        wait = min(wait * 2, _MAX_POLL_SECONDS)
    return True


def _joined(thread: threading.Thread, deadline: float) -> bool:
    """Wait for *thread* (started or not) until *deadline*; whether it has
    ended, or never ran."""
    if thread.is_alive():
        thread.join(max(deadline - monotonic(), 0.0))
    return not thread.is_alive()


def _settle_killed(
    proc: subprocess.Popen[bytes], readers: tuple[threading.Thread, ...]
) -> None:
    """Kill *proc*'s tree and wait, at most
    :data:`REFUSED_KILL_WAIT_SECONDS`, for its exit and for *readers* to
    reach the end of its outputs; its exit is then reaped.

    Raises:
        NotStopped: It is still running: the system refused the kill.
    """
    with contextlib.suppress(OSError):  # the wait below tells a refusal
        kill_tree(proc)
    deadline = monotonic() + REFUSED_KILL_WAIT_SECONDS
    if not _exit_seen(proc, deadline):
        raise NotStopped(
            f"still running {REFUSED_KILL_WAIT_SECONDS:g} seconds after it was "
            "killed; left running"
        )
    proc.wait()  # its exit was seen: returns at once
    for reader in readers:
        _joined(reader, deadline)


def _release(
    proc: subprocess.Popen[bytes], readers: Mapping[str, threading.Thread]
) -> None:
    """Close each pipe of *proc* no reader thread still holds; a pipe one
    of *readers* (by the pipe's attribute name) is still reading is taken
    off *proc* and left to that thread: closing it would wait for the
    read."""
    for name in ("stdin", "stdout", "stderr"):
        pipe = getattr(proc, name)
        if pipe is None:
            continue
        reader = readers.get(name)
        if reader is not None and reader.is_alive():
            setattr(proc, name, None)
            continue
        with contextlib.suppress(OSError):
            pipe.close()


def stop(proc: subprocess.Popen[bytes]) -> None:
    """Stop *proc*, a program :func:`start` started, on any way out: its
    tree killed unless its exit is collected, its exit waited for at most
    :data:`REFUSED_KILL_WAIT_SECONDS` and reaped, the pipes it still holds
    closed (one left to a reader thread is that thread's). A kill that
    fails is no error here (it would hide what the caller raises): a
    process still running after the wait is left as it is."""
    if proc.returncode is None:
        with contextlib.suppress(OSError):
            kill_tree(proc)
        if _exit_seen(proc, monotonic() + REFUSED_KILL_WAIT_SECONDS):
            proc.wait()
    _release(proc, {})


def start(
    command: list[str],
    *,
    env: Mapping[str, str],
    cwd: str | None = None,
    stdin: int | None = None,
    discard_output: bool = False,
) -> subprocess.Popen[bytes]:
    """Start *command* (an argv list, no shell) in *env* and *cwd*: its own
    process group (POSIX), both outputs piped, *stdin* passed on
    (``subprocess.DEVNULL`` for none; the default inherits the caller's).
    Hand it to :func:`capture_started` at once, and to :func:`stop` on the
    way out: until then nothing bounds or kills it. With *discard_output*,
    both outputs go to ``subprocess.DEVNULL`` instead: a start that only
    proves the system starts it, which the caller stops at once.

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


def _await_end(
    proc: subprocess.Popen[bytes],
    out: _Head,
    readers: tuple[threading.Thread, threading.Thread],
    deadline: float,
    kill_group_after: bool,
) -> bool:
    """Wait until *deadline* for the run of *proc* to end by itself: its
    standard output read to its end within the cap, its exit seen, what it
    left running in its group killed (*kill_group_after*, POSIX), its
    standard error drained. Whether it did; ``False`` leaves it to be
    killed."""
    if not _joined(readers[0], deadline) or out.over:
        return False
    if not _exit_seen(proc, deadline):
        return False
    if kill_group_after and POSIX:
        kill_group(proc.pid)
    return _joined(readers[1], deadline)


# pylint: disable-next=too-many-arguments
def capture_started(
    proc: subprocess.Popen[bytes],
    seconds: float,
    *,
    stdout_limit: int,
    stderr_limit: int,
    kill_group_after: bool = False,
    stderr_keep: StderrKeep = "head",
) -> Captured:
    """Bound the run of *proc* (as :func:`start` returned it, both outputs
    piped) to *seconds*, reading at most *stdout_limit* bytes of its
    standard output and keeping *stderr_limit* bytes of its standard
    error: the first ones, or with *stderr_keep* ``tail`` the last ones.

    The process group (the process tree on Windows) is killed when the
    time passes, when the output passes its cap, and when the caller is
    interrupted (any :class:`BaseException` while it runs, which is then
    re-raised). The time covers the read, the wait for its exit and the
    drain of its standard error (a helper holding it open is killed with
    the group). With *kill_group_after*, what it left running in its
    process group after its own exit is killed too (POSIX only: on Windows
    an exited process no longer anchors its tree). After a kill its exit
    is waited for at most :data:`REFUSED_KILL_WAIT_SECONDS`.

    Raises:
        NotStopped: It was killed and is still running: left as it is.
        OSError: A read or a kill failed: the program had started.
    """
    out = _Head(stdout_limit)
    errors = _Sink(stderr_limit, stderr_keep)
    readers = (
        threading.Thread(target=_quietly, args=(out.read, proc.stdout), daemon=True),
        threading.Thread(
            target=_quietly, args=(errors.drain, proc.stderr), daemon=True
        ),
    )
    deadline = monotonic() + seconds
    try:
        for reader in readers:
            reader.start()
        ended = _await_end(proc, out, readers, deadline, kill_group_after)
        if ended:
            status: int | None = proc.wait()  # its exit was seen
        else:
            over = out.over  # read before the kill ends the other reads
            _settle_killed(proc, readers)
            status = proc.returncode if over else None
    except NotStopped:
        raise
    except BaseException:  # Ctrl-C must not leave the program running
        if proc.returncode is None:
            with contextlib.suppress(NotStopped):
                _settle_killed(proc, readers)
        raise
    finally:
        _release(proc, {"stdout": readers[0], "stderr": readers[1]})
    if not ended:
        return Captured(status, None, errors.data(), errors.dropped)
    return Captured(status, out.data(), errors.data(), errors.dropped)
