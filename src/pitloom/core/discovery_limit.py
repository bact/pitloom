# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The time limit on matching a project's file patterns (its file list, its
licence files): its value, in this one place, and what is said past it.

A caller gives another value for a block with :func:`file_list_limit`. The
steps of one run share the limit (:func:`one_run`): each asks for what is left
of it with :func:`spending`. Only the time of these steps counts, not that of a
download between them.

See also: :mod:`pitloom.core._discovery_run` (a listing in a process of its
own, killed at the limit), :mod:`pitloom.extract.project._license_files_check`
(the ``license-files`` patterns, in the same way),
:mod:`pitloom.core._models_wheel_guard` (the check within this process, for a
listing that has no process of its own).
"""

from __future__ import annotations

import logging
import math
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from time import monotonic
from typing import Any, Final, NamedTuple

from pitloom.core.internal_error import InternalError
from pitloom.logging_config import once_path, one_line
from pitloom.messages import emit
from pitloom.messages.file_discovery import (
    FILE_DISCOVERY_UNSAFE,
    FILE_DISCOVERY_UNUSABLE,
    NOT_READ_LINE,
    warn_discovery,
)
from pitloom.messages.files import Cap, warn_over_cap

__all__ = [
    "FILE_LIST_SECONDS",
    "NOT_READ",
    "STILL_RUNNING",
    "Allowed",
    "DiscoveryTimeoutError",
    "FileListNotReadError",
    "Run",
    "file_list_limit",
    "file_list_not_read",
    "file_list_seconds",
    "first_in_run",
    "kept_in_run",
    "one_run",
    "renew_run",
    "say_no_limit",
    "say_over_limit",
    "spending",
    "spent",
    "time_allowed",
]

#: Seconds that matching a project's file patterns may take in one run.
#: Nothing in the project's own settings changes it. Measured for 200,000
#: files: 3 s (Flit, Hatchling), 10 s (PDM, setuptools), 101 s (Poetry; 19 s
#: for 50,000), the longest, which this covers.
FILE_LIST_SECONDS = 120.0

#: What the line of a listing past the limit says was done.
NOT_READ: Final = "file list not read"
#: What follows the outcome where the system refused to end the process.
STILL_RUNNING: Final = "; its process is still running"

_GIVEN: ContextVar[float | None] = ContextVar("pitloom_file_list_limit", default=None)


class FileListNotReadError(Exception):
    """A limit kept the file list from being read, or the process that read it
    ended, which a ``WARNING:`` already said; *pitloom_code* is that warning's
    code and *note* says why in the SBOM. No other list takes its place: the
    project's files are not known."""

    def __init__(self, note: str, *, pitloom_code: str) -> None:
        super().__init__(f"file list not read: {note}")
        self.note = note
        self.pitloom_code: str = pitloom_code


class DiscoveryTimeoutError(FileListNotReadError):
    """A file discovery took longer than its limit
    (:func:`spending`)."""

    def __init__(self, seconds: float, *, pitloom_code: str) -> None:
        super().__init__(_cap(seconds).note, pitloom_code=pitloom_code)
        self.args = (f"file discovery stopped after {seconds:g} seconds",)


# pylint: disable-next=too-few-public-methods
class Run:
    """One run: the seconds *left* of its limit, and what its steps *kept*
    for a later one. Calls that each are a run share one they are given
    (:func:`one_run`)."""

    def __init__(self) -> None:
        self.left: float = file_list_seconds()
        self.kept: dict[object, Any] = {}


_RUN: ContextVar[Run | None] = ContextVar("pitloom_file_list_run", default=None)


class Allowed(NamedTuple):
    """How long a step may take now, and the whole limit, which a line names."""

    seconds: float
    limit: float


@contextmanager
def file_list_limit(seconds: float) -> Iterator[None]:
    """Within the block, the limit is *seconds* (``math.inf``: none, a listing
    takes as long as it takes), for a run that starts in it and for a step out
    of a run; the previous limit returns on exit. It is per context.

    Raises:
        pitloom.core.internal_error.InternalError: *seconds* is not above 0.
    """
    if not seconds > 0:  # NaN too
        raise InternalError(f"no file-discovery limit of {seconds!r} seconds")
    token, run = _GIVEN.set(seconds), _RUN.set(None)
    try:
        yield
    finally:
        _RUN.reset(run)
        _GIVEN.reset(token)


@contextmanager
def one_run(shared: Run | None = None) -> Iterator[None]:
    """Within the block, all steps share one limit; within another such block,
    that one's. It is per context: a new thread has its own runs. *shared*: the
    run of calls before, for the same project, which the block continues."""
    if _RUN.get() is not None:
        yield
        return
    token = _RUN.set(shared or Run())
    try:
        yield
    finally:
        _RUN.reset(token)


def renew_run() -> None:
    """Give the next target of a run over several (the wheels of one
    ``embed-wheel``) the whole limit again, unless it was used up: what comes
    next reads the same project."""
    run = _RUN.get()
    if run is not None and run.left > 0:
        run.left = file_list_seconds()


def kept_in_run() -> dict[object, Any]:
    """What the steps of this run keep for one another; out of a run, nothing
    (a new, empty one)."""
    run = _RUN.get()
    return {} if run is None else run.kept


def first_in_run(*key: object) -> bool:
    """Whether this is the first call with *key* in this run, so that a line is
    said once however often the run reads what it is about, and again in the
    next run; out of a run, always."""
    kept, key = kept_in_run(), (first_in_run, *key)
    first = key not in kept
    kept[key] = True
    return first


def time_allowed() -> Allowed:
    """How long a step may take that starts now."""
    limit, run = file_list_seconds(), _RUN.get()
    return Allowed(limit if run is None else run.left, limit)


def spent(seconds: float) -> None:
    """Take the *seconds* of a step off what the run has left."""
    run = _RUN.get()
    if run is not None:
        run.left = max(0.0, run.left - seconds)


@contextmanager
def spending() -> Iterator[Allowed]:
    """The block is one step: how long it may take, and its time counted."""
    allowed, started = time_allowed(), monotonic()
    try:
        yield allowed
    finally:
        spent(monotonic() - started)


def file_list_seconds() -> float:
    """The limit in force: that of :func:`file_list_limit`, else
    :data:`FILE_LIST_SECONDS`."""
    given = _GIVEN.get()
    return FILE_LIST_SECONDS if given is None else given


def _cap(seconds: float) -> Cap:
    return Cap(math.ceil(seconds), "second", "file-discovery", "DIR")


def file_list_not_read(
    log: logging.Logger, project_dir: Path, why: str
) -> FileListNotReadError:
    """Say that the file list of *project_dir* was not read, and *why*, in
    words of Pitloom's own; the error to raise then."""
    warn_discovery(log, NOT_READ_LINE, dir=project_dir, error=why)
    return FileListNotReadError(why, pitloom_code=FILE_DISCOVERY_UNUSABLE.code)


def say_over_limit(
    log: logging.Logger, project_dir: Path, seconds: float, outcome: str = NOT_READ
) -> None:
    """The one ``over-cap`` ``WARNING:`` that the listing of *project_dir* was
    stopped after *seconds*, and the *outcome*."""
    warn_over_cap(log, _cap(seconds), str(project_dir), outcome)


def say_no_limit(project_dir: Path, why: Exception) -> None:
    """The one ``WARNING:`` per process and project that no time limit holds
    for *project_dir*, and *why*: there is no process to stop."""
    emit(
        # One logger for every caller: "once" is per logger.
        logging.getLogger(__name__),
        FILE_DISCOVERY_UNSAFE,
        logging.WARNING,
        once=f"no-limit:{once_path(project_dir)}",
        dir=project_dir,
        error=one_line(why),
    )
