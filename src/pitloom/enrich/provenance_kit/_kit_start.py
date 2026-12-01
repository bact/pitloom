# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Start the Model Provenance Kit's executable: once when the scan is set up
(:func:`probe_kit`: started and stopped at once, before any model is read,
so a kit the system will not start stops the run whether or not a model is
scanned), and for each run (:func:`kit_process`). A start the system
refuses is ``provenance-scan-unusable/start``, at either.

Each start is stopped on every way out, an interrupt (Ctrl-C) included:
the process tree killed unless its exit was collected, its pipes closed
and its exit reaped (:func:`stop`), before its private temporary
directory is removed.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (the runs) and
:mod:`pitloom.core.bounded_run` (the start, the kill).
"""

from __future__ import annotations

import contextlib
import subprocess  # nosec B404
from collections.abc import Generator, Mapping
from pathlib import Path
from typing import Final, NamedTuple

from pitloom.core.bounded_run import kill_tree, start
from pitloom.core.temp_dirs import KILLED_TREE_PATIENCE_SECONDS, temp_dir
from pitloom.enrich.provenance_kit._kit_env import kit_environment
from pitloom.messages import KIT_FRAME
from pitloom.messages.provenance_kit import kit_not_started

__all__ = [
    "PROBE_ARGUMENT",
    "RunDirs",
    "kit_process",
    "probe_kit",
    "run_dirs",
    "stop",
]

#: The argument of the start probe: the kit's help, which changes nothing
#: if it gets as far as running (the kit has no ``--version``).
PROBE_ARGUMENT: Final = "--help"


#: Seconds a start whose kill failed is waited for before it is left
#: running, its pipes closed: a kill the system refuses cannot hang the run.
FAILED_KILL_WAIT_SECONDS: Final = 2.0


def stop(proc: subprocess.Popen[bytes]) -> None:
    """Stop *proc*: its tree killed unless its exit is collected (its id
    then still names it), then its pipes closed and its exit reaped. A kill
    that fails is no error here: it would hide what the caller raises; the
    exit is then waited for at most :data:`FAILED_KILL_WAIT_SECONDS`, and a
    process still running is left as it is, its pipes closed."""
    if proc.returncode is None:
        try:
            kill_tree(proc)
        except OSError:
            try:
                proc.wait(FAILED_KILL_WAIT_SECONDS)
            except subprocess.TimeoutExpired:
                _close_pipes(proc)
                return
    with proc:  # closes the pipes and waits for the exit
        pass


def _close_pipes(proc: subprocess.Popen[bytes]) -> None:
    """Close each pipe of *proc*, each failure passed over."""
    for pipe in (proc.stdin, proc.stdout, proc.stderr):
        if pipe is not None:
            with contextlib.suppress(OSError):
                pipe.close()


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
    *discard_output* as it takes it), and stopped (:func:`stop`) when the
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
    with run_dirs() as dirs:
        env = kit_environment(str(dirs.temp), offline=True)
        with kit_process(argv, env=env, cwd=str(dirs.work), discard_output=True):
            pass
