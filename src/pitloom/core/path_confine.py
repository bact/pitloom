# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a path lies inside a directory, and opening a file only when it
does: the one confinement check every reader of a project's own files
(licence sources, ``[tool.setuptools.dynamic]`` requirements files) uses.
In a temporary clone of a remote repository, the clone's ``.git`` directory
is not inside (:func:`inside_clone_but_not_git`): Pitloom wrote it, and its
configuration can hold the URL's user information.

See also: :mod:`pitloom.core.file_identity` (identity by
``(st_dev, st_ino)``).
"""

from __future__ import annotations

import errno
import os
import stat
from contextlib import ExitStack
from pathlib import Path, PurePath
from typing import BinaryIO

from pitloom.core.clone_mark import in_remote_clone, remote_clone_root
from pitloom.core.file_identity import file_id
from pitloom.core.internal_error import reraise_internal

#: Opens a FIFO without waiting for a writer (no such flag on Windows).
_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
#: Opens the resolved path again, to compare it with the file opened.
_REOPEN_FLAGS = os.O_RDONLY | getattr(os, "O_BINARY", 0) | _NONBLOCK


class NotRegularFileError(OSError):
    """The file to read is not a regular file."""

    def __init__(self) -> None:
        super().__init__("not a regular file")


class SymlinkLoopError(OSError):
    """The path to read resolves through a loop of symbolic links: what
    :data:`errno.ELOOP` reports, without the path (which a message names on
    its own)."""

    def __init__(self) -> None:
        super().__init__(errno.ELOOP, os.strerror(errno.ELOOP))


class UnreadLinkError(OSError):
    """The path to read is a link (symbolic, or hard in an archive) that leads
    to no file, which every system reports in words of its own, some as of a
    path that is absent. Raise one of its subclasses."""

    reason = "unread link"

    def __init__(self) -> None:
        super().__init__(None, self.reason)


class DanglingLinkError(UnreadLinkError):
    """The link leads to nothing."""

    reason = "dangling link"


class LinkLoopError(UnreadLinkError):
    """The link leads through a loop, or through too many links."""

    reason = "loop of links"


class LinkTooLongError(UnreadLinkError):
    """The target of the link is longer than a path is."""

    reason = "link target too long"


class NotOnDiskError(OSError):
    """The file to read is not one of the file system (a package imported from
    a ZIP archive)."""

    def __init__(self) -> None:
        super().__init__(None, "not a file on disk")


class OutsideRootError(OSError):
    """The file to read is outside the directory it must be in, or is not
    the file its path resolved to when it was checked."""

    def __init__(self) -> None:
        super().__init__("outside the project directory")


def inside_ancestor(path: PurePath, root: PurePath) -> PurePath | None:
    """The one of *path* and its ancestors that is *root*, both already
    resolved; ``None`` when *path* is not *root* and not below it.

    By spelling first, else by file identity: *path* or one of its
    ancestors is the file *root* is (a case-insensitive file system spells
    one directory two ways, and ``resolve()`` keeps a symlink target's
    spelling). The ancestor is returned as *path* spells it, so
    ``path.relative_to()`` of it always works. A *root* with no identity
    (missing, or ``st_ino`` 0 on FAT/exFAT) is matched by spelling only.
    Never raises.
    """
    if path == root or root in path.parents:
        return root
    root_id = file_id(root)
    if root_id is None:
        return None
    return next(
        (
            ancestor
            for ancestor in (path, *path.parents)
            if file_id(ancestor) == root_id
        ),
        None,
    )


def is_inside(path: PurePath, root: PurePath) -> bool:
    """Whether *path* is *root* or lies below it, both already resolved
    (see :func:`inside_ancestor`). Never raises."""
    return inside_ancestor(path, root) is not None


def in_git_dir(path: PurePath, root: PurePath) -> bool:
    """Whether *path* is the ``.git`` directory of *root*, or lies below it,
    both already resolved (:func:`is_inside`: a case-insensitive file system
    also finds ``.GIT``). Never raises."""
    return is_inside(path, root / ".git")


def inside_clone_but_not_git(path: PurePath, root: PurePath) -> bool:
    """Whether *path* is *root* or lies below it (:func:`is_inside`), both
    already resolved, and, within a temporary clone
    (:func:`~pitloom.core.clone_mark.in_remote_clone`), not in the clone's
    ``.git`` directory (:func:`in_git_dir`), that of its root
    (:func:`~pitloom.core.clone_mark.remote_clone_root`), else of *root*.
    Out of a clone, :func:`is_inside`. Never raises."""
    if not is_inside(path, root):
        return False
    if not in_remote_clone():
        return True
    clone = remote_clone_root()
    return not in_git_dir(path, PurePath(os.path.realpath(clone)) if clone else root)


def spelled_as_on_disk(root: str | os.PathLike[str], relative: str) -> bool:
    """Whether each part of the POSIX *relative* path, from *root* down, is
    the name of an entry of its directory exactly as spelled: a
    case-insensitive file system also finds ``M.GGUF`` for ``m.gguf``, which
    a case-sensitive one does not. Never raises (a directory that cannot be
    listed spells nothing)."""
    here = os.fspath(root)
    for part in relative.split("/"):
        try:
            with os.scandir(here) as entries:
                if not any(entry.name == part for entry in entries):
                    return False
        except OSError:
            return False
        here = os.path.join(here, part)
    return True


def regular_file_inside(root: str | os.PathLike[str], relative: str) -> bool:
    """Whether the POSIX *relative* path under *root* is a regular file whose
    real path (links followed) lies inside *root*'s, out of a clone's
    ``.git`` directory (:func:`inside_clone_but_not_git`), and is spelled as
    on disk (:func:`spelled_as_on_disk`), so every file system agrees with a
    case-sensitive one. Nothing is opened. Never raises."""
    try:
        real_root = os.path.realpath(root)
        target = os.path.realpath(os.path.join(real_root, relative))
    except (OSError, ValueError) as exc:  # a NUL, or a link loop on Windows
        reraise_internal(exc)
        return False
    return (
        inside_clone_but_not_git(PurePath(target), PurePath(real_root))
        and os.path.isfile(target)
        and spelled_as_on_disk(real_root, relative)
    )


def open_nonblocking(path: str, flags: int) -> int:
    """``os.open`` for :func:`open`'s *opener*: a FIFO opens at once, with
    no writer, so the caller's ``fstat()`` can refuse it instead of
    blocking."""
    return os.open(path, flags | _NONBLOCK)


def open_regular_file(path: str | os.PathLike[str]) -> BinaryIO:
    """*path* opened for binary reading when it is a regular file: a FIFO
    opens without waiting for a writer and, like a directory or a device,
    is refused before any read.

    Raises:
        NotRegularFileError: It is no regular file.
        OSError: It cannot be looked at or opened.
    """
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise NotRegularFileError
    # pylint: disable-next=consider-using-with
    handle = open(path, "rb", opener=open_nonblocking)  # closed by the caller
    if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
        handle.close()
        raise NotRegularFileError  # replaced since the look
    return handle


def open_inside(written: Path, root: Path) -> BinaryIO:
    """*written*, opened for binary reading as written (the OS, not
    ``resolve()``, decides whether ``missing/../a.txt`` exists), when it is
    a regular file inside *root*.

    The check follows the open and is made on the opened file: *written*
    resolved then must be inside *root*, and out of a clone's ``.git``
    directory (:func:`inside_clone_but_not_git`) and, opened
    again, be the very file opened, by ``(st_dev, st_ino)``, so a symlink
    swapped while opening is refused rather than followed out. On a file
    system without file identity (``st_ino`` 0), only the resolved path is
    checked. A dangling symlink fails the open as missing.

    Raises:
        NotRegularFileError: *written* is not a regular file.
        OutsideRootError: it is outside *root* (or in a clone's ``.git``),
            or not the file opened.
        OSError: it cannot be opened, or resolved (a symlink loop:
            :class:`SymlinkLoopError`).
        ValueError: its path holds a NUL.
    """
    if not stat.S_ISREG(os.stat(written).st_mode):
        raise NotRegularFileError
    with ExitStack() as refused:
        handle = refused.enter_context(open(written, "rb", opener=open_nonblocking))
        _check_opened(handle, written, root)
        refused.pop_all()  # checked: the caller closes it
    return handle


def _check_opened(handle: BinaryIO, written: Path, root: Path) -> None:
    """Raise unless *handle*, opened from *written*, is a regular file
    inside *root* (see :func:`open_inside`)."""
    opened = os.fstat(handle.fileno())
    if not stat.S_ISREG(opened.st_mode):
        raise NotRegularFileError
    try:
        resolved = written.resolve()
        inside = inside_clone_but_not_git(resolved, root.resolve())
    except RuntimeError as exc:  # a symlink loop, on 3.10-3.12
        raise SymlinkLoopError from exc
    if not inside or (opened.st_ino and not _opened_at(resolved, opened)):
        raise OutsideRootError


def _opened_at(resolved: Path, opened: os.stat_result) -> bool:
    """Whether *resolved*, opened again, is the file *opened* describes.

    Both identities come from ``fstat()``: on Windows ``stat()`` of a
    path may fill ``st_dev``/``st_ino`` from another API than ``fstat()``
    of a handle does."""
    try:
        fd = os.open(resolved, _REOPEN_FLAGS)
    except OSError:  # gone since: not the file checked
        return False
    try:
        now = os.fstat(fd)
    finally:
        os.close(fd)
    return (now.st_dev, now.st_ino) == (opened.st_dev, opened.st_ino)
