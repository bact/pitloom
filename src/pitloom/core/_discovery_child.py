# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""List a project's files for another process
(:mod:`pitloom.core._discovery_run`), which gets what a listing leaves for its
caller to know beside the files: whether the backend failed, and what of the
files was not seen.

One listing, by the backend named: its settings, its fallbacks and a build are
the asking process's. No time is checked here, as that process kills this one;
that no code of a Git URL's clone runs is
(:mod:`pitloom.core._models_wheel_guard`).

See also: :mod:`pitloom.core._own_process_child` (what calls it),
:mod:`pitloom.core._models_wheel_unlistable` (the directories refused).
"""

from __future__ import annotations

import importlib
import math
import os
import sys
from collections.abc import Callable, Mapping
from contextlib import nullcontext
from pathlib import Path
from typing import Any, Final, TypedDict, cast

from pitloom.core._models_wheel_types import (
    IncludedFile,
    failures_unsaid,
    take_discovery_failure,
)
from pitloom.core._models_wheel_unlistable import noting_listings, refused_listings
from pitloom.core._project_code import ProjectCode
from pitloom.core.discovery_limit import FileListNotReadError, file_list_limit
from pitloom.core.unseen_payload import UnseenPayload, collecting

__all__ = ["Asked", "Listed", "list_asked"]


#: What a listing by a backend imports of Pitloom's only once it runs: imported
#: before, as it runs with parts of the standard library replaced (what
#: ``entry_points()`` finds), which an import must not meet.
_IMPORTED_FIRST: Final[Mapping[str, tuple[str, ...]]] = {
    "flit": (
        "pitloom.extract.project._listed_file",
        "pitloom.extract.python_parse",
    ),
    "poetry": ("pitloom.extract.stderr_capture",),
    "setuptools": (
        "pitloom.extract.project.setup_calls",
        "pitloom.extract.project.setup_cfg_interpolation",
        "pitloom.extract.project.setuptools",
        "pitloom.extract.python_parse",
        "pitloom.extract.stderr_capture",
    ),
}


class Asked(TypedDict):
    """What is asked."""

    backend: str
    project_dir: str
    build_dir: str | None
    code: str
    #: Whether the caller records what was not seen of the files.
    collects: bool
    #: Whether a failure is said (:func:`~._models_wheel_types.failures_unsaid`).
    says_failure: bool
    #: The directories noted so far (:func:`~._models_wheel_unlistable.noted_listings`).
    noted: list[str]


class Listed(TypedDict):
    """What is answered."""

    #: The path and distribution path of each file; ``None``: the listing gave up.
    files: list[tuple[str, str]] | None
    failed: bool
    #: The ``Note`` of a list not read, and the code of the line that said it,
    #: as :class:`FileListNotReadError` has them.
    not_read: tuple[str, str] | None
    #: The directories refused, and the names of those the backend excludes.
    refused: list[str]
    excluded: list[str] | None
    outside: bool
    #: What :func:`_carried` gives.
    carried: list[str]
    #: The paths, of *files*, that were not there as the listing ended, where
    #: the project's code ran; a dangling link, say.
    absent: list[str]


def _lister(asked: Asked) -> Callable[[], list[IncludedFile] | None]:
    """The listing *asked* for, by the backend's own module."""
    for name in _IMPORTED_FIRST.get(asked["backend"], ()):
        importlib.import_module(name)
    module = importlib.import_module(f"pitloom.core._models_wheel_{asked['backend']}")
    project_dir, code = Path(asked["project_dir"]), ProjectCode(asked["code"])
    if asked["backend"] == "hatchling":
        return lambda: module.discover_in_turn(project_dir, code)
    given = asked["build_dir"]
    build_dir = None if given is None else Path(given)
    return lambda: module.discover(project_dir, build_dir=build_dir, code=code)


def _carried(before: list[str]) -> list[str]:
    """The entry that ``import setuptools`` left on ``sys.path``, which was
    *before*: the directory of the packages that setuptools carries. Those are
    installed packages to what reads the environment after the listing."""
    added = [Path(entry) for entry in sys.path if entry not in before]
    return [str(p) for p in added if p.parts[-2:] == ("setuptools", "_vendor")]


def list_asked(argument: Mapping[str, Any]) -> Listed:
    """The files *argument* (an :class:`Asked`) asks for."""
    asked = cast("Asked", argument)
    unseen = UnseenPayload() if asked["collects"] else None
    files: list[IncludedFile] | None = None
    not_read = None
    path = list(sys.path)
    with (
        nullcontext() if asked["says_failure"] else failures_unsaid(),
        file_list_limit(math.inf),
        collecting(unseen),
        noting_listings(asked["noted"]) as noted,
    ):
        take_discovery_failure()
        try:
            files = _lister(asked)()
        except FileListNotReadError as exc:
            not_read = (exc.note, exc.pitloom_code)
        failed = take_discovery_failure()
        refused = refused_listings(noted, Path(asked["project_dir"]))
    excludes = None if unseen is None else unseen.excludes
    return Listed(
        files=None if files is None else [(f.path, f.distribution_path) for f in files],
        failed=failed,
        not_read=not_read,
        refused=[path for path, _name in refused],
        excluded=None
        if excludes is None
        else [name for _path, name in refused if excludes(name)],
        outside=unseen is not None and unseen.outside,
        carried=_carried(path),
        absent=[
            f.path
            for f in files or []
            if ProjectCode(asked["code"]).runs and not os.path.exists(f.path)
        ],
    )
