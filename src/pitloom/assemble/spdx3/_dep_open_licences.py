# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How many dependencies of a run have a licence declared and none concluded: counted
in one line, with ``-v`` after a line that names each.

See also: :mod:`pitloom.assemble.spdx3.deps_license` (which tells of each) and
:mod:`pitloom.messages._dependency_licences` (the line).
"""

from __future__ import annotations

import contextlib
import logging
from collections.abc import Iterator
from contextvars import ContextVar
from typing import Final, NamedTuple

from packaging.utils import canonicalize_name

from pitloom.assemble.spdx3._deps_authors_file import one_authors_run
from pitloom.core import claim as cm
from pitloom.extract._license_classify import is_proprietary
from pitloom.extract._license_root import RootLicences
from pitloom.logging_config import details_wanted
from pitloom.messages import say_summary
from pitloom.messages.licence_conflicts import OPEN_LICENCE_OF, OPEN_LICENCES

__all__ = ["note_open_licence", "one_run"]

log = logging.getLogger(__name__)

#: Why nothing is concluded of sources that differ.
_IN_CONFLICT: Final = (cm.NO_CONCLUSION_DIFFERS, cm.NO_CONCLUSION_RELATION_UNKNOWN)


class _Open(NamedTuple):
    """A package left open: its name, and whether its sources differ."""

    name: str
    in_conflict: bool


#: Each package of the run whose licence is left open, by its normalised name and
#: version; ``None``: no run.
_open: ContextVar[dict[tuple[str, str], _Open] | None] = ContextVar(
    "_open", default=None
)


@contextlib.contextmanager
def _one_count() -> Iterator[None]:
    """Count the packages of the documents built in the block, on this thread, and say
    the number at its end, with ``-v`` the name of each before it, unless it fails. A
    block inside another is part of it."""
    if _open.get() is not None:
        yield
        return
    counted: dict[tuple[str, str], _Open] = {}
    token = _open.set(counted)
    try:
        yield
    finally:
        _open.reset(token)
    if counted:
        line = OPEN_LICENCES.library if details_wanted() else OPEN_LICENCES
        if details_wanted():
            for _, one in sorted(counted.items()):
                say_summary(log, OPEN_LICENCE_OF, package=one.name)
        number = (len(counted), sum(one.in_conflict for one in counted.values()))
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


def note_open_licence(
    name: str, version: str | None, licences: RootLicences, *, has_file: bool
) -> None:
    """Count the package *name* *version* when *licences*, what its last source asked
    gives, declare one and conclude none; a later source's answer stands for an earlier
    one's. Not one that only states ``Proprietary`` and, unless it *has_file*, holds
    no licence file: there is nothing to look up."""
    counted = _open.get()
    if counted is None:
        return
    key = (canonicalize_name(name), version or "")
    counted.pop(key, None)
    if not licences.declared or licences.concluded is not None:
        return
    if has_file or not all(is_proprietary(one.value) for one in licences.declared):
        counted[key] = _Open(name, _is_conflict(licences))
