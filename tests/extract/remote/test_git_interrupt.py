# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""An interrupted run closes the command's pipe only after the thread that
reads its messages is done with it.

See also: test_git_hardening.py (an interrupt kills what git started).
"""

from __future__ import annotations

import sys
import threading
import time
from typing import IO, NoReturn

import pytest

from pitloom.extract.remote import _git_run
from pitloom.extract.remote._git_run import _capture

pytestmark = pytest.mark.platform


def test_ctrl_c_waits_for_the_reader_of_the_messages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The pipe is not closed under the thread that reads it."""
    reading = threading.Event()
    done = threading.Event()
    closed: list[bool] = []

    def slow_drain(stream: IO[bytes], _keep: list[bytes]) -> None:
        """Reach the end of *stream*, then see whether it gets closed."""
        reading.set()
        stream.read()
        deadline = time.monotonic() + 0.5
        while not stream.closed and time.monotonic() < deadline:
            time.sleep(0.01)
        closed.append(stream.closed)
        done.set()

    def interrupted(*_args: object) -> NoReturn:
        """Where the Ctrl-C lands: once the reader is running."""
        assert reading.wait(30)
        raise KeyboardInterrupt

    monkeypatch.setattr(_git_run, "_drain", slow_drain)
    monkeypatch.setattr(_git_run, "_size_watch", interrupted)
    with pytest.raises(KeyboardInterrupt):
        _capture([sys.executable, "-c", "import time; time.sleep(37)"], 60)
    assert done.wait(30)
    assert closed == [False]
