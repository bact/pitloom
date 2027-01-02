# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The memory a process of Pitloom's own may hold: on each system with the real
one, and each branch on every system with a stand-in.

See also: tests/core/test_own_process.py (the other ways it ends).
"""

from __future__ import annotations

import builtins
import ctypes
import io
import subprocess
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

import pytest

from pitloom.core import own_process, process_memory
from pitloom.core.own_process import ProcessEndedError, call_in_own_process
from pitloom.core.process_memory import held_bytes, limit_own_memory

# pylint: disable=protected-access

pytestmark = pytest.mark.platform

_ROOT = str(Path(__file__).resolve().parents[2])
_MIB = 1 << 20
_MEASURED = sys.platform.startswith("linux") or sys.platform == "darwin"


def holds(argument: Mapping[str, Any]) -> int:
    """Uses the memory asked for, then waits a little, so that it is seen."""
    held = b"x" * (argument["mib"] * _MIB)
    time.sleep(argument["seconds"])
    return len(held) // _MIB


def _hold(mib: int, *, seconds: float = 0.0, code: bool = False) -> Any:
    return call_in_own_process(
        "tests.core.test_process_memory:holds",
        {"mib": mib, "seconds": seconds},
        60.0,
        path=[_ROOT, *(entry for entry in sys.path if entry)],
        runs_project_code=code,
    )


def test_a_process_past_the_limit_is_ended(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(own_process, "MEMORY_BYTES", 256 * _MIB)
    assert _hold(8) == 8
    started = time.monotonic()
    with pytest.raises(ProcessEndedError) as raised:
        _hold(400, seconds=50.0)
    assert time.monotonic() - started < 40
    if _MEASURED:
        assert str(raised.value) == "its process held more than 0.25 GiB of memory"


def test_the_projects_code_has_no_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(own_process, "MEMORY_BYTES", 256 * _MIB)
    assert _hold(400, seconds=0.5, code=True) == 400


def test_the_limit_is_2_gib() -> None:
    assert own_process.MEMORY_BYTES == 2 * 1024**3


@pytest.mark.parametrize(
    ("held", "ended"), [(None, False), (10, False), (11, True)], ids=str
)
def test_what_is_held_is_looked_at_after_a_signal(
    held: int | None, ended: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    order = mock.Mock()
    order.held.return_value = held
    monkeypatch.setattr(own_process, "held_bytes", order.held)
    for signalled in (None, order.signalled):
        order.reset_mock()
        look = own_process._watch(7, 10, signalled)
        assert look is not None
        if ended:
            with pytest.raises(ProcessEndedError):
                look()
        else:
            look()
        before = [] if signalled is None else [mock.call.signalled()]
        assert order.mock_calls == [*before, mock.call.held(7)]
    assert own_process._watch(7, None, order.signalled) is order.signalled


@pytest.mark.skipif(not _MEASURED, reason="Windows limits the process itself")
def test_what_a_process_holds() -> None:
    # A new process each: one that ran for long has freed memory to use again.
    held = []
    for mib in (0, 64):
        code = f"more = b'x' * ({mib} << 20); print(flush=True); input()"
        with subprocess.Popen(
            [sys.executable, "-I", "-c", code],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        ) as process:
            assert process.stdout is not None
            process.stdout.readline()
            held.append(held_bytes(process.pid))
            process.communicate(b"\n")
    assert held[0] is not None and held[1] is not None
    assert 0 < held[0] and 48 * _MIB < held[1] - held[0] < 80 * _MIB


@pytest.mark.parametrize(
    ("status", "held"),
    [
        (b"Name:\tx: y\nVmRSS:\t  12 kB\nVmSwap:\t   3 kB\n", 15 * 1024),
        (b"Name:\tx\nVmRSS:\t  12 kB\n", 12 * 1024),
        (b"Name:\tx\nState:\tZ (zombie)\n", 0),
        (b"VmRSS:\n", None),
        (b"VmRSS:\tmany kB\n", None),
        (None, None),
    ],
    ids=["swapped", "resident", "ended", "empty", "no-number", "no-file"],
)
def test_linux(
    status: bytes | None, held: int | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    def opened(name: str, _mode: str) -> io.BytesIO:
        assert name == "/proc/7/status"
        if status is None:
            raise FileNotFoundError(name)
        return io.BytesIO(status)

    monkeypatch.setattr(process_memory, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(process_memory, "open", opened, raising=False)
    assert builtins.open is not opened
    assert held_bytes(7) == held


@pytest.mark.parametrize(
    ("failed", "held"), [(0, 5), (-1, None), (None, None)], ids=["told", "not", "none"]
)
def test_macos(
    failed: int | None, held: int | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    def usage(pid: int, flavour: int, info: Any) -> int:
        assert (pid, flavour) == (7, 0) and failed is not None
        info._obj.physical_footprint = 5
        return failed

    library = SimpleNamespace(**({} if failed is None else {"proc_pid_rusage": usage}))
    monkeypatch.setattr(process_memory, "sys", SimpleNamespace(platform="darwin"))
    monkeypatch.setattr(ctypes, "CDLL", lambda _name: library)
    assert held_bytes(7) == held
    # As <sys/resource.h> lays it out.
    assert ctypes.sizeof(process_memory.RusageInfo) == 96
    assert process_memory.RusageInfo.physical_footprint.offset == 72


@pytest.mark.parametrize(
    ("job", "told", "assigned", "limited"),
    [(9, 1, 1, True), (None, 1, 1, False), (9, 0, 1, False), (9, 1, 0, False)],
    ids=["limited", "no-job", "not-told", "not-assigned"],
)
def test_windows(job: int | None, told: int, assigned: int, limited: bool) -> None:
    library = mock.Mock()
    library.CreateJobObjectW.return_value = job
    library.GetCurrentProcess.return_value = 4
    library.AssignProcessToJobObject.return_value = assigned

    def tell(to: int, kind: int, info: Any, size: int) -> int:
        limits = info._obj
        assert (to, kind, size) == (9, 9, ctypes.sizeof(limits))
        assert (limits.flags, limits.process_memory) == (0x100, 77)
        return told

    library.SetInformationJobObject.side_effect = tell
    assert process_memory._limit_on_windows(77, library) is limited
    if job and told:
        library.AssignProcessToJobObject.assert_called_once_with(9, 4)
    else:
        library.AssignProcessToJobObject.assert_not_called()
    if ctypes.sizeof(ctypes.c_void_p) == 8:  # as <winnt.h> lays it out
        assert ctypes.sizeof(process_memory.ExtendedLimits) == 144
        assert process_memory.ExtendedLimits.process_memory.offset == 112


def test_a_system_that_says_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(process_memory, "sys", SimpleNamespace(platform="sunos5"))
    assert held_bytes(7) is None
    assert limit_own_memory(1) is False
