# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Kill a program Pitloom started and what that program started: the one
kill of the Model Provenance Kit's runs and of ``git``'s.

POSIX: the program leads a process group of its own (it was started in
its own session), killed as one with SIGKILL. A group whose processes are
gone is no error: Linux answers ``ESRCH``, macOS ``EPERM`` for the group
of a process that has exited and is not yet reaped. Windows has no process
group to kill: ``taskkill /F /T`` ends the process tree (found only below
``%SystemRoot%\\System32``), then the process itself.

The kill of an ``--allow-build`` build is another, on purpose
(:mod:`pitloom.core._models_wheel_build_kill`: SIGTERM and a grace period
first, then a wait for the group to be gone, reported).

See also: :mod:`pitloom.core.bounded_run` and
:mod:`pitloom.extract.remote._git_run` (the callers).
"""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess  # nosec B404
from collections.abc import Callable
from subprocess import run as run_command  # nosec B404
from typing import Final

__all__ = [
    "POSIX",
    "TASKKILL_SECONDS",
    "kill_group",
    "kill_tree",
    "taskkill_path",
]

#: Whether a program runs in its own process group, killed as one;
#: elsewhere (Windows) ``taskkill`` ends the process tree.
POSIX: Final = os.name == "posix"

#: Where Windows is when ``SystemRoot`` does not say.
_DEFAULT_SYSTEM_ROOT: Final = "C:\\Windows"

#: Seconds ``taskkill`` may take to end a process tree.
TASKKILL_SECONDS: Final = 10.0

#: ``os.killpg`` (POSIX), under this module's own name so a test can
#: replace it for this module alone.
killpg: Callable[[int, int], None] | None = getattr(os, "killpg", None)


def taskkill_path() -> str | None:
    """The path of Windows' ``taskkill``, ``%SystemRoot%\\System32\\taskkill.exe``
    (``C:\\Windows`` when ``SystemRoot`` is unset or blank), or ``None`` when
    there is no such file. Never a lookup: Windows' own, and
    ``shutil.which`` there, try the current folder first, where the project
    being read may hold a ``taskkill.exe`` of its own."""
    root = os.environ.get("SystemRoot", "").strip() or _DEFAULT_SYSTEM_ROOT
    candidate = os.path.join(root, "System32", "taskkill.exe")
    return candidate if os.path.isfile(candidate) else None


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
        # A non-zero exit means the process is already gone. An argv list, no
        # shell.
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            run_command(  # nosec B603
                [taskkill, "/F", "/T", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=TASKKILL_SECONDS,
            )
    proc.kill()
