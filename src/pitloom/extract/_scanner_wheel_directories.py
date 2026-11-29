# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The model directories of a built wheel (:func:`wheel_directories`): the
directories of its members that a marker member confirms, each with its
members, found in one pass over the member list; and a bounded read of one
member (:func:`member_bytes`), charged to the wheel's scan budget as every
read of a wheel scan is: once it is spent, no member is read. No member is
copied out.

See also: :mod:`pitloom.extract.scanner_wheel` (the producer) and
:mod:`pitloom.extract._model_directory` (the one directory rule).
"""

from __future__ import annotations

import functools
import zipfile
from collections.abc import Callable
from typing import Protocol

from pitloom.core.wheel_dist_info import MEMBER_READ_ERRORS
from pitloom.extract._model_directory import (
    DirectoryCandidate,
    directory_paths,
    is_package_root,
    members_by_directory,
    recognise_said,
)
from pitloom.extract._model_directory_walk import ListedFile
from pitloom.extract._model_evidence import listed_beside
from pitloom.extract.ai_model.directory_formats import Marker
from pitloom.extract.ai_model.limits import ScanBudgetExceeded

__all__ = ["ReadBudget", "member_bytes", "wheel_directories"]

#: A member: its install-location name and its archive entry.
_Member = tuple[str, zipfile.ZipInfo]


class ReadBudget(Protocol):
    """A wheel scan's budget of bytes copied and read
    (``pitloom.extract.scanner_wheel``'s): whether it is spent, and the
    charge of bytes read, which says once when it is spent."""

    @property
    def exhausted(self) -> bool:
        """Whether the budget is spent: nothing more is read."""
        raise NotImplementedError  # pragma: no cover

    def spend(self, size: int) -> None:
        """Charge *size* bytes read.

        Raises:
            pitloom.extract.ai_model.limits.ScanBudgetExceeded: The budget
                is spent (said once).
        """
        raise NotImplementedError  # pragma: no cover


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def member_bytes(
    zf: zipfile.ZipFile,
    by_name: dict[str, zipfile.ZipInfo],
    name: str,
    limit: int,
    budget: ReadBudget | None = None,
) -> bytes | None:
    """At most *limit* bytes of the member *name*, ``None`` when there is
    none, it is a directory or it cannot be read, or the *budget* is spent;
    the bytes read are charged to *budget* (what was read is still used when
    they spend it)."""
    info = by_name.get(name)
    if info is None or info.is_dir():
        return None
    if budget is not None and budget.exhausted:
        return None
    try:
        with zf.open(info) as fh:
            data = fh.read(limit)
    except MEMBER_READ_ERRORS:
        return None
    if budget is not None:
        try:
            budget.spend(len(data))
        except ScanBudgetExceeded:
            pass  # said once; the next read is refused
    return data


def _member_reader(
    zf: zipfile.ZipFile,
    by_name: dict[str, zipfile.ZipInfo],
    prefix: str,
    budget: ReadBudget | None,
) -> Callable[[str], bytes | None]:
    """At most a marker's bytes of the member *name* directly under the
    directory *prefix*, ``None`` when there is none, it cannot be read or
    *budget* is spent."""

    def read(name: str) -> bytes | None:
        return member_bytes(
            zf, by_name, f"{prefix}/{name}", Marker(name, True).limit, budget
        )

    return read


def _marker_of(read: Callable[[str], bytes | None], marker: Marker) -> bytes | None:
    """*read* of the marker *marker*, by its name."""
    return read(marker.name)


def _raw_directory(prefix: str, name: str, info: zipfile.ZipInfo) -> str:
    """The raw archive spelling of the directory *prefix*, from its member
    *name* (raw ``info.orig_filename``), else *prefix*."""
    tail = name[len(prefix) + 1 :]
    raw = info.orig_filename
    return raw[: len(raw) - len(tail) - 1] if raw.endswith("/" + tail) else prefix


def wheel_directories(
    zf: zipfile.ZipFile, members: list[_Member], budget: ReadBudget | None = None
) -> list[DirectoryCandidate]:
    """The directories of the wheel's *members* that are models, each
    confirmed by its marker member (:mod:`pitloom.extract._model_directory`),
    read charged to *budget*; its files are its members, gathered in one
    pass (:func:`~pitloom.extract._model_directory.members_by_directory`),
    measured on the wheel's own file elements."""
    by_name = dict(members)
    names = sorted(by_name)
    listed = frozenset(names)
    found: list[DirectoryCandidate] = []
    under = members_by_directory(names, directory_paths(names))
    for prefix, paths in sorted(under.items()):
        shown = _raw_directory(prefix, paths[0], by_name[paths[0]])
        read = _member_reader(zf, by_name, prefix, budget)
        fmt = recognise_said(prefix, functools.partial(_marker_of, read), shown)
        if fmt is None:
            continue
        rows = [ListedFile(path[len(prefix) + 1 :]) for path in paths]
        direct = {row.name for row in rows if "/" not in row.name}
        found.append(
            DirectoryCandidate(
                distribution_path=prefix,
                physical_path=shown,
                model_format=fmt,
                files=functools.partial(list, rows),
                package_root=is_package_root(direct),
                sibling=listed_beside(listed, prefix),
                marker=read,
            )
        )
    return found
