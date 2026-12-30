# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""setuptools without the plugins installed beside Pitloom that a project's
settings steer, unless its code may run.

setuptools-scm, for one, hooks into every distribution made, and runs the
command that ``[tool.setuptools_scm]`` of the project names; ``pbr`` runs Git,
which runs what the project's repository names. What these add (a version, a
file of ``egg-info``) has no part in the file list. The files that a plugin's
``setuptools.file_finders`` adds do: those that version control tracks are asked
of Git here instead (:func:`pitloom.core.vcs_ask.tracked_files`). A line says so of
a plugin that finds others, or replaces a command that lists files.

See also: :mod:`pitloom.core._models_wheel_setuptools` (the discovery).
"""

from __future__ import annotations

import importlib.metadata
import logging
import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.metadata import EntryPoint, EntryPoints, entry_points
from pathlib import Path
from typing import Any, Final, cast

from pitloom.core._project_code import ProjectCode
from pitloom.core.vcs_ask import tracked_files
from pitloom.messages.file_discovery import (
    PLUGIN_NOT_RUN_LINE,
    TRACKED_FILES_LINE,
    warn_discovery,
)

log = logging.getLogger(__name__)

_FINDERS: Final = "setuptools.file_finders"
#: The packages whose finder gives the files under version control.
_TRACKERS: Final = frozenset(
    {
        "pbr",
        "setuptools_bzr",
        "setuptools_git",
        "setuptools_git_ls_files",
        "setuptools_hg",
        "setuptools_scm",
        "setuptools_scm_git_archive",
        "setuptools_svn",
        "vcs_versioning",
    }
)
#: The commands that setuptools asks for the files of a wheel.
_LISTING_COMMANDS: Final = frozenset(
    {"build", "build_clib", "build_ext", "build_py", "build_scripts", "egg_info"}
)
#: Says that a folder, or one above it, is under version control.
_CONTROLLED: Final = (".git", ".hg", ".jj", ".svn", ".bzr")
#: Says so of an archive's root: a plugin then takes every file.
_ARCHIVED: Final = (".git_archival.txt", ".hg_archival.txt")


def _is_setuptools_own(entry: EntryPoint) -> bool:
    return entry.value.partition(":")[0].partition(".")[0].strip() == "setuptools"


@contextmanager
def without_plugins(code: ProjectCode) -> Iterator[None]:
    """Have setuptools find no plugin but its own, whatever it looks for (a
    command, a keyword, a file ``egg_info`` writes, a hook), unless the project's
    *code* runs.

    setuptools asks :func:`importlib.metadata.entry_points` each time, so that is
    replaced: only for the block, and only for the thread that is in it.
    """
    if code.runs:
        yield
        return
    given = importlib.metadata.entry_points
    owner = threading.get_ident()
    active = True

    def own(**params: Any) -> EntryPoints:
        found = cast(EntryPoints, given(**params))
        # A module first imported in the block may keep this function.
        if not active or threading.get_ident() != owner:
            return found
        return EntryPoints(filter(_is_setuptools_own, found))

    # The one name every setuptools module looks it up by.
    importlib.metadata.entry_points = own  # type: ignore[assignment]
    try:
        yield
    finally:
        active = False
        importlib.metadata.entry_points = given


def _is_controlled(project_dir: Path) -> bool:
    real = Path(os.path.realpath(project_dir))
    return any(
        os.path.lexists(folder / name)
        for folder in (real, *real.parents)
        for name in _CONTROLLED
    ) or any(os.path.lexists(real / name) for name in _ARCHIVED)


def _tracks_files(entry: EntryPoint) -> bool:
    """Whether the finder *entry* is known to give the files under version
    control."""
    return entry.value.partition(":")[0].partition(".")[0].strip() in _TRACKERS


@contextmanager
def files_found_by_pitloom(project_dir: Path, code: ProjectCode) -> Iterator[None]:
    """Have setuptools take the files under version control from Pitloom where a
    plugin is installed that finds them, unless the project's *code* runs. A
    ``WARNING:`` says that there is no such list, of a project that seems to be
    under version control, or that a plugin may change the list in another way.

    The function replaced is the process's: only for the block, which the lock
    of :func:`~pitloom.core._models_wheel_guard.discovery_chdir` covers.
    """
    finders = [e for e in entry_points(group=_FINDERS) if not _is_setuptools_own(e)]
    replaced = [
        entry
        for entry in entry_points(group="distutils.commands")
        if entry.name in _LISTING_COMMANDS and not _is_setuptools_own(entry)
    ]
    if code.runs or not (finders or replaced):
        yield
        return
    # pylint: disable-next=import-outside-toplevel
    from setuptools.command import egg_info

    tracks = any(map(_tracks_files, finders))
    changes = bool(replaced) or not all(map(_tracks_files, finders))

    def find(dirname: str = "") -> Iterator[str]:
        if changes:
            warn_discovery(
                log, PLUGIN_NOT_RUN_LINE, dir=project_dir, backend="setuptools"
            )
        found = tracked_files(project_dir) if tracks else ()
        if found is None and _is_controlled(project_dir):
            warn_discovery(log, TRACKED_FILES_LINE, dir=project_dir)
        yield from (os.path.join(dirname, name) for name in found or ())

    # Not in the type stubs.
    given = egg_info.walk_revctrl  # type: ignore[attr-defined]
    egg_info.walk_revctrl = find  # type: ignore[attr-defined]
    try:
        yield
    finally:
        egg_info.walk_revctrl = given  # type: ignore[attr-defined]
