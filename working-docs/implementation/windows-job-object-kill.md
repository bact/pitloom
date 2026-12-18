---
Created: 2026-12-18
Last-Modified: 2026-12-18
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Windows: a started program's job object

See also: [model-claims-replay/slice-8.md](model-claims-replay/slice-8.md)
(open point 30, which this closes) and
[recurring-bug-patterns-platform-windows.md](recurring-bug-patterns-platform-windows.md).

## The problem

`kill_tree` (`core/process_kill.py`) ended a program's tree on Windows with
`taskkill /F /T`, which walks parent ids at that instant. A process started
while the kill ran, or one whose parent had exited (an orphan), was missed.
In CI the fake kit's `hang` scenario then kept the run's temporary directory
in use: one `temp-dir-unwritable` WARNING, the directory left. POSIX has no
such gap: the program leads its own process group, killed as one.

## What was built

- `contain(proc)`, right after `Popen` returns, puts the program in a new
  job object; every process it starts joins the job. `kill_tree` ends the
  job (`TerminateJobObject`, exit status 1 as `Popen.kill` gives), which
  reaches processes started after the kill began. `close_job(proc)` closes
  the job's handle once (a dict keyed by the `Popen`, under a lock, so a
  timer thread's kill never uses a handle being closed).
- `bounded_run.start` contains (and stops the program if that raises:
  Ctrl-C); `bounded_run.stop` closes. The Git runner holds
  `contained(proc)` beside its `Popen` block.
- Where the job cannot be made, opened or assigned, or the system refuses
  to end it, the kill falls back to `taskkill /F /T` and `Popen.kill`, as
  before. Nothing is logged: no instruction is deviated from, and the kill
  that follows is the old one.

## Decisions

- **ctypes only**, an own `ctypes.WinDLL("kernel32")` with `argtypes` and
  `restype` set (`bind_kernel32`; an untyped handle is cut to 32 bits), so
  the types reach no other module's calls through `ctypes.windll`. A
  `Kernel32` protocol types it; tests stand in a spec'd mock. The loader runs
  under `sys.platform == "win32"`, which mypy and pyright understand on every
  platform; elsewhere `kernel32` is `None`.
- **The process is opened by id** (`OpenProcess` with `PROCESS_SET_QUOTA |
  PROCESS_TERMINATE`), not through `Popen._handle` (private, no structural
  guarantee). The id cannot name another process yet: `Popen` holds a handle
  of it until it is reaped.
- **Not suspended.** `CREATE_SUSPENDED` would close the window between
  `CreateProcess` and the assignment, but resuming needs the first thread's
  handle, which `Popen` closes; `NtResumeProcess` is undocumented, and
  enumerating threads (Toolhelp) adds calls and failure paths for a window
  of a few calls. A process started in that window is outside the job:
  said in the module docstring.
- **Nested jobs.** Windows 8 and later nest jobs (Python 3.10 needs 8.1), so
  the assignment works inside a CI runner's job or a console-script
  launcher's. The new job allows no breakaway: a child leaving a job nested
  in it stops at it (Microsoft's "Nested Jobs" page), and a
  `CREATE_BREAKAWAY_FROM_JOB` start from it is refused. Neither the kit nor
  Git asks for one.
- **No `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`.** Closing the handle kills
  nothing: `stop` leaves a program whose kill was refused running on purpose
  (`test_a_kit_that_cannot_be_killed_is_left_and_the_run_goes_on`), and a
  helper Git leaves after a clean exit lives on, as on POSIX. The cost: a
  Pitloom that dies abruptly leaves the tree running, as before.
- **Not done**: killing the job after the program's own exit, as POSIX kills
  the group (`_await_end`). On Windows what an exited program left running
  still holds a pipe at most `AFTER_EXIT_SECONDS` (`held_open`).

## Tests

- `tests/core/test_process_kill_job.py`: each branch on every OS against a
  stand-in `kernel32` (success, failed create, open and assign, a refused
  end, an interrupt in the assignment, the bindings), the callers' contain
  and close, and on Windows only the real job ending an orphaned grandchild,
  which `taskkill /T` misses.
- `test_a_kit_that_cannot_be_killed_is_left_and_the_run_goes_on` keeps its
  Windows allowance: the refused kill there leaves the kit running in the
  directory whatever kills it later.
