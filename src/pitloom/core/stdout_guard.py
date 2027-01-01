# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Keep the standard output for Pitloom's own data (an SBOM with ``-o -``)
while a build backend, or code of the project that it runs, may print to it.

It is for code that runs in this process, as one of Pitloom's own did not start
(:mod:`pitloom.core._own_process_child` does the same for its whole life). What
prints once the block has ended (a thread, an exit handler) is not kept off.

See also: :mod:`pitloom.core._discovery_run` and
:mod:`pitloom.extract.project.pdm` (who runs such code in this process).
"""

from __future__ import annotations

import os
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager, redirect_stdout
from typing import Final

from pitloom.core.internal_error import reraise_internal

__all__ = ["printing_to_stderr"]

_STDOUT: Final = 1
_STDERR: Final = 2
#: One block at a time: a second would take the first one's for the real one.
_LOCK: Final = threading.RLock()


def _flush() -> None:
    try:
        sys.stdout.flush()
    # None, closed, detached, without a flush, its reader gone, its disk full.
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)


def _is_open(descriptor: int) -> bool:
    try:
        os.fstat(descriptor)
    except OSError:
        return False
    return True


@contextmanager
def _descriptor_to_stderr() -> Iterator[None]:
    """The descriptor of the standard output, which each program started
    inherits, on that of the standard error, or on nothing without one."""
    if not _is_open(_STDOUT):
        yield
        return
    # Opened before the copy is made, which would else take the free place.
    nowhere = None if _is_open(_STDERR) else os.open(os.devnull, os.O_WRONLY)
    saved = os.dup(_STDOUT)
    try:
        os.dup2(_STDERR if nowhere is None else nowhere, _STDOUT)
        yield
    finally:
        os.dup2(saved, _STDOUT)
        os.close(saved)
        if nowhere is not None:
            os.close(nowhere)


@contextmanager
def printing_to_stderr() -> Iterator[None]:
    """Within the block, what this process and each program it starts write to
    the standard output goes to the standard error: process-wide, so another
    thread's too, whose own such block waits for this one's end."""
    with _LOCK:
        _flush()
        with _descriptor_to_stderr():
            try:
                with redirect_stdout(sys.stderr):
                    yield
            finally:
                # What a kept sys.stdout holds, before it is Pitloom's again.
                _flush()
