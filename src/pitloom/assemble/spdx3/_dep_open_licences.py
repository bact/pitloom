# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How many dependencies of a run have a licence declared and none concluded, and why:
counted in one line, as the lines that name each are mostly said with ``-v`` only.

See also: :mod:`pitloom.assemble.spdx3.deps_license` (which tells of each) and
:mod:`pitloom.messages._dependency_licences` (the line).
"""

from __future__ import annotations

import contextlib
import logging
from collections.abc import Iterator
from contextvars import ContextVar
from typing import Final

from packaging.utils import canonicalize_name

from pitloom.assemble.spdx3._deps_authors_file import one_authors_run
from pitloom.core import claim as cm
from pitloom.core.claim.outcome_names import REASON_OUTSIDE_PROJECT
from pitloom.extract._license_root import RootLicences
from pitloom.logging_config import details_wanted
from pitloom.messages import say_summary
from pitloom.messages.licence_conflicts import OPEN_LICENCES

__all__ = ["note_open_licence", "one_run"]

log = logging.getLogger(__name__)

#: The kinds of source that a licence file is.
_FILES: Final = (cm.KIND_PACKAGE_FILE, cm.KIND_POINTER)
#: Why nothing is concluded of sources that differ.
_IN_CONFLICT: Final = (cm.NO_CONCLUSION_DIFFERS, cm.NO_CONCLUSION_RELATION_UNKNOWN)

#: Each package of the run, by name and version, whose licence is left open, and
#: whether its sources differ; ``None``: no run.
_open: ContextVar[dict[tuple[str, str], bool] | None] = ContextVar(
    "_open", default=None
)


@contextlib.contextmanager
def _one_count() -> Iterator[None]:
    """Count the packages of the documents built in the block, on this thread, and say
    the number at its end, unless it fails. A block inside another is part of it."""
    if _open.get() is not None:
        yield
        return
    counted: dict[tuple[str, str], bool] = {}
    token = _open.set(counted)
    try:
        yield
    finally:
        _open.reset(token)
    if counted:
        line = OPEN_LICENCES.library if details_wanted() else OPEN_LICENCES
        number = (len(counted), sum(counted.values()))
        say_summary(log, line, dependencies_open=number)


@contextlib.contextmanager
def one_run() -> Iterator[None]:
    """Make the documents built in the block one run: for the hosts of authors files
    (:func:`~pitloom.assemble.spdx3._deps_authors_file.one_authors_run`), and for the
    count of the licences left open."""
    with one_authors_run(), _one_count():
        yield


def _is_conflict(licences: RootLicences) -> bool:
    record = licences.record
    return record is not None and record.no_conclusion in _IN_CONFLICT


def _has_file_why(licences: RootLicences) -> bool:
    """Whether a licence file, one that is not outside the package, is why."""
    return licences.is_open or any(
        one.source.kind in _FILES and one.reason != REASON_OUTSIDE_PROJECT
        for one in licences.outcomes
    )


def note_open_licence(
    name: str, version: str | None, licences: RootLicences, *, has_file: bool
) -> None:
    """Count the package *name* *version* when *licences*, what its last source asked
    gives, declare one and conclude none, as its sources differ or for a licence file
    (*has_file*: one was read); a later source's answer stands for an earlier one's."""
    counted = _open.get()
    if counted is None:
        return
    key = (canonicalize_name(name), version or "")
    counted.pop(key, None)
    if not licences.declared or licences.concluded is not None:
        return
    in_conflict = _is_conflict(licences)
    if in_conflict or has_file or _has_file_why(licences):
        counted[key] = in_conflict
