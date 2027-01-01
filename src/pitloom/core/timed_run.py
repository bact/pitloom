# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Run another program to its end within a time limit, as
:func:`subprocess.run` does, but never waited for past the limit, whoever
still holds its output. The limit is for a program that does not end: ordinary
work ends long before it.

The program stays in the caller's process group, as with
:func:`subprocess.run`: a Ctrl-C reaches it, and a caller's own group is
killed whole (:mod:`pitloom.core.own_process`). At the limit the program is
killed (Windows: its process tree). What it started and left behind may run
on, its output no longer read.

See also: :mod:`pitloom.core.bounded_run` (a program in a group of its own),
:mod:`pitloom.core.vcs_ask` and :mod:`pitloom.extract.env` (who calls).
"""

from __future__ import annotations

import contextlib
import math
import subprocess  # nosec B404
import sys
import tempfile
import threading
from collections.abc import Iterator, Mapping
from time import monotonic
from typing import IO, Final

from pitloom.core._bounded_read import Sink
from pitloom.core.internal_error import reraise_internal
from pitloom.core.process_kill import POSIX, kill_tree
from pitloom.messages.files import Cap

__all__ = ["LIMIT_SECONDS", "run_timed", "time_cap"]

#: Seconds one program asked about a repository or an environment may take.
LIMIT_SECONDS: float = 120.0

#: Seconds the outputs of a program that has exited may take to reach their
#: end, and one that was killed to be gone.
_AFTER_SECONDS: Final = 5.0


def time_cap(purpose: str) -> Cap:
    """:data:`LIMIT_SECONDS` as the ``over-cap`` lines name it."""
    return Cap(math.ceil(LIMIT_SECONDS), "second", purpose, "DIR")


@contextlib.contextmanager
def _input(given: bytes) -> Iterator[int]:
    """What a program reads *given* from: a file, which no reader can block."""
    if not given:
        yield subprocess.DEVNULL
        return
    with tempfile.TemporaryFile() as stream:
        stream.write(given)
        stream.seek(0)
        yield stream.fileno()


def _read(sink: Sink, stream: IO[bytes]) -> None:
    """Read *stream* to its end into *sink* and close it, in a thread."""
    try:
        with stream:
            sink.drain(stream)
    except (OSError, ValueError) as exc:
        reraise_internal(exc)


def _end(proc: subprocess.Popen[bytes]) -> None:
    """Kill *proc*, which shares the caller's process group, so not the
    group; wait a little for it to be gone."""
    with contextlib.suppress(OSError):
        if POSIX:
            proc.kill()
        else:  # its tree, so that a wrapper takes its program with it
            kill_tree(proc)
    with contextlib.suppress(subprocess.TimeoutExpired):
        proc.wait(_AFTER_SECONDS)


def run_timed(
    command: list[str],
    *,
    env: Mapping[str, str],
    cwd: str | None = None,
    given: bytes = b"",
    check: bool = True,
) -> subprocess.CompletedProcess[bytes]:
    """Run *command* in *env* and *cwd*, *given* that input, for at most
    :data:`LIMIT_SECONDS`.

    Raises:
        OSError: It cannot be started.
        subprocess.TimeoutExpired: It did not end in time, and was killed.
        subprocess.CalledProcessError: It failed, with *check*.
    """
    with _input(given) as stdin:
        # An argv list, run without a shell; ended below, not by a with block.
        # pylint: disable-next=consider-using-with
        proc = subprocess.Popen(  # nosec B603
            command,
            stdin=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=dict(env),
            cwd=cwd,
        )
        try:
            sinks = Sink(sys.maxsize), Sink(sys.maxsize)
            readers = [
                threading.Thread(target=_read, args=(sink, stream), daemon=True)
                for sink, stream in zip(sinks, (proc.stdout, proc.stderr), strict=True)
            ]
            for reader in readers:
                reader.start()
            status = proc.wait(LIMIT_SECONDS)
            # A program it left behind may hold a pipe open: not for long.
            until = monotonic() + _AFTER_SECONDS
            for reader in readers:
                reader.join(max(until - monotonic(), 0.0))
        except BaseException:  # the limit, or Ctrl-C
            _end(proc)
            raise
    out, err = (sink.data() for sink in sinks)
    ran = subprocess.CompletedProcess(command, status, out, err)
    if check:
        ran.check_returncode()
    return ran
