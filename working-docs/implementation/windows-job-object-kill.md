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
  job object, with `JOB_OBJECT_LIMIT_BREAKAWAY_OK` set; every process it
  starts joins the job unless it asks to leave
  (`CREATE_BREAKAWAY_FROM_JOB`).
- `kill_tree` on Windows runs `taskkill /F /T` first, then ends the job
  (`TerminateJobObject`, exit status 1 as `Popen.kill` gives), and calls
  `Popen.kill` only where there is no job or the system refused to end it.
  The tree walk finds by parent id a child started before the assignment
  (a launcher: a venv's `python.exe`, Git for Windows' `cmd\git.exe`, a
  distlib or uv console-script launcher starts the real program within
  milliseconds); the job reaches a process started while the kill runs and
  one whose parent has exited, which the walk misses.
- `close_job(proc)` closes the job's handle once (a dict keyed by the
  `Popen`, under a lock, so a timer thread's kill never uses a handle
  being closed).
- `bounded_run.start` contains (and stops the program if that raises:
  Ctrl-C); `bounded_run.stop` ends the job, then closes it. After the
  program's own exit, the bounded run ends its job (`end_job`), as POSIX
  kills its group. The Git runner holds `contained(proc)` beside its
  `Popen` block; an interrupt inside `contain` kills git and closes the
  job before it is raised, since the block that would is never entered.
  Git's path kills nothing after a clean exit, on POSIX either.
- Where the job cannot be made, opened or assigned, the kill is the old
  one. Nothing is logged: no instruction is deviated from.

## Decisions

- **ctypes only**, an own `ctypes.WinDLL("kernel32")` with `argtypes` and
  `restype` set (`bind_kernel32`; an untyped handle is cut to 32 bits), so
  the types reach no other module's calls through `ctypes.windll`. A
  `Kernel32` protocol types it; tests stand in a spec'd mock. The loader runs
  under `sys.platform == "win32"`, which mypy and pyright understand on every
  platform; elsewhere `kernel32` is `None`.
- **`JobBasicLimits`** is `JOBOBJECT_BASIC_LIMIT_INFORMATION` with each
  field at its Windows width on every platform (`c_int64`, `c_uint32`,
  `c_size_t`; not `wintypes.DWORD`, which is `c_ulong`, 64 bits on Linux):
  64 bytes on 64-bit Windows, 48 on 32-bit, offsets checked by a test.
- **The process is opened by id** (`OpenProcess` with `PROCESS_SET_QUOTA |
  PROCESS_TERMINATE`), not through `Popen._handle` (private, no structural
  guarantee). The id cannot name another process yet: `Popen` holds a handle
  of it until it is reaped.
- **Tree walk, then job.** Job alone (the first version) let a launcher's
  child started before the assignment escape. Walk alone misses orphans and
  late starts. Both cost one `taskkill` run per kill, as before.
- **Not suspended.** `CREATE_SUSPENDED` would close the window between
  `CreateProcess` and the assignment, but resuming needs the first thread's
  handle, which `Popen` closes; `NtResumeProcess` is undocumented, and
  enumerating threads (Toolhelp) adds calls and failure paths. A process
  started in that window and orphaned by the kill is in neither the tree
  nor the job: said in the module docstring.
- **Breakaway allowed** (`JOB_OBJECT_LIMIT_BREAKAWAY_OK`, via
  `SetInformationJobObject` with `JobObjectBasicLimitInformation`): a
  child asking for `CREATE_BREAKAWAY_FROM_JOB` starts, as it would with no
  job of Pitloom's, and leaves the job (the tree walk still finds it while
  its parent runs). A limit the system will not set keeps the job, which
  then refuses such a start. *Alternative*: no breakaway, all contained,
  at the cost of refusing a start that worked before. Not
  `SILENT_BREAKAWAY_OK`: a child that does not ask stays in the job.
- **Nesting** (Windows 8 and later; Python 3.10 needs 8.1). Two cases:
  - A job around Pitloom (a CI runner's, or the launcher Pitloom itself
    was started through): Pitloom's job is nested in it, so the assignment
    works.
  - A job made inside Pitloom's (the kit is a console-script launcher that
    puts the real kit in a job of its own, with silent breakaway): the
    launcher's job is nested in Pitloom's. A process leaving the launcher's
    job by silent breakaway moves up the chain until a job that does not
    permit breakaway (Microsoft's "Nested Jobs" page). Pitloom's permits
    only breakaway asked for, so we read it as stopping such a process;
    the page does not say how the two kinds combine, and no test runs a
    launcher on Windows. Either way the tree walk finds it while its
    parent (the launched kit) runs.
- **No `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`.** Closing the handle kills
  nothing: `stop` leaves a program whose kill was refused running on purpose
  (`test_a_kit_that_cannot_be_killed_is_left_and_the_run_goes_on`), and a
  helper git leaves after a clean exit lives on, as on POSIX. The cost: a
  Pitloom that dies abruptly leaves the tree running, as before.

## Tests

- `tests/core/test_process_kill_job.py`: each branch on every OS against a
  stand-in `kernel32` (success with tree then job, failed create, open and
  assign, a limit not set, a refused end, interrupts in `contained`, the
  bindings, the structure layout, `stop` ending before closing, the end of
  the job after the program's exit), the callers' contain and close, and on
  Windows only the real job ending an orphaned grandchild, which
  `taskkill /T` misses.
- On Windows now too: `test_what_a_program_leaves_running_is_killed`
  (`tests/core/test_bounded_run.py`) and
  `test_a_kit_that_exits_leaving_its_output_held_still_gives_its_report`.
- `test_a_kit_that_cannot_be_killed_is_left_and_the_run_goes_on` keeps its
  Windows allowance (the refused kill leaves the kit running in the
  directory); its cleanup keeps each job open until its own kill, which
  then goes through the job.
