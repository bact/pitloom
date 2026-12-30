# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""In a Git URL's temporary clone, the repository is untrusted: the files a
build backend lists outside it (a ``force-include`` of an absolute or ``..``
path, a link out) or in its ``.git`` directory are left out unread, and a
setting that would have the file discovery run the repository's own code
is ignored. A local project keeps every file its backend lists; its settings
that name code are ignored too, unless the user allows a build
(``--allow-build``): a backend's ``discover()`` is told by its
``code`` (:mod:`pitloom.core._project_code`).

See also: :mod:`pitloom.core._models_wheel` (the one loop every discovered
file passes through), :func:`pitloom.core.clone_mark.reading_remote_clone`
(the clone and its root), and the backends that leave settings out before
discovery: :mod:`pitloom.core._models_wheel_hatchling`,
:mod:`pitloom.core._models_wheel_setuptools_clone`,
:mod:`pitloom.core._models_wheel_pdm`.
"""

from __future__ import annotations

import logging
import ntpath
import os
from collections.abc import Callable, Collection, Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path, PurePath

from pitloom.core._models_wheel_types import IncludedFile
from pitloom.core._project_code import ProjectCode
from pitloom.core.clone_mark import in_remote_clone, remote_clone_root
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_confine import inside_clone_but_not_git
from pitloom.core.unseen_payload import UnseenPayload, collected_payload
from pitloom.messages import emit
from pitloom.messages.config import (
    CONFIG_UNSAFE_BUILD_CODE,
    CONFIG_UNSAFE_PROJECT_CODE,
    PROJECT_CODE_FAILED_LINE,
    PROJECT_CODE_LINES,
    PROJECT_CODE_NOT_OFFERED_LINE,
)
from pitloom.messages.files import (
    FILE_UNREADABLE_OUTSIDE_REPOSITORY,
    OUTSIDE_REPOSITORY_COUNT_LINE,
    OUTSIDE_REPOSITORY_LINE,
    PAYLOAD_OUTSIDE_COUNT_LINE,
    PAYLOAD_OUTSIDE_LINE,
)

log = logging.getLogger(__name__)


def clone_root(project_dir: Path) -> PurePath:
    """The resolved root of the clone being read: its root directory, else
    *project_dir*."""
    return PurePath(os.path.realpath(remote_clone_root() or project_dir))


def left_out(path: str, root: PurePath) -> bool:
    """Whether *path*, links followed, is not a file of the repository at
    *root* (already resolved): outside it, or in the clone's ``.git``
    directory, which can hold the URL's user information
    (:func:`~pitloom.core.path_confine.inside_clone_but_not_git`). Never
    raises (a NUL, or a link loop on Windows, leaves it out)."""
    try:
        real = PurePath(os.path.realpath(path))
    except (OSError, ValueError) as exc:
        reraise_internal(exc)
        return True
    return not inside_clone_but_not_git(real, root)


def warn_entries_left_out(
    project_dir: Path, entries: Iterable[str], payload: Collection[str]
) -> None:
    """One ``WARNING:`` (``file-unreadable/outside-repository``) per
    setting entry of *project_dir* left out before discovery, named as the
    configuration writes it (never a host file's name), each once. One
    of *payload*, those that would have added files to the wheel, leaves the
    package without a hash (:func:`~pitloom.core.unseen_payload.collecting`).
    """
    unseen = collected_payload()
    for entry in sorted(set(entries)):
        costs_hash = unseen is not None and entry in payload
        if unseen is not None and costs_hash:
            unseen.outside = True
        emit(
            log,
            FILE_UNREADABLE_OUTSIDE_REPOSITORY,
            logging.WARNING,
            line=PAYLOAD_OUTSIDE_LINE if costs_hash else OUTSIDE_REPOSITORY_LINE,
            file=entry,
            once=f"outside-entry:{project_dir}\x00{costs_hash}\x00{entry}",
        )


#: What is said of a local project's settings left out, but for want of the
#: option that would run them.
_LOCAL_LINES = {
    ProjectCode.FAILED: PROJECT_CODE_FAILED_LINE,
    ProjectCode.NOT_OFFERED: PROJECT_CODE_NOT_OFFERED_LINE,
}


def warn_build_code_ignored(
    project_dir: Path, file: str, settings: Sequence[str], code: ProjectCode
) -> None:
    """One ``WARNING:`` (``config-unsafe/build-code`` in a clone, else
    ``config-unsafe/project-code``) naming the settings of *file* (relative
    to *project_dir*) that were ignored, and why (*code*), once per project,
    file and settings; nothing for none, or for ``ProjectCode.UNUSED``."""
    if settings and code is not ProjectCode.UNUSED:
        shown = sorted(settings)
        clone = in_remote_clone()
        local = _LOCAL_LINES.get(code, PROJECT_CODE_LINES)
        key = ("build-code", str(project_dir), file, code.value, *shown)
        emit(
            log,
            CONFIG_UNSAFE_BUILD_CODE if clone else CONFIG_UNSAFE_PROJECT_CODE,
            logging.WARNING,
            line=None if clone else local,
            file=file,
            settings=shown,
            once="\x00".join(key),
        )


class LeftOut:
    """What a build configuration leaves out before a discovery reads it:
    the settings that name code and, in a clone (:attr:`clone`; a local
    project keeps them), the entries out of it or in its ``.git``, each
    named as written by :meth:`warn`."""

    def __init__(self, project_dir: Path, project_code: ProjectCode) -> None:
        self.project_dir = project_dir
        self.project_code = project_code
        self.clone = in_remote_clone()
        self.root = clone_root(project_dir)
        self.code: list[str] = []
        self.entries: list[str] = []
        #: Those of the entries that would have added files to the wheel.
        self.payload: set[str] = set()
        self._adds_files = True

    def _leave(self, entry: str) -> None:
        self.entries.append(entry)
        if self._adds_files:
            self.payload.add(entry)

    @contextmanager
    def adding(self, files: bool) -> Iterator[None]:
        """Within the block, whether an entry left out would have added
        *files* to the wheel: not an exclusion, a file whose text gives a
        value, a licence file or an entry for the sdist only."""
        before, self._adds_files = self._adds_files, files
        try:
            yield
        finally:
            self._adds_files = before

    def outside(self, path: str) -> bool:
        """Whether the directory or file *path* (relative to the project) is
        out of the clone or in its ``.git`` (:func:`left_out`), added to the
        entries left out when it is."""
        if self.clone and left_out(os.path.join(self.project_dir, path), self.root):
            self._leave(path)
            return True
        return False

    def pattern_outside(self, pattern: str) -> bool:
        """Whether the file pattern or path *pattern* can reach out of the
        clone (absolute: rooted or with a drive; from the home directory;
        or with a ``..`` part) or into its ``.git``, added to the entries
        left out when it can."""
        if not self.clone:
            return False
        written = pattern.replace("\\", "/")
        parts = written.split("/")
        if (
            written.startswith(("/", "~"))
            or ntpath.splitdrive(written)[0]
            or ".." in parts
            or any(part.casefold() == ".git" for part in parts)
        ):
            self._leave(pattern)
            return True
        return False

    def kept(
        self, listed: list[str], test: Callable[[str], bool], *, payload: bool = True
    ) -> list[str]:
        """The entries of *listed* that *test* (:meth:`outside`,
        :meth:`pattern_outside`) keeps. *payload*: :meth:`adding`."""
        with self.adding(payload):
            return [entry for entry in listed if not test(entry)]

    def warn(self, file: str) -> None:
        """Say what *file* had left out."""
        warn_build_code_ignored(self.project_dir, file, self.code, self.project_code)
        warn_entries_left_out(self.project_dir, self.entries, self.payload)


def drop_outside_clone(
    included_files: list[IncludedFile],
    project_dir: Path,
    unseen: UnseenPayload | None = None,
) -> list[IncludedFile]:
    """*included_files* without those :func:`left_out` of the clone being
    read (its root, else *project_dir*), said in one ``WARNING:``
    (``file-unreadable/outside-repository``) giving how many, never a
    name; every file outside a clone, and a file a build extracted (a
    library caller's own ``--allow-build`` within the clone), is kept.
    Nothing is opened. *unseen*, when given, is told of any left out."""
    if not in_remote_clone():
        return included_files
    root = clone_root(project_dir)
    kept = [f for f in included_files if f.built or not left_out(f.path, root)]
    if len(kept) < len(included_files):
        if unseen is not None:
            unseen.outside = True
        emit(
            log,
            FILE_UNREADABLE_OUTSIDE_REPOSITORY,
            logging.WARNING,
            line=(
                OUTSIDE_REPOSITORY_COUNT_LINE
                if unseen is None
                else PAYLOAD_OUTSIDE_COUNT_LINE
            ),
            count=len(included_files) - len(kept),
        )
    return kept
