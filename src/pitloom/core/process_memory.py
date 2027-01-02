# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The memory of a process of Pitloom's own, and a limit on it.

On Linux and macOS the process that waits for it asks the system how much it
holds (:func:`held_bytes`) and ends it past the limit. What counts is memory in
use, not address space: a library that starts a thread for each processor
reserves far more than it uses.

On Windows the process limits itself (:func:`limit_own_memory`) with a job
object: a virtual environment's ``python.exe`` starts the interpreter as a
process of its own, which the waiting one does not know. Past the limit an
allocation fails there.

Elsewhere, or where the system refuses, there is no limit.

See also: :mod:`pitloom.core.own_process` (the limit) and
:mod:`pitloom.core.process_kill` (the job that ends a program).
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from typing import Any, Final

from pitloom.core.internal_error import reraise_internal

__all__ = ["held_bytes", "limit_own_memory"]

#: ``RUSAGE_INFO_V0`` of ``proc_pid_rusage`` (macOS).
_RUSAGE_INFO_V0: Final = 0
#: ``JobObjectExtendedLimitInformation``, and the flag of its memory limit for
#: each process.
_EXTENDED_LIMITS: Final = 9
_PROCESS_MEMORY_FLAG: Final = 0x100


# pylint: disable-next=too-few-public-methods
class RusageInfo(ctypes.Structure):
    """``struct rusage_info_v0`` of macOS."""

    _fields_ = [
        ("uuid", ctypes.c_uint8 * 16),
        ("user_time", ctypes.c_uint64),
        ("system_time", ctypes.c_uint64),
        ("package_idle_wakeups", ctypes.c_uint64),
        ("interrupt_wakeups", ctypes.c_uint64),
        ("page_ins", ctypes.c_uint64),
        ("wired_size", ctypes.c_uint64),
        ("resident_size", ctypes.c_uint64),
        ("physical_footprint", ctypes.c_uint64),
        ("start_time", ctypes.c_uint64),
        ("exit_time", ctypes.c_uint64),
    ]


# pylint: disable-next=too-few-public-methods
class ExtendedLimits(ctypes.Structure):
    """``JOBOBJECT_EXTENDED_LIMIT_INFORMATION`` of Windows, its two inner
    structures written out."""

    _fields_ = [
        ("process_time", ctypes.c_int64),
        ("job_time", ctypes.c_int64),
        ("flags", ctypes.c_uint32),
        ("minimum_working_set", ctypes.c_size_t),
        ("maximum_working_set", ctypes.c_size_t),
        ("active_processes", ctypes.c_uint32),
        ("affinity", ctypes.c_size_t),
        ("priority_class", ctypes.c_uint32),
        ("scheduling_class", ctypes.c_uint32),
        ("io_counters", ctypes.c_uint64 * 6),
        ("process_memory", ctypes.c_size_t),
        ("job_memory", ctypes.c_size_t),
        ("peak_process_memory", ctypes.c_size_t),
        ("peak_job_memory", ctypes.c_size_t),
    ]


def held_bytes(pid: int) -> int | None:
    """The bytes of memory that process *pid* holds, what the system swapped
    out or compressed included; ``None`` where the system does not say."""
    system: str = sys.platform  # a type checker knows one system alone
    if system.startswith("linux"):
        return _held_on_linux(pid)
    if system == "darwin":
        return _held_on_macos(pid, ctypes.CDLL(None))
    return None


def _held_on_linux(pid: int) -> int | None:
    try:
        with open(f"/proc/{pid}/status", "rb") as status:
            # "VmRSS:  1234 kB"; a process that has ended has neither line.
            return 1024 * sum(
                int(line.split()[1])
                for line in status
                if line.startswith((b"VmRSS:", b"VmSwap:"))
            )
    except (OSError, ValueError, IndexError) as exc:
        reraise_internal(exc)
        return None


def _held_on_macos(pid: int, library: Any) -> int | None:
    info = RusageInfo()
    try:
        failed = library.proc_pid_rusage(pid, _RUSAGE_INFO_V0, ctypes.byref(info))
    except AttributeError:
        return None
    return None if failed else int(info.physical_footprint)


def limit_own_memory(limit: int) -> bool:
    """Windows: make each allocation of this process past *limit* bytes fail;
    whether the system took the limit. Elsewhere nothing."""
    if sys.platform == "win32":  # pragma: no cover -- coverage runs on Linux
        return _limit_on_windows(limit, ctypes.WinDLL("kernel32"))
    return False


def _limit_on_windows(limit: int, library: Any) -> bool:
    handle = wintypes.HANDLE
    library.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    library.CreateJobObjectW.restype = handle
    library.GetCurrentProcess.argtypes = []
    library.GetCurrentProcess.restype = handle
    library.SetInformationJobObject.argtypes = [
        handle,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
    ]
    library.AssignProcessToJobObject.argtypes = [handle, handle]
    job = library.CreateJobObjectW(None, None)
    if not job:
        return False
    limits = ExtendedLimits(flags=_PROCESS_MEMORY_FLAG, process_memory=limit)
    # The handle stays open: the job is this process's to its end.
    return bool(
        library.SetInformationJobObject(
            job, _EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits)
        )
        and library.AssignProcessToJobObject(job, library.GetCurrentProcess())
    )
