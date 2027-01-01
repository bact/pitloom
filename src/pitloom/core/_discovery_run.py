# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read a project's file list in a process of its own
(:mod:`pitloom.core.own_process`), killed when it passes the time limit
(:func:`pitloom.core.discovery_limit.spending`) or ends by itself: its files
are then not known, and no other list takes their place. Unless the project's
code may run, the import path there has no relative entry and, in a Git URL's
clone, none in the clone.

A listing within a build the user started (the Hatchling hook) has no process
of its own: that build's backend matches the same patterns itself, with no
limit, and the project's code that the listing runs belongs in its process.
Nor has one where the process does not start: a ``WARNING:`` says that no
limit holds.

See also: :mod:`pitloom.core._discovery_child` (what runs there),
:mod:`pitloom.core._models_wheel_dispatch` (who asks).
"""

from __future__ import annotations

import logging
import os
import sys
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path
from typing import Final, NamedTuple, cast

from pitloom.core._discovery_child import Asked, Listed
from pitloom.core._models_wheel_guard import import_path_without
from pitloom.core._models_wheel_types import (
    IncludedFile,
    failure_is_unsaid,
    mark_discovery_failed,
)
from pitloom.core._models_wheel_unlistable import note_listed, noted_listings
from pitloom.core._project_code import ProjectCode
from pitloom.core.discovery_limit import (
    NOT_READ,
    STILL_RUNNING,
    Allowed,
    DiscoveryTimeoutError,
    FileListNotReadError,
    file_list_not_read,
    file_list_seconds,
    say_no_limit,
    say_over_limit,
    spending,
)
from pitloom.core.own_process import (
    NotStartedError,
    ProcessEndedError,
    TooLongError,
    call_in_own_process,
)
from pitloom.core.stdout_guard import printing_to_stderr
from pitloom.core.unseen_payload import (
    UnseenPayload,
    collected_payload,
    note_not_listed,
)
from pitloom.messages.file_discovery import FILE_DISCOVERY_UNUSABLE
from pitloom.messages.files import (
    OVER_CAP,
    warn_file_unreadable,
    warn_payload_unreadable,
)

__all__ = ["Listing", "list_files", "note_not_read"]

log = logging.getLogger(__name__)

_FUNCTION: Final = "pitloom.core._discovery_child:list_asked"


class Listing(NamedTuple):
    """One listing of a project's files by one backend."""

    #: The key of the backend, that of its module.
    backend: str
    project_dir: Path
    code: ProjectCode
    #: The time limit of a build the user allowed, whose code runs here: the
    #: listing may take as long, which the run's own limit does not count.
    build_seconds: int | None = None
    build_dir: Path | None = None


def list_files(
    listing: Listing, in_process: Callable[[], list[IncludedFile] | None]
) -> list[IncludedFile] | None:
    """The files of *listing*, ``None`` when its backend gave up, with all
    that *in_process*, the same listing made in this process, would have said
    and recorded here.

    Raises:
        pitloom.core.discovery_limit.DiscoveryTimeoutError: The limit
            passed, which one ``over-cap`` ``WARNING:`` said.
        pitloom.core.discovery_limit.FileListNotReadError: It was not read
            for another reason, which a ``WARNING:`` said.
        pitloom.core.internal_error.InternalError: One was raised there.
    """
    if not needs_process(listing.code):
        return in_process()
    with _time_for(listing) as allowed:
        try:
            listed = call_in_own_process(
                _FUNCTION,
                _asked(listing),
                allowed.seconds,
                path=import_path_without(listing.project_dir, code=listing.code),
                stderr_as_is=listing.code.runs,
                # A build hook may list files it wrote to a temporary directory.
                own_temp=not listing.code.runs,
                public_api=listing.code.runs,
            )
        except NotStartedError as exc:
            not_started = exc
        except TooLongError as exc:
            outcome = NOT_READ if exc.stopped else NOT_READ + STILL_RUNNING
            say_over_limit(log, listing.project_dir, allowed.limit, outcome)
            raise DiscoveryTimeoutError(
                allowed.limit, pitloom_code=OVER_CAP.code
            ) from None
        except ProcessEndedError as exc:
            raise file_list_not_read(log, listing.project_dir, str(exc)) from None
        else:
            files = _taken(cast("Listed", listed))
            if listing.code.runs:
                _say_gone(files or [], set(cast("Listed", listed)["absent"]))
            return files
    # Out of the block: a check of the time in this process counts its own.
    say_no_limit(listing.project_dir, not_started)
    with printing_to_stderr():
        return in_process()


def _time_for(listing: Listing) -> AbstractContextManager[Allowed]:
    """How long *listing* may take: what the run has left, or the limit of the
    build whose code it runs where that is longer."""
    limit = file_list_seconds()
    if listing.build_seconds is None or listing.build_seconds <= limit:
        return spending()
    seconds = float(listing.build_seconds)
    return nullcontext(Allowed(seconds, seconds))


def _say_gone(files: list[IncludedFile], absent: set[str]) -> None:
    """Say, and record, each of *files* that is gone since the listing ended,
    so not one of the *absent* then: what the project's code removes as its
    process ends (a temporary directory of a build hook) was listed, and is
    read only afterwards."""
    unseen = collected_payload()
    for included in files:
        if included.path in absent or os.path.exists(included.path):
            continue
        # No errno: a plainly absent file is quiet, and this one was listed.
        gone = OSError(0, "removed when the process that listed it ended")
        shown = included.distribution_path
        if unseen is None:
            warn_file_unreadable(log, gone, file=shown, use="for file scanning")
        else:
            warn_payload_unreadable(log, gone, file=shown)
            unseen.files.add(shown)


def note_not_read(unseen: UnseenPayload | None, exc: Exception) -> None:
    """Record that the file list was not read, if *exc* says so
    (:func:`~pitloom.core.unseen_payload.note_not_listed`)."""
    if isinstance(exc, FileListNotReadError):
        note_not_listed(unseen, exc.note)


def needs_process(code: ProjectCode) -> bool:
    """Whether a listing with *code* has a process of its own: each but that
    of a build the user started (see the module docstring)."""
    return code is not ProjectCode.RUN_IN_BUILD


def _asked(listing: Listing) -> Asked:
    """What the process is asked."""
    build_dir = listing.build_dir
    return Asked(
        backend=listing.backend,
        project_dir=str(listing.project_dir),
        build_dir=None if build_dir is None else str(build_dir),
        code=listing.code.value,
        collects=collected_payload() is not None,
        says_failure=not failure_is_unsaid(),
        noted=noted_listings(),
    )


def _taken(listed: Listed) -> list[IncludedFile] | None:
    """The files *listed*, with what the listing left made known here.

    Raises:
        pitloom.core.discovery_limit.FileListNotReadError: It was not read.
    """
    sys.path += [entry for entry in listed["carried"] if entry not in sys.path]
    note_listed(listed["refused"])
    unseen = collected_payload()
    if unseen is not None:
        unseen.outside = unseen.outside or listed["outside"]
        excluded = listed["excluded"]
        if excluded is not None:
            unseen.excludes = frozenset(excluded).__contains__
    if listed["failed"]:
        mark_discovery_failed()
    if listed["not_read"] is not None:
        note, code = listed["not_read"]
        if code == OVER_CAP.code:
            raise FileListNotReadError(note, pitloom_code=OVER_CAP.code)
        raise FileListNotReadError(note, pitloom_code=FILE_DISCOVERY_UNUSABLE.code)
    files = listed["files"]
    if files is None:
        return None
    return [IncludedFile(path, distribution_path) for path, distribution_path in files]
