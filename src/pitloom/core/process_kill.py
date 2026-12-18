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
group: a program is put in a job object of its own as soon as it is started
(:func:`contain`), which every process it starts joins. The kill first ends
the process tree as it is at that instant with ``taskkill /F /T`` (found
only below ``%SystemRoot%\\System32``), which finds by parent id a child
started before the program was in its job (a launcher, such as a venv's
``python.exe`` or Git for Windows' ``git.exe``, starts the real program at
once), then ends the job (``TerminateJobObject``), which reaches what was
started while the kill ran and what the tree no longer leads to (a process
whose parent has exited). Where there is no job, or the system refused to
end it, the process itself is ended instead.

Not covered on Windows: a process the program starts before
:func:`contain` returns (between ``CreateProcess`` and the assignment, a
few calls) and that has left the tree by the kill is in neither. A program
started suspended would close that gap, but resuming it needs its first
thread's handle, which :class:`subprocess.Popen` closes. The job allows
breakaway asked for, as a process outside any job of Pitloom's could: a
process started with ``CREATE_BREAKAWAY_FROM_JOB`` leaves it (the tree
walk still finds it while its parent runs); without that flag, a process
stays in it. Windows 8 and later nest jobs: this job is nested in one
around Pitloom (a CI runner's, or that of the launcher Pitloom was started
through), and a job the program makes (a console-script launcher's, when
the kit is one) is nested in this one; a process leaving that inner job
by its silent breakaway moves up to the first job that does not permit
breakaway: presumably this one, which permits only breakaway asked for
(Microsoft's documentation does not say how the two kinds combine).
Closing the job's handle (:func:`close_job`) kills nothing: what a refused
kill left running stays running, as on POSIX.

The kill of an ``--allow-build`` build is another, on purpose
(:mod:`pitloom.core._models_wheel_build_kill`: SIGTERM and a grace period
first, then a wait for the group to be gone, reported).

See also: :mod:`pitloom.core.bounded_run` and
:mod:`pitloom.extract.remote._git_run` (the callers).
"""

from __future__ import annotations

import contextlib
import ctypes
import os
import signal
import subprocess  # nosec B404
import sys
import threading
from collections.abc import Callable, Generator
from ctypes import wintypes
from subprocess import run as run_command  # nosec B404
from typing import Any, Final, Protocol, cast

__all__ = [
    "POSIX",
    "TASKKILL_SECONDS",
    "Kernel32",
    "JobBasicLimits",
    "close_job",
    "contain",
    "contained",
    "end_job",
    "kill_group",
    "kill_tree",
    "taskkill_path",
]

#: Whether a program runs in its own process group, killed as one;
#: elsewhere (Windows) in a job object, or ``taskkill`` ends its tree.
POSIX: Final = os.name == "posix"

#: Where Windows is when ``SystemRoot`` does not say.
_DEFAULT_SYSTEM_ROOT: Final = "C:\\Windows"

#: Seconds ``taskkill`` may take to end a process tree.
TASKKILL_SECONDS: Final = 10.0

#: ``os.killpg`` (POSIX), under this module's own name so a test can
#: replace it for this module alone.
killpg: Callable[[int, int], None] | None = getattr(os, "killpg", None)

#: The rights on a process its assignment to a job needs.
_PROCESS_SET_QUOTA: Final = 0x0100
_PROCESS_TERMINATE: Final = 0x0001

#: The exit status of a process its job's kill ends, as
#: :meth:`subprocess.Popen.kill` gives on Windows.
_KILLED_STATUS: Final = 1

#: ``JobObjectBasicLimitInformation``, the class of
#: :class:`JobBasicLimits` for ``SetInformationJobObject``.
_JOB_BASIC_LIMITS: Final = 2
#: ``JOB_OBJECT_LIMIT_BREAKAWAY_OK``: a process in the job may start one
#: outside it, when it asks (``CREATE_BREAKAWAY_FROM_JOB``).
_JOB_BREAKAWAY_OK: Final = 0x0800


class JobBasicLimits(ctypes.Structure):
    """``JOBOBJECT_BASIC_LIMIT_INFORMATION`` (``winnt.h``), each field at
    its Windows width on every platform: ``LARGE_INTEGER`` 64 bits,
    ``DWORD`` 32 bits, ``SIZE_T`` and ``ULONG_PTR`` a pointer's width (64
    bytes in all on 64-bit Windows, 48 on 32-bit)."""

    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


# pylint: disable=invalid-name
class Kernel32(Protocol):
    """The ``kernel32`` functions the job of a program needs, as
    :func:`bind_kernel32` declares them: a handle is an ``int``, ``None``
    when the call failed; a ``BOOL`` is zero when it failed. A new job is
    nameless, its handle not inherited; a process is opened by id with
    the rights asked; a job's end gives each of its processes the exit
    status asked."""

    def CreateJobObjectW(self, attributes: None, name: None, /) -> int | None: ...

    def OpenProcess(self, access: int, inherit: bool, pid: int, /) -> int | None: ...

    def AssignProcessToJobObject(self, job: int, process: int, /) -> int: ...

    def SetInformationJobObject(
        self, job: int, info_class: int, info: Any, size: int, /
    ) -> int: ...

    def TerminateJobObject(self, job: int, status: int, /) -> int: ...

    def CloseHandle(self, handle: int, /) -> int: ...


# pylint: enable=invalid-name


def bind_kernel32(library: Any) -> Kernel32:
    """*library* (``kernel32``, as :class:`ctypes.WinDLL` loads it) with
    the argument and result types of the :class:`Kernel32` functions set:
    without them, ctypes would cut a 64-bit handle to an ``int``."""
    handle = wintypes.HANDLE
    signatures: dict[str, tuple[list[Any], Any]] = {
        "CreateJobObjectW": ([wintypes.LPVOID, wintypes.LPCWSTR], handle),
        "OpenProcess": ([wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], handle),
        "AssignProcessToJobObject": ([handle, handle], wintypes.BOOL),
        "SetInformationJobObject": (
            [handle, ctypes.c_int, ctypes.POINTER(JobBasicLimits), wintypes.DWORD],
            wintypes.BOOL,
        ),
        "TerminateJobObject": ([handle, wintypes.UINT], wintypes.BOOL),
        "CloseHandle": ([handle], wintypes.BOOL),
    }
    for name, (argtypes, restype) in signatures.items():
        function = getattr(library, name)
        function.argtypes = argtypes
        function.restype = restype
    return cast(Kernel32, library)


#: ``kernel32`` on Windows, ``None`` elsewhere: a test sets a stand-in. A
#: loader of its own, not ``ctypes.windll``'s: the types set here reach no
#: other module's calls.
kernel32: Kernel32 | None = None
if sys.platform == "win32":  # pragma: no cover -- coverage runs on Linux
    kernel32 = bind_kernel32(ctypes.WinDLL("kernel32"))

#: The job of each program :func:`contain` put in one, until
#: :func:`close_job`; the lock keeps a kill from another thread (a timer)
#: off a handle being closed.
_jobs: dict[subprocess.Popen[bytes], int] = {}
_jobs_lock = threading.Lock()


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


def contain(proc: subprocess.Popen[bytes]) -> None:
    """Windows: put *proc*, just started, in a job object of its own, which
    :func:`kill_tree` ends and :func:`close_job` lets go of. Elsewhere, or
    where the system makes no job or refuses the assignment, nothing:
    :func:`kill_tree` then ends the process tree with ``taskkill``.

    *proc* is opened by its id: :class:`subprocess.Popen` holds a handle of
    the process, so the id names no other process yet.
    """
    api = kernel32
    if POSIX or api is None:
        return
    job = api.CreateJobObjectW(None, None)
    if not job:
        return
    assigned = False
    try:
        _allow_breakaway(api, job)
        process = api.OpenProcess(
            _PROCESS_SET_QUOTA | _PROCESS_TERMINATE, False, proc.pid
        )
        if process:
            try:
                assigned = bool(api.AssignProcessToJobObject(job, process))
            finally:
                api.CloseHandle(process)
    finally:
        if assigned:
            with _jobs_lock:
                _jobs[proc] = job
        else:
            api.CloseHandle(job)


def _allow_breakaway(api: Kernel32, job: int) -> None:
    """Let a process in *job* start one outside it when it asks
    (``CREATE_BREAKAWAY_FROM_JOB``), as it could with no job of Pitloom's.
    A limit the system will not set is no reason to drop the job: the job
    then refuses such a start."""
    limits = JobBasicLimits(LimitFlags=_JOB_BREAKAWAY_OK)
    api.SetInformationJobObject(
        job, _JOB_BASIC_LIMITS, ctypes.pointer(limits), ctypes.sizeof(limits)
    )


def close_job(proc: subprocess.Popen[bytes]) -> None:
    """Close the handle of *proc*'s job (:func:`contain`), once; a second
    call, or one for a program with no job, does nothing. The processes
    still in the job run on: the job ends with the last of them."""
    with _jobs_lock:
        job = _jobs.pop(proc, None)
    if job is not None and kernel32 is not None:
        kernel32.CloseHandle(job)


@contextlib.contextmanager
def contained(proc: subprocess.Popen[bytes]) -> Generator[None, None, None]:
    """*proc* in a job of its own (:func:`contain`) while the block runs,
    its handle closed (:func:`close_job`) when the block ends. An interrupt
    (Ctrl-C) while it is put in the job kills it before it is raised: the
    block, which would, is not entered."""
    try:
        contain(proc)
    except BaseException:
        with contextlib.suppress(OSError):  # what is raised says more
            kill_tree(proc)
        close_job(proc)
        raise
    try:
        yield
    finally:
        close_job(proc)


def end_job(proc: subprocess.Popen[bytes]) -> bool:
    """End every process in *proc*'s job (:func:`contain`; Windows), as a
    kill of its process group does on POSIX; whether it has a job and the
    system ended it."""
    with _jobs_lock:
        job = _jobs.get(proc)
        if job is None or kernel32 is None:
            return False
        return bool(kernel32.TerminateJobObject(job, _KILLED_STATUS))


def kill_tree(proc: subprocess.Popen[bytes]) -> None:
    """Kill *proc* and what it started (a helper that holds the pipe
    open): its process group on POSIX; elsewhere its process tree, then
    its job (:func:`contain`), or the process itself where it has no job
    or the system refused to end it.

    Raises:
        OSError: Windows refused to end the process itself.
    """
    if POSIX:
        kill_group(proc.pid)
        return
    _kill_process_tree(proc)
    if not end_job(proc):
        proc.kill()


def _kill_process_tree(proc: subprocess.Popen[bytes]) -> None:
    """``taskkill /F /T`` of *proc*: what it leads by parent id, a child
    started before its job included. Before the process itself is ended:
    once it is gone, taskkill cannot find its children."""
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
