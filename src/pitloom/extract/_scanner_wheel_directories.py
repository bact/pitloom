# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The model directories of a built wheel (:func:`wheel_directories`): the
directories of its members that a marker member confirms, each with its
members, found in one pass over the member list; and a bounded read of one
member (:func:`member_bytes`), charged to the wheel scan's budget of bytes
read beside its models (:class:`BesideBudget`): once it is spent, no
member is read. No member is copied out.

See also: :mod:`pitloom.extract.scanner_wheel` (the producer) and
:mod:`pitloom.extract._model_directory` (the one directory rule).
"""

from __future__ import annotations

import functools
import logging
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.wheel_dist_info import MEMBER_READ_ERRORS
from pitloom.extract._model_directory import (
    DirectoryCandidate,
    directory_paths,
    is_package_root,
    members_by_directory,
    recognise_said,
    recognised_inside,
)
from pitloom.extract._model_directory_walk import ListedFile
from pitloom.extract._model_evidence import listed_beside
from pitloom.extract._wheel_container import WheelContainer
from pitloom.extract.ai_model.directory_formats import Marker
from pitloom.extract.ai_model.limits import ScanBudgetExceeded
from pitloom.messages.files import Cap, warn_over_cap

__all__ = ["BesideBudget", "ReadBudget", "member_bytes", "wheel_directories"]

# The wheel scan's: its lines are the scan's.
log = logging.getLogger("pitloom.extract.scanner_wheel")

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


# pylint: disable-next=too-few-public-methods
class BesideBudget:
    """A wheel scan's budget of bytes read beside its models (a
    ``config.json``, a model directory's marker): its own count, so these
    reads leave the models' budget as it is."""

    def __init__(self, limit: int, wheel: str) -> None:
        self.cap = Cap(limit, "byte", "per-wheel model-marker budget")
        self.wheel = wheel
        self.spent = 0
        self.exhausted = False

    def spend(self, size: int) -> None:
        """Count *size* bytes read.

        Raises:
            ScanBudgetExceeded: The budget is spent (logged once).
        """
        self.spent += size
        if self.spent <= self.cap.limit:
            return
        if not self.exhausted:
            self.exhausted = True
            warn_over_cap(
                log,
                self.cap,
                self.wheel,
                "no further config.json or model directory marker is read; "
                "the models are read as without them",
            )
        raise ScanBudgetExceeded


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
) -> Callable[[Marker], bytes | None]:
    """At most the marker's own limit of bytes
    (:attr:`~pitloom.extract.ai_model.directory_formats.Marker.limit`: the
    opening of a ``saved_model.pb``, never the whole of it) of the member a
    marker names directly under the directory *prefix*, ``None`` when there
    is none, it cannot be read or *budget* is spent."""

    def read(marker: Marker) -> bytes | None:
        name = f"{prefix}/{marker.name}"
        return member_bytes(zf, by_name, name, marker.limit, budget)

    return read


def _raw_directory(prefix: str, name: str, info: zipfile.ZipInfo) -> str:
    """The raw archive spelling of the directory *prefix*, from its member
    *name* (raw ``info.orig_filename``), else *prefix*."""
    tail = name[len(prefix) + 1 :]
    raw = info.orig_filename
    return raw[: len(raw) - len(tail) - 1] if raw.endswith("/" + tail) else prefix


def wheel_directories(
    zf: zipfile.ZipFile,
    members: list[_Member],
    budget: ReadBudget | None = None,
    container: WheelContainer | None = None,
) -> list[DirectoryCandidate]:
    """The directories of the wheel's *members* that are models, each
    confirmed by its marker member (:mod:`pitloom.extract._model_directory`),
    read charged to *budget*; its files are its members, gathered in one
    pass (:func:`~pitloom.extract._model_directory.members_by_directory`),
    measured on the wheel's own file elements. A source outcome names a
    directory by its install-location path inside the wheel, the wheel by
    *container*."""
    by_name = dict(members)
    names = sorted(by_name)
    listed = frozenset(names)
    found: list[DirectoryCandidate] = []
    formats: dict[str, AiModelFormat] = {}
    under = members_by_directory(names, directory_paths(names))
    for prefix, paths in sorted(under.items()):
        shown = _raw_directory(prefix, paths[0], by_name[paths[0]])
        read = _member_reader(zf, by_name, prefix, budget)
        recognised = recognise_said(
            prefix, read, shown, Path(zf.filename or "", prefix)
        )
        if recognised is None:
            continue
        formats[prefix] = recognised.model_format
        rows = [ListedFile(path[len(prefix) + 1 :]) for path in paths]
        direct = {row.name for row in rows if "/" not in row.name}
        found.append(
            DirectoryCandidate(
                distribution_path=prefix,
                physical_path=shown,
                recognition=recognised,
                files=functools.partial(list, rows),
                package_root=is_package_root(direct),
                sibling=listed_beside(listed, prefix),
                source_label=prefix,
                container=None if container is None else container.name,
                container_note=None if container is None else container.note,
                inner_format=recognised_inside(formats, prefix),
            )
        )
    return found
