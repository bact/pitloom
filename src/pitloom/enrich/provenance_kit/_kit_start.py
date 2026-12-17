# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Start the Model Provenance Kit's executable: once when the scan is set up
(:func:`probe_kit`: started and stopped at once, before any model is read,
so a kit the system will not start stops the run whether or not a model is
scanned), and for each run (:func:`kit_process`). A start the system
refuses is ``provenance-scan-unusable/start``, at either.

Each start is stopped on every way out, an interrupt (Ctrl-C) included
(:func:`pitloom.core.bounded_run.stop`: the process tree killed unless its
exit was collected, its exit waited for a bounded time and reaped, its
pipes closed), before its private temporary directory is removed, which
waits a bounded time too.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (the runs) and
:mod:`pitloom.core.bounded_run` (the start, the kill).
"""

from __future__ import annotations

import contextlib
import subprocess  # nosec B404
from collections.abc import Callable, Generator, Mapping
from pathlib import Path
from typing import Final, NamedTuple

from pitloom.core.bounded_run import start, stop
from pitloom.core.build_signals import GuardedActivity, TerminationGuard
from pitloom.core.temp_dirs import KILLED_TREE_PATIENCE_SECONDS, temp_dir
from pitloom.enrich.provenance_kit._kit_env import kit_environment
from pitloom.messages import KIT_FRAME
from pitloom.messages.provenance_kit import kit_not_started

__all__ = [
    "KIT_ACTIVITY",
    "PROBE_ARGUMENT",
    "RunDirs",
    "held_run",
    "kit_process",
    "probe_kit",
    "run_dirs",
]

#: The argument of the start probe: the kit's help, which changes nothing
#: if it gets as far as running (the kit has no ``--version``).
PROBE_ARGUMENT: Final = "--help"


@contextlib.contextmanager
def kit_process(
    argv: list[str],
    *,
    env: Mapping[str, str],
    cwd: str,
    discard_output: bool = False,
) -> Generator[subprocess.Popen[bytes], None, None]:
    """*argv* (its first item the kit's executable) started in *env* and
    *cwd*, no standard input (:func:`pitloom.core.bounded_run.start`;
    *discard_output* as it takes it), and stopped
    (:func:`pitloom.core.bounded_run.stop`) when the
    block ends, however it ends. The block is entered as soon as the start
    returns: only an interrupt landing in the few bytecodes in between
    leaves it running.

    Raises:
        pitloom.messages.CodedRuntimeError: The system would not start it
            (``provenance-scan-unusable/start``); nothing runs.
    """
    try:
        proc = start(
            argv,
            env=env,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            discard_output=discard_output,
        )
    except OSError as exc:
        raise kit_not_started(argv[0], exc) from exc
    try:
        yield proc
    finally:
        stop(proc)


class RunDirs(NamedTuple):
    """The private directories of one start of the kit: its working
    directory (empty), its cache and its temporary files."""

    work: Path
    cache: Path
    temp: Path


@contextlib.contextmanager
def run_dirs() -> Generator[RunDirs, None, None]:
    """The directories of one start, private (``0o700``), in a temporary
    directory removed when the block ends (also after a kill)."""
    with temp_dir(
        "pitloom-kit-", frame=KIT_FRAME, patience=KILLED_TREE_PATIENCE_SECONDS
    ) as root:
        dirs = RunDirs(root / "work", root / "cache", root / "tmp")
        for path in dirs:
            path.mkdir(mode=0o700)
        yield dirs


#: A run of the kit, as the line of a termination signal names it.
KIT_ACTIVITY: Final = GuardedActivity(KIT_FRAME, "the provenance scan")


@contextlib.contextmanager
def held_run() -> Generator[tuple[RunDirs, Callable[[], None]], None, None]:
    """The directories of one start (:func:`run_dirs`) and the watch of its
    wait, with a termination signal (SIGTERM, SIGHUP, Ctrl-Break) held
    while the block runs
    (:meth:`pitloom.core.build_signals.TerminationGuard.hold`): the watch
    raises the signal recorded, so the wait that calls it kills the kit's
    process group; the block's own way out then removes the directories,
    and Pitloom ends by that signal as the hold is left. Where the guard
    takes no signal (another thread than the main one, a handler of the
    host application's, ``nohup``), the block runs as without it."""
    with TerminationGuard() as guard, guard.hold(KIT_ACTIVITY), run_dirs() as dirs:
        yield dirs, guard.raise_if_pending


def probe_kit(argv: list[str]) -> None:
    """Start *argv* (the kit's executable, then :data:`PROBE_ARGUMENT`) as
    a run is started (:func:`kit_process`: the kit's environment, an empty
    working directory of a private temporary directory, no standard input,
    its outputs discarded) and stop it at once: the start is the proof, so
    it is not waited for. Nothing is left: the process, its pipes, the
    directory. Its environment is an offline run's whatever the run's
    setting (no Hub token, no Hub access): it only proves the start.

    Raises:
        pitloom.messages.CodedRuntimeError: The system would not start it
            (``provenance-scan-unusable/start``).
    """
    with held_run() as (dirs, _watch):
        env = kit_environment(str(dirs.temp), offline=True)
        with kit_process(argv, env=env, cwd=str(dirs.work), discard_output=True):
            pass
