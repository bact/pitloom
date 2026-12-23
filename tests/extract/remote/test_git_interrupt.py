# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""An interrupted run leaves the command's pipe to the thread that reads it,
and a command that closes its output is still timed and killed.

See also: test_git_hardening.py (an interrupt kills what git started).
"""

from __future__ import annotations

import io
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
from typing import IO, NoReturn

import pytest

from pitloom.extract.remote import _git_run
from pitloom.extract.remote._git_run import _capture, _drain

pytestmark = pytest.mark.platform

#: A command that closes its output and its messages, then runs on.
_CLOSES_AND_RUNS_ON = [
    sys.executable,
    "-c",
    "import os, time; os.close(1); os.close(2); time.sleep(120)",
]


def test_ctrl_c_leaves_the_pipe_to_the_thread_that_reads_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The run ends while the reader still holds the pipe, and does not
    close it."""
    reading = threading.Event()
    returned = threading.Event()
    done = threading.Event()
    closed: list[bool] = []

    def held_drain(stream: IO[bytes], _keep: list[bytes]) -> None:
        """Hold *stream* until the run has ended."""
        with stream:
            reading.set()
            closed.append(not returned.wait(60) or stream.closed)
        done.set()

    def interrupted(*_args: object) -> NoReturn:
        """Where the Ctrl-C lands: once the reader is running."""
        assert reading.wait(30)
        raise KeyboardInterrupt

    monkeypatch.setattr(_git_run, "_drain", held_drain)
    monkeypatch.setattr(_git_run, "_size_watch", interrupted)
    with pytest.raises(KeyboardInterrupt):
        _capture([sys.executable, "-c", "import time; time.sleep(120)"], 60)
    returned.set()
    assert done.wait(30)
    assert closed == [False]


def test_the_reader_closes_the_pipe_at_its_end() -> None:
    """The pipe left to the reader is not left open."""
    stream = io.BytesIO(b"fatal: no\n")
    keep: list[bytes] = []
    _drain(stream, keep)
    assert keep == [b"fatal: no\n"]
    assert stream.closed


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

    fake = SimpleNamespace(Popen=Interrupted, PIPE=subprocess.PIPE)
    monkeypatch.setattr(_git_run, "subprocess", fake)
    start = time.monotonic()
    with pytest.raises(KeyboardInterrupt):
        _capture(_CLOSES_AND_RUNS_ON, 100)
    assert time.monotonic() - start < 60
    assert started[0].returncode not in (None, 0)
