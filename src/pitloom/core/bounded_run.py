# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Run another program with a time limit and bounded output, and stop it
whatever happens: the spawn, read and kill path of the Model Provenance
Kit (``--provenance-scan``).

:func:`start` starts an argv list (never a shell) in its own process group
(POSIX: its own session, so a kill reaches what it started; Windows: a job
object of its own, :func:`pitloom.core.process_kill.contain`).
:func:`capture_started` reads its standard output up to a cap and drains
its standard error, keeping the first or the last bytes up to another cap,
each in a thread of its own, while the calling thread waits for its exit
with a deadline: it kills the whole group when the wall-clock limit
passes, when the output passes its cap, or when the caller is interrupted
(Ctrl-C, or what the caller's *watch* raises: a termination signal a
:class:`~pitloom.core.build_signals.TerminationGuard` holds). Once the
program has exited, what it left running in its group (Windows: its job)
is killed and its outputs are read to their end within
:data:`AFTER_EXIT_SECONDS`: a helper that keeps a pipe open costs that long
at most, and what the program wrote is kept. Every wait is bounded. A
kill the system refuses (or a process that outlives its kill) is waited
for at most
:data:`REFUSED_KILL_WAIT_SECONDS`, then reported (:class:`NotStopped`):
the process is left as it is, and a pipe a reader thread still holds is
left to that thread, never closed under it (a close would wait for the
read). :func:`stop` ends a started program on every way out the same way.

The calling thread alone kills and reaps, in that order, so no kill is
sent to an id that may name another process: the exit is seen without
reaping where ``os.waitid`` can.

Not covered: a descendant that leaves the process group (``setsid``; on
Windows, a process outside the job, started before the program was put
in it) and keeps a pipe open keeps that pipe's reader thread waiting until
it exits; the run itself still ends, :data:`AFTER_EXIT_SECONDS` after the
program's own exit at the latest.

See also: :mod:`pitloom.core.process_kill` (the kill),
:mod:`pitloom.core._bounded_read` (what is kept of an output) and
:mod:`pitloom.enrich.provenance_kit._runner` (the kit).
"""

from __future__ import annotations

import contextlib
import os
import subprocess  # nosec B404
import threading
from collections.abc import Callable, Mapping
from time import monotonic, sleep
from typing import IO, Any, Final, NamedTuple

from pitloom.core._bounded_read import Head, Sink, StderrKeep
from pitloom.core.internal_error import reraise_internal
from pitloom.core.process_kill import (
    POSIX,
    close_job,
    contain,
    end_job,
    kill_group,
    kill_tree,
)

__all__ = [
    "AFTER_EXIT_SECONDS",
    "POSIX",
    "REFUSED_KILL_WAIT_SECONDS",
    "Captured",
    "NotStopped",
    "StderrKeep",
    "capture_started",
    "start",
    "stop",
]

#: Seconds a program may take to be gone once it was killed, and its
#: reader threads to reach the end of its outputs, before it is given up
#: (:class:`NotStopped`): a kill the system refuses cannot hang the run.
REFUSED_KILL_WAIT_SECONDS = 5.0

#: Seconds the outputs of a program that has exited may take to reach
#: their end (what it left in its group or job is killed first): a helper
#: outside them that holds a pipe open is waited for no longer.
AFTER_EXIT_SECONDS = 5.0

#: The first and the longest wait between two looks at whether a program
#: has exited, in seconds; each wait is twice the one before.
_FIRST_POLL_SECONDS: Final = 0.001
_MAX_POLL_SECONDS: Final = 0.05

#: ``os.waitid`` where the platform has it (Linux; macOS from Python 3.13),
#: else ``None``: imported here so a test can take it away from this module
#: alone.
waitid: Callable[..., Any] | None = getattr(os, "waitid", None)


class NotStopped(OSError):
    """A program that was killed and is still running
    :data:`REFUSED_KILL_WAIT_SECONDS` later: the system refused the kill.
    It is left as it is."""


class Captured(NamedTuple):
    """What a program run under :func:`capture_started` did.

    Attributes:
        status: Its exit status; ``None`` when it was killed for time.
        stdout: Its standard output; ``None`` when it wrote more than the
            cap (it was then killed), or was killed for time. Of a program
            that exited and left its output held open: what was read
            :data:`AFTER_EXIT_SECONDS` after its exit.
        stderr: The first (or, kept as ``tail``, the last) bytes of its
            standard error, up to the cap.
        stderr_dropped: How many bytes of its standard error were past the
            cap (read and dropped: after the first ones kept, or before
            the last ones).
        held_open: Whether, :data:`AFTER_EXIT_SECONDS` after its own exit,
            an output was still held open: by a process it started outside
            its process group (on Windows, its job, or any process it
            started where it has no job), which may still be running.
    """

    status: int | None
    stdout: bytes | None
    stderr: bytes
    stderr_dropped: int = 0
    held_open: bool = False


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
    closed (one left to a reader thread is that thread's) and its job's
    handle (Windows) closed. A kill that fails is no error here (it would
    hide what the caller raises): a process still running after the wait
    is left as it is, in its job."""
    if proc.returncode is None:
        with contextlib.suppress(OSError):
            kill_tree(proc)
        if _exit_seen(proc, monotonic() + REFUSED_KILL_WAIT_SECONDS):
            proc.wait()
    close_job(proc)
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
    process group (POSIX) or job (Windows), both outputs piped, *stdin*
    passed on (``subprocess.DEVNULL`` for none; the default inherits the
    caller's).
    Hand it to :func:`capture_started` at once, and to :func:`stop` on the
    way out: until then nothing bounds or kills it. With *discard_output*,
    both outputs go to ``subprocess.DEVNULL`` instead: a start that only
    proves the system starts it, which the caller stops at once.

    Raises:
        OSError: The system did not start it (not found, no permission, a
            format it does not run); nothing runs.
    """
    output = subprocess.DEVNULL if discard_output else subprocess.PIPE
    # An argv list, no shell; stop() ends it, not a with block.
    # pylint: disable-next=consider-using-with
    proc = subprocess.Popen(  # nosec B603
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
    try:
        contain(proc)  # Windows: its job, the group's stand-in
    except BaseException:  # Ctrl-C must not leave the program running
        stop(proc)
        raise
    return proc


def _await_end(
    proc: subprocess.Popen[bytes],
    out: Head,
    readers: tuple[threading.Thread, threading.Thread],
    deadline: float,
    watch: Callable[[], None] | None,
) -> bool:
    """Wait until *deadline* for *proc* to exit by itself, its standard
    output within the cap, calling *watch* at each look (what it raises
    ends the wait); then kill what it left running in its group (POSIX)
    or job (Windows) and give *readers* :data:`AFTER_EXIT_SECONDS` to reach
    the end of its outputs. Whether it exited so; ``False`` leaves it to
    be killed."""
    wait = _FIRST_POLL_SECONDS
    while not _has_exited(proc):
        if watch is not None:
            watch()
        left = deadline - monotonic()
        if left <= 0 or out.over:
            return False
        sleep(min(wait, left))
        wait = min(wait * 2, _MAX_POLL_SECONDS)
    if POSIX:
        kill_group(proc.pid)
    else:
        end_job(proc)
    # Not the deadline: the program met it; a pipe held open past its exit
    # is waited for this long, and what was read is kept.
    grace = monotonic() + AFTER_EXIT_SECONDS
    for reader in readers:
        _joined(reader, grace)
    return not out.over


# pylint: disable-next=too-many-arguments
def capture_started(
    proc: subprocess.Popen[bytes],
    seconds: float,
    *,
    stdout_limit: int,
    stderr_limit: int,
    stderr_keep: StderrKeep = "head",
    stderr_to: Callable[[IO[bytes]], None] | None = None,
    watch: Callable[[], None] | None = None,
) -> Captured:
    """Bound the run of *proc* (as :func:`start` returned it, both outputs
    piped) to *seconds*, reading at most *stdout_limit* bytes of its
    standard output and keeping *stderr_limit* bytes of its standard
    error: the first ones, or with *stderr_keep* ``tail`` the last ones; or
    none, as *stderr_to* reads it to its end instead, in the reader thread.

    The process group (on Windows its process tree, then its job) is
    killed when the time passes before its exit, when the output passes
    its cap, and when the caller is interrupted (any
    :class:`BaseException` while it runs, one *watch* raises among them,
    which is then re-raised). *watch* is called at each look at whether it
    has exited, every 50 ms at least. What it left running in its process
    group (Windows: its job) after its own exit is killed too, and its
    outputs are then read for :data:`AFTER_EXIT_SECONDS` at most. After a
    kill its exit is waited for at most :data:`REFUSED_KILL_WAIT_SECONDS`.

    Raises:
        NotStopped: It was killed and is still running: left as it is.
        OSError: A read or a kill failed: the program had started.
    """
    out = Head(stdout_limit)
    errors = Sink(stderr_limit, stderr_keep)
    readers = (
        threading.Thread(target=_quietly, args=(out.read, proc.stdout), daemon=True),
        threading.Thread(
            target=_quietly,
            args=(stderr_to or errors.drain, proc.stderr),
            daemon=True,
        ),
    )
    deadline = monotonic() + seconds
    try:
        for reader in readers:
            reader.start()
        ended = _await_end(proc, out, readers, deadline, watch)
        held_open = ended and any(reader.is_alive() for reader in readers)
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
    return Captured(status, out.data(), errors.data(), errors.dropped, held_open)
