# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A call that must not wait on a FIFO with no writer, tested so that a
regression fails and never hangs: the call runs in a thread, and when it
is still running after a bound this helper opens the FIFO for writing,
which releases an ``open()`` that waits for a writer."""

from __future__ import annotations

import os
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Final, TypeVar

__all__ = ["CAN_FIFO", "call_beside_fifo"]

#: Whether this system makes FIFOs (POSIX).
CAN_FIFO: Final = hasattr(os, "mkfifo")

#: Seconds the call may take before it counts as waiting.
_BOUND_SECONDS: Final = 10.0

_T = TypeVar("_T")


def call_beside_fifo(fifo: Path, call: Callable[[], _T]) -> tuple[bool, list[_T]]:
    """Make *fifo* a FIFO and run *call*: whether it waited (still running
    after the bound, then released), and what it returned (empty when it
    raised or never returned)."""
    os.mkfifo(fifo)
    found: list[_T] = []
    runner = threading.Thread(target=lambda: found.append(call()), daemon=True)
    runner.start()
    runner.join(_BOUND_SECONDS)
    waited = runner.is_alive()
    if waited:
        with open(fifo, "wb"):  # the writer the open waits for
            pass
        runner.join(_BOUND_SECONDS)
    return waited, found
