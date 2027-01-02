# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The directory a repository is fetched into (:func:`checkout_dir`), and the
git programs that write to it (:func:`noted`).

On the command line a termination signal (SIGTERM, SIGHUP, Ctrl-Break) stops
the git that runs and removes both that directory and git's own before it ends
Pitloom (:class:`~pitloom.core.build_signals.TerminationGuard`). The library
installs no handler: a process ended by a signal leaves the directory.

See also: :mod:`pitloom.extract.remote.git` and
:mod:`pitloom.extract.remote._git_run` (the callers).
"""

from __future__ import annotations

import contextlib
import subprocess  # nosec B404
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Final

from pitloom.core import temp_dirs
from pitloom.core.bounded_run import REFUSED_KILL_WAIT_SECONDS
from pitloom.core.build_signals import GIT_FETCH_ACTIVITY, TerminationGuard
from pitloom.core.process_kill import kill_tree
from pitloom.core.url_masking import CHECKOUT_DIR_PREFIX
from pitloom.messages import GIT_FRAME, SURFACE_CLI, current_surface

__all__ = ["checkout_dir", "noted", "stop_running"]

#: Each git that runs, and the directory it runs in.
_RUNNING: Final[dict[subprocess.Popen[bytes], str]] = {}


@contextmanager
def noted(proc: subprocess.Popen[bytes], cwd: str) -> Iterator[None]:
    """Within the block, :func:`stop_running` stops *proc*, which runs in
    *cwd*, a directory of its own."""
    _RUNNING[proc] = cwd
    try:
        yield
    finally:
        _RUNNING.pop(proc, None)


def stop_running() -> None:
    """Kill each git that runs, with what it started, and remove the directory
    it runs in when that is empty: the process that started it is ending."""
    for proc, cwd in list(_RUNNING.items()):
        kill_tree(proc)
        # The interrupted code may be in this wait too: bounded, for its lock.
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.wait(REFUSED_KILL_WAIT_SECONDS)
        with contextlib.suppress(OSError):
            Path(cwd).rmdir()


@contextmanager
def checkout_dir() -> Iterator[Path]:
    """A new directory to fetch a repository into, removed on exit."""
    if current_surface() != SURFACE_CLI:
        with temp_dirs.temp_dir(CHECKOUT_DIR_PREFIX, frame=GIT_FRAME) as path:
            yield path
        return
    with TerminationGuard() as termination:
        with termination.hold(GIT_FETCH_ACTIVITY):
            path, remove = temp_dirs.registered_temp_dir(
                termination, CHECKOUT_DIR_PREFIX, frame=GIT_FRAME
            )
            # Runs first: the newest one does.
            termination.add_cleanup(stop_running)
        try:
            yield path
        finally:
            remove()
