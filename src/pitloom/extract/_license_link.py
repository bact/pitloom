# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file that is a link leading to no file: in a directory, or among
the members of an archive, which is untrusted (so the target, the number of
links followed and the number of names looked up are capped). It is said
(``file-unreadable``): a path is there, so its text is not merely absent.

See also: :mod:`pitloom.extract._license_detect` (the files that are read, and
the cap on their number) and :mod:`pitloom.extract._license_file_name` (their
names).
"""

from __future__ import annotations

import errno
import logging
import os
import stat
import tarfile
import zipfile
from collections.abc import Callable, Collection, Mapping
from functools import partial
from itertools import chain
from pathlib import Path
from typing import BinaryIO, Final, NamedTuple, TypeAlias

from pitloom.core.archive_member_names import (
    is_directory_name,
    normalize_member_name,
)
from pitloom.core.path_confine import (
    DanglingLinkError,
    LinkLoopError,
    LinkTooLongError,
    OutsideRootError,
)
from pitloom.core.path_probe import is_missing_errno
from pitloom.extract._beside import LeftFolderError
from pitloom.extract._license_outcomes import Unread, not_opened
from pitloom.messages import emit
from pitloom.messages.files import (
    FILE_UNREADABLE_OUTSIDE_MODEL,
    OUTSIDE_MODEL_LINE,
    warn_file_unreadable,
)

__all__ = [
    "ArchiveLinks",
    "Opener",
    "is_zip_link",
    "link_failure",
    "link_failures",
    "say_unread",
    "tar_links",
    "zip_links",
]

log = logging.getLogger(__name__)

#: Longest path followed, of a link's target or on the way to it: a system
#: that unpacks the archive takes no longer one (macOS; Linux takes 4096).
_PATH_MAX: Final = 1024
#: Most links followed from one: Linux takes more for a loop.
_LINKS_MAX: Final = 40
#: ``winerror`` of a loop of links, which Windows reports with no errno.
_WINDOWS_LOOP: Final = 1921


#: What opens a licence file, or raises the :class:`OSError` that says why not.
Opener: TypeAlias = Callable[[Path], BinaryIO]


def say_unread(
    failure: OSError, shown: str, key: str, *, licence_open: bool = False
) -> Unread:
    """Why the licence file *shown* was not read, which *failure* stopped: said
    in its one ``WARNING:`` (``file-unreadable``, or
    ``file-unreadable/outside-model`` for a link out of a model's folder), once
    per *key*, its path; *licence_open*: with what it does to the licence of the
    package or model, which is nothing where the file is outside."""
    if isinstance(failure, LeftFolderError):
        emit(
            log,
            FILE_UNREADABLE_OUTSIDE_MODEL,
            logging.WARNING,
            line=OUTSIDE_MODEL_LINE,
            once=f"outside-model:{key}",
            file=shown,
        )
        return not_opened(failure)
    warn_file_unreadable(
        log,
        failure,
        file=shown,
        use="for license files",
        once=f"license-unreadable:{key}",
        licence_open=licence_open,
    )
    return not_opened(failure)


def link_failure(path: str | os.PathLike[str]) -> OSError | None:
    """Why the symbolic link *path* leads to nothing that can be read;
    ``None`` when it leads to something, or is no link."""
    if not os.path.islink(path):
        return None
    try:
        os.stat(path)
    except OSError as exc:
        windows = getattr(exc, "winerror", None)
        if exc.errno == errno.ELOOP or windows == _WINDOWS_LOOP:
            return LinkLoopError()
        if is_missing_errno(exc):
            return DanglingLinkError()
        return exc
    return None


def link_failures(directory: Path) -> dict[str, OSError]:
    """The names right in *directory* that are such links, each with why
    (:func:`link_failure`); none when it cannot be listed."""
    try:
        names = os.listdir(directory)
    except OSError:
        return {}
    found = ((name, link_failure(os.path.join(directory, name))) for name in names)
    return {name: failure for name, failure in found if failure is not None}


class _Link(NamedTuple):
    """A link of an archive: what reads its target, at most a little past
    :data:`_PATH_MAX`; a hard link's is a member name."""

    read: Callable[[], str]
    is_hard: bool = False


class ArchiveLinks(NamedTuple):
    """The links of an archive by member name, and its directory members; *top*, of
    an sdist, is its project directory."""

    links: Mapping[str, _Link]
    directories: Collection[str]
    top: str = ""

    def follow(self, name: str, files: Collection[str]) -> str | None:
        """The one of *files*, the archive's, that the link *name* leads to, by
        any number of links; ``None`` when it leads to a directory. A file
        goes before a link of its name.

        Raises:
            OSError: It leads to neither (an
                :class:`~pitloom.core.path_confine.UnreadLinkError`), or out of
                the archive, or to no member out of *top* (an
                :class:`~pitloom.core.path_confine.OutsideRootError`).
        """
        done: list[str] = []
        todo = name.split("/")[::-1]
        followed = 0
        while todo:
            part = todo.pop()
            if part == "..":
                if not done:
                    raise OutsideRootError
                if "/".join(done) in files:
                    raise DanglingLinkError
                done.pop()
                continue
            here = "/".join([*done, part])
            if len(here) > _PATH_MAX:
                raise LinkTooLongError
            link = None if here in files else self.links.get(here)
            if link is None:
                done.append(part)
                continue
            followed += 1
            if followed > _LINKS_MAX:
                raise LinkLoopError
            target = _checked(link.read())
            done = [] if link.is_hard else done
            todo += [one for one in reversed(target.split("/")) if one not in ("", ".")]
        return self._ending("/".join(done), files)

    def _ending(self, end: str, files: Collection[str]) -> str | None:
        """*end*, a path no link is left in, when it is one of *files*; ``None``
        for a directory; else as :meth:`follow`."""
        if end in files:
            return end
        within = f"{end}/" if end else ""
        held = chain(files, self.links)
        if end in self.directories or any(one.startswith(within) for one in held):
            return None
        if self.top and not end.startswith(f"{self.top}/"):
            raise OutsideRootError
        raise DanglingLinkError


def _checked(target: str) -> str:
    """*target* of a link of an archive, when it can lead to a member.

    Raises:
        OSError: As :meth:`ArchiveLinks.follow`: it is empty, too long or
            absolute."""
    if not target:
        raise DanglingLinkError
    if len(target) > _PATH_MAX:
        raise LinkTooLongError
    if target.startswith("/"):
        raise OutsideRootError
    return target


def tar_links(tf: tarfile.TarFile) -> ArchiveLinks:
    """The links of the archive *tf*, symbolic and hard."""
    links: dict[str, _Link] = {}
    directories: set[str] = set()
    for member in tf.getmembers():
        name = normalize_member_name(member.name).name
        if member.issym() or member.islnk():
            links[name] = _Link(partial(str, member.linkname), member.islnk())
        elif member.isdir():
            directories.add(name)
    return ArchiveLinks(links, directories)


def is_zip_link(info: zipfile.ZipInfo) -> bool:
    """Whether the ZIP member *info* is a symbolic link, by its Unix mode."""
    return stat.S_ISLNK(info.external_attr >> 16)


def zip_links(zf: zipfile.ZipFile) -> ArchiveLinks:
    """The symbolic links of the ZIP archive *zf*: a link's data is its
    target."""

    def read(info: zipfile.ZipInfo) -> str:
        with zf.open(info) as fh:
            return fh.read(_PATH_MAX + 1).decode("utf-8", "replace")

    links: dict[str, _Link] = {}
    directories: set[str] = set()
    for info in zf.infolist():
        name = normalize_member_name(info.orig_filename).name
        if is_zip_link(info):
            links[name] = _Link(partial(read, info))
        elif is_directory_name(info.orig_filename):
            directories.add(name)
    return ArchiveLinks(links, directories)
