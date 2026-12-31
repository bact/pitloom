# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A program run by :func:`pitloom.core.timed_run.run_timed` is not waited
for past the limit, whoever holds its output."""

from __future__ import annotations

import io
import os
import subprocess
import sys
import textwrap
import time
from typing import Any

import pytest

from pitloom.core import timed_run
from pitloom.core._bounded_read import Sink
from pitloom.core.timed_run import run_timed

pytestmark = pytest.mark.platform


def _python(code: str) -> list[str]:
    return [sys.executable, "-c", textwrap.dedent(code)]


def _leaves_a_child(then: str) -> list[str]:
    """A program whose child holds its output, outside its process group."""
    return _python(
        f"""
        import subprocess, sys, time
        subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(20)"],
            start_new_session=True,
        )
        print("said", flush=True)
        {then}
        """
    )


def test_the_outputs_the_input_and_the_status() -> None:
    echo = "import sys; sys.stdout.write(sys.stdin.read()); sys.exit(3)"
    done = run_timed(_python(echo), env=os.environ, given=b"in", check=False)
    assert (done.returncode, done.stdout, done.stderr) == (3, b"in", b"")
    with pytest.raises(subprocess.CalledProcessError) as raised:
        run_timed(_python(echo), env=os.environ)
    assert raised.value.returncode == 3
    # With no input given, there is none to wait for.
    assert run_timed(_python(echo), env=os.environ, check=False).stdout == b""


def test_a_program_that_cannot_start_is_an_os_error(tmp_path: Any) -> None:
    with pytest.raises(OSError):
        run_timed([str(tmp_path / "none")], env=os.environ)


def test_a_program_past_the_limit_is_killed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(timed_run, "LIMIT_SECONDS", 0.5)
    monkeypatch.setattr(timed_run, "_AFTER_SECONDS", 0.5)
    started = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        run_timed(_leaves_a_child("time.sleep(20)"), env=os.environ)
    assert time.monotonic() - started < 10


def test_what_a_program_leaves_behind_does_not_keep_the_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(timed_run, "_AFTER_SECONDS", 0.5)
    started = time.monotonic()
    done = run_timed(_leaves_a_child(""), env=os.environ)
    assert done.stdout.strip() == b"said"
    assert time.monotonic() - started < 10


def test_on_windows_the_tree_is_killed(monkeypatch: pytest.MonkeyPatch) -> None:
    killed: list[object] = []

    def kill(proc: subprocess.Popen[bytes]) -> None:
        killed.append(proc)
        proc.kill()

    monkeypatch.setattr(timed_run, "POSIX", False)
    monkeypatch.setattr(timed_run, "kill_tree", kill)
    monkeypatch.setattr(timed_run, "LIMIT_SECONDS", 0.2)
    with pytest.raises(subprocess.TimeoutExpired):
        run_timed(_python("import time; time.sleep(20)"), env=os.environ)
    assert len(killed) == 1


def test_a_closed_stream_ends_its_reader() -> None:
    stream = io.BytesIO()
    stream.close()
    sink = Sink(1)
    timed_run._read(sink, stream)  # pylint: disable=protected-access
    assert sink.data() == b""


def test_the_cap_names_the_limit() -> None:
    assert timed_run.time_cap("x").reason == "larger than the 120-second x cap"
