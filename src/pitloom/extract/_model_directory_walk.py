# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The files of a model directory on disk, from one bounded walk
(:func:`walk_directory`): every regular file under it, sorted by POSIX path,
with its measured digests and size, at most :data:`MAX_DIRECTORY_FILES`
files and :data:`MAX_DIRECTORY_DEPTH` levels, each cap said in one
``over-cap`` line naming what was not listed (caps bound reading, never
reporting).

A link to a directory is not followed, nor a Windows junction (a directory
whose real path is not where the walk found it), so no cycle can be walked
and nothing outside the directory is listed; a version control system's
directory (``.git``, ``.hg``, ``.svn``:
:data:`~pitloom.core.walk_rules.VCS_DIR_NAMES`) is not walked. A link to a
file is measured only where its file is inside the directory, or in the
``blobs/`` of the Hugging Face cache the directory is a snapshot in
(:func:`~pitloom.extract._beside.link_leaves`), and never in a Git URL's
clone; a link out of the directory is listed with no digest and why, said
in one ``WARNING:`` (``file-unreadable/outside-model``); any other link, a
dangling one included, is listed with no digest and why
(:class:`ListedFile`): no digest is not no file.

The walk is the same for a directory that is a model of its own and for
one listed as another serialisation of a model Pitloom reads: what was read
is listed, and each cap or problem is said.

See also: :mod:`pitloom.extract._model_directory` (the model directory and
its entry).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Iterable
from os import scandir
from os.path import realpath
from pathlib import Path, PurePath
from typing import Final, NamedTuple

from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.file_hash import CHUNK_BYTES, DigestHasher, HexDigests
from pitloom.core.model_member import LINK_OUT_OF_FOLDER
from pitloom.core.path_confine import NotRegularFileError, OutsideRootError, is_inside
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.walk_rules import VCS_DIR_NAMES
from pitloom.extract._beside import (
    LeftFolderError,
    link_leaves,
    open_regular,
    shown_in,
)
from pitloom.messages import emit
from pitloom.messages.files import (
    FILE_UNREADABLE_OUTSIDE_MODEL,
    FILE_UNREADABLE_OUTSIDE_REPOSITORY,
    Cap,
    warn_dir_unlistable,
    warn_file_unreadable,
    warn_over_cap,
)

__all__ = [
    "DANGLING",
    "JUNCTION",
    "LFS_POINTER",
    "LINK_IN_CLONE",
    "LINK_TO_DIRECTORY",
    "MAX_DIRECTORY_DEPTH",
    "MAX_DIRECTORY_FILES",
    "NOT_REGULAR",
    "OUTSIDE_CLONE",
    "ListedFile",
    "confined",
    "link_out",
    "measure_file",
    "walk_directory",
]

# The model directory's: its lines are the directory's.
log = logging.getLogger("pitloom.extract._model_directory")

#: ``os.path.isjunction`` (Python 3.12), else ``None``: a junction is then
#: found by its real path (:meth:`_Walk.is_junction`).
# pylint: disable-next=invalid-name
isjunction: Callable[[str], bool] | None = getattr(os.path, "isjunction", None)

#: Most files of a model directory listed from a walk on disk.
MAX_DIRECTORY_FILES: Final = 10_000
#: Most levels below a model directory a walk on disk enters (real ones use
#: four: ``Data/com.apple.CoreML/weights/weight.bin``).
MAX_DIRECTORY_DEPTH: Final = 16

_HASH_USE: Final = "for the model hash"
#: Why a file of a model directory has no digest, as its record says it.
DANGLING: Final = "dangling symbolic link"
LINK_TO_DIRECTORY: Final = "symbolic link to a directory, not followed"
JUNCTION: Final = "junction (a link to a directory), not followed"
NOT_REGULAR: Final = "not a regular file"
UNREADABLE: Final = "could not be read"
OUTSIDE_CLONE: Final = "outside the repository, not read"
LINK_IN_CLONE: Final = "symbolic link, not followed in a Git URL's clone"
LFS_POINTER: Final = "Git LFS pointer, its content not fetched"


class ListedFile(NamedTuple):
    """A file of a model directory: its POSIX path from the directory, its
    digests (lowercase hex) and size, ``None`` when not measured, and why
    not (*unmeasured*) when that is known."""

    name: str
    sha256: str | None = None
    sha512: str | None = None
    size: int | None = None
    unmeasured: str | None = None


class _Walk:
    """One bounded walk of a model directory on disk."""

    def __init__(
        self,
        root: Path,
        shown: str,
        measured: Callable[[str], HexDigests | None] | None,
        select: Callable[[str], bool] | None,
    ) -> None:
        self.root = root
        self.shown = shown.rstrip("/\\")
        self.measured = measured
        self.select = select
        self.real_root = os.path.normcase(realpath(root))
        self.files: list[ListedFile] = []
        self.full = False
        self.too_deep: str | None = None

    def shown_of(self, rel: str) -> str:
        """How messages name the file *rel* of the directory."""
        return shown_in(self.shown, rel)

    def walk(self, folder: Path, rel: str, depth: int) -> None:
        """List *folder* (*rel* from the root, *depth* levels down)."""
        try:
            with scandir(folder) as listing:
                entries = sorted(listing, key=lambda entry: entry.name)
        except OSError as exc:
            if not is_missing_errno(exc):  # gone since it was found: absent
                self.unlistable(exc, rel)
            return
        for entry in entries:
            if self.full:
                return
            name = f"{rel}/{entry.name}" if rel else entry.name
            if entry.is_dir(follow_symlinks=False):
                self.enter(entry, name, depth)
            elif self.select is None or self.select(name):
                if len(self.files) >= MAX_DIRECTORY_FILES:
                    self.full = True
                    return
                self.files.append(self.listed(entry, name))

    def unlistable(self, exc: OSError, rel: str) -> None:
        """Say that the directory *rel* (from the root) could not be listed
        (*exc*)."""
        warn_dir_unlistable(
            log,
            exc,
            directory=self.shown_of(rel) if rel else self.shown,
            use=_HASH_USE,
        )

    def enter(self, entry: os.DirEntry[str], name: str, depth: int) -> None:
        """Walk the directory *entry* (*name* from the root, in a directory
        *depth* levels down), unless it is a version control system's own
        (at the root), a junction (listed, not entered) or too deep."""
        if "/" not in name and entry.name in VCS_DIR_NAMES:
            return  # a version control system's own data
        if self.is_junction(entry, name):
            self.files.append(ListedFile(name, unmeasured=JUNCTION))
        elif depth + 1 > MAX_DIRECTORY_DEPTH:
            self.too_deep = self.too_deep or name
        else:
            self.walk(Path(entry.path), name, depth + 1)

    def is_junction(self, entry: os.DirEntry[str], name: str) -> bool:
        """Whether the directory *entry* (*name* from the root) is a Windows
        junction, which ``is_symlink()`` does not report: by
        ``os.path.isjunction`` (Python 3.12), else by its real path, which
        for any directory the walk may enter is the root's real path joined
        with *name*."""
        # pylint: disable-next=not-callable
        if isjunction is not None and isjunction(entry.path):
            return True
        expected = os.path.normcase(os.path.join(self.real_root, *name.split("/")))
        return os.path.normcase(realpath(entry.path)) != expected

    def listed(self, entry: os.DirEntry[str], name: str) -> ListedFile:
        """The record of the entry *entry* (not a directory), named *name*."""
        path = Path(entry.path)
        if entry.is_symlink():
            why = self.link_problem(path)
            if why is not None:
                return ListedFile(name, unmeasured=why)
            out = link_out(path, name, self.shown_of(name), log, folder=self.root)
            if out is not None:
                return out  # before any digest the producer holds of it
        elif not entry.is_file(follow_symlinks=False):
            return ListedFile(name, unmeasured=NOT_REGULAR)
        known = None if self.measured is None else self.measured(name)
        if known is not None and known.sha512 is not None:
            return ListedFile(name, known.sha256, known.sha512, _size(path))
        return measure_file(path, name, self.shown_of(name), log, folder=self.root)

    @staticmethod
    def link_problem(path: Path) -> str | None:
        """Why the link *path* is not measured, else ``None`` (it leads to a
        file, outside a Git URL's clone: the read then says whether it stays
        in the directory, and what it is)."""
        if in_remote_clone():
            return LINK_IN_CLONE
        if not os.path.exists(path):
            return DANGLING
        if os.path.isdir(path):
            return LINK_TO_DIRECTORY
        return None


def link_out(
    path: Path,
    name: str,
    shown: str,
    logger: logging.Logger,
    *,
    folder: Path | None = None,
    quiet: bool = False,
) -> ListedFile | None:
    """The record, named *name*, of the file *path* of a model (named
    *shown*) when it is a link out of the model's *folder* (default: the
    folder *path* is in; :func:`~pitloom.extract._beside.link_leaves`): no
    digest and why, said in one ``WARNING:``
    (``file-unreadable/outside-model``) unless *quiet*; else ``None``. The
    one check of every reader of a model's files on disk."""
    if not link_leaves(path, path.parent if folder is None else folder):
        return None
    if not quiet:
        emit(logger, FILE_UNREADABLE_OUTSIDE_MODEL, logging.WARNING, file=shown)
    return ListedFile(name, unmeasured=LINK_OUT_OF_FOLDER)


def _first_link_out(directory: Path, name: str) -> str | None:
    """The first of the POSIX path *name* (from *directory*) and its
    ancestors below *directory*, from the top, that is a link out of it
    (:func:`~pitloom.extract._beside.link_leaves`) or a junction out of it,
    as a path from it; else ``None``. Only a path whose real path is out
    of *directory* is asked part by part; when no part is a link or a
    junction (one the system does not report: a junction before Python
    3.12), the whole path is taken as one out: fail closed."""
    parts = name.split("/")
    if not _resolves_out(directory, parts):
        return None
    linked = False
    for end in range(1, len(parts) + 1):
        path = directory.joinpath(*parts[:end])
        if os.path.islink(path):
            linked = True
            if link_leaves(path, directory):
                return "/".join(parts[:end])
        # pylint: disable-next=not-callable
        elif isjunction is not None and isjunction(os.fspath(path)):
            linked = True
            if _resolves_out(directory, parts[:end]):
                return "/".join(parts[:end])
    return None if linked else name


def _resolves_out(directory: Path, parts: list[str]) -> bool:
    """Whether the file at *parts* below *directory* resolves out of it
    (the one real path asked first, before each part is)."""
    target = os.path.realpath(directory.joinpath(*parts))
    return not is_inside(PurePath(target), PurePath(os.path.realpath(directory)))


def confined(
    directory: Path, shown: str, files: Iterable[ListedFile]
) -> list[ListedFile]:
    """*files* of the model directory *directory* on disk (named *shown*),
    as a producer's own list gives them (a project's), less what lies
    through a link out of it: each such link one record, no digest and
    why, said in one ``WARNING:`` (:func:`link_out`), the files under a
    link to a directory none (as a walk lists such a link). Sorted."""
    kept: list[ListedFile] = []
    links: dict[str, ListedFile] = {}
    for listed in files:
        link = _first_link_out(directory, listed.name)
        if link is None:
            kept.append(listed)
        elif link not in links:
            path, said = directory.joinpath(*link.split("/")), shown_in(shown, link)
            out = link_out(path, link, said, log, folder=directory)
            if out is None:  # a junction, or a part no check names as a link
                emit(log, FILE_UNREADABLE_OUTSIDE_MODEL, logging.WARNING, file=said)
                out = ListedFile(link, unmeasured=LINK_OUT_OF_FOLDER)
            links[link] = out
    return sorted([*kept, *links.values()])


# pylint: disable-next=too-many-arguments
def measure_file(
    path: Path,
    name: str,
    shown: str,
    logger: logging.Logger,
    *,
    quiet: bool = False,
    folder: Path | None = None,
) -> ListedFile:
    """The record, named *name*, of the file *path* of a model (named *shown*
    in the lines *logger* says): its digests and size from one chunked read
    through :func:`~pitloom.extract._beside.open_regular` (a link
    followed only inside the model's *folder*, default the folder *path* is
    in, or a hub cache's blobs: :func:`link_out`; in a Git URL's clone
    nothing outside it), else no digest and why: a link out of the folder
    (one ``WARNING:``), no regular file, out of the clone (one
    ``WARNING:``), gone (a dangling link), unreadable (one ``WARNING:``), or
    a Git LFS pointer (its text is not the content it stands for; its size
    is the pointer's). The one rule of a model directory's files and of a
    file beside a model file. With *quiet*, no ``WARNING:`` is said (the
    caller says what it does instead)."""
    folder = path.parent if folder is None else folder
    out = link_out(path, name, shown, logger, folder=folder, quiet=quiet)
    if out is not None:
        return out
    return _hashed(path, name, shown, logger, quiet=quiet, folder=folder)


# pylint: disable-next=too-many-arguments
def _hashed(
    path: Path,
    name: str,
    shown: str,
    logger: logging.Logger,
    *,
    quiet: bool,
    folder: Path,
) -> ListedFile:
    """:func:`measure_file` of a file that is no link out of its *folder*,
    opened confined to it (a link swapped since is refused as one out)."""
    hasher = DigestHasher()
    try:
        with open_regular(path, folder=folder) as handle:
            while chunk := handle.read(CHUNK_BYTES):
                hasher.update(chunk)
    except NotRegularFileError:
        return ListedFile(name, unmeasured=NOT_REGULAR)
    except OutsideRootError as exc:  # out of the folder once opened, or the clone
        left = isinstance(exc, LeftFolderError)
        if not quiet:
            said = (
                FILE_UNREADABLE_OUTSIDE_MODEL
                if left
                else FILE_UNREADABLE_OUTSIDE_REPOSITORY
            )
            emit(logger, said, logging.WARNING, file=shown)
        return ListedFile(
            name, unmeasured=LINK_OUT_OF_FOLDER if left else OUTSIDE_CLONE
        )
    except OSError as exc:
        if is_missing_errno(exc):
            return ListedFile(name, unmeasured=DANGLING)
        if not quiet:
            warn_file_unreadable(logger, exc, file=shown, use=_HASH_USE)
        return ListedFile(name, unmeasured=UNREADABLE)
    read = hasher.digests()
    if read.lfs_pointer is not None:
        return ListedFile(name, size=read.size, unmeasured=LFS_POINTER)
    digests = read.hex()
    return ListedFile(name, digests.sha256, digests.sha512, read.size)


def _size(path: Path) -> int | None:
    """The size of the file *path*, ``None`` when it cannot be looked at."""
    try:
        return os.stat(path).st_size
    except OSError:
        return None


def walk_directory(
    root: Path,
    shown: str,
    measured: Callable[[str], HexDigests | None] | None = None,
    select: Callable[[str], bool] | None = None,
) -> list[ListedFile]:
    """The files of the model directory *root* on disk (named *shown*),
    sorted by POSIX path: :data:`MAX_DIRECTORY_FILES` at most and
    :data:`MAX_DIRECTORY_DEPTH` levels down, each cap said in one
    ``over-cap`` line; digests the producer *measured* (by path from
    *root*) are reused, the others read here (module docstring). With
    *select*, only the files it keeps (asked their POSIX path from *root*)
    are listed and read."""
    walk = _Walk(root, shown, measured, select)
    walk.walk(root, "", 0)
    if walk.full:
        warn_over_cap(
            log,
            Cap(MAX_DIRECTORY_FILES, "entry", "model-directory-files", "DIR"),
            walk.shown,
            f"{MAX_DIRECTORY_FILES} files listed (by name, depth first), the rest not",
        )
    if walk.too_deep is not None:
        warn_over_cap(
            log,
            Cap(MAX_DIRECTORY_DEPTH, "level", "model-directory-depth", "DIR"),
            walk.shown_of(walk.too_deep),
            "the files in it and in every directory as deep not listed",
        )
    return sorted(walk.files)
