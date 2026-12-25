# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file that is a symbolic link leading to no file: found in a
folder and among the members of an archive, and said
(``file-unreadable``). A path is there, so its text is not merely absent.

See also: :mod:`pitloom.extract._license_detect` (the files that are read)
and :mod:`pitloom.extract._license_file_name` (their names).
"""

from __future__ import annotations

import logging
import os
import posixpath
import stat
import tarfile
import zipfile
from collections.abc import Collection, Iterable, Mapping
from pathlib import Path, PurePosixPath

from pitloom.core.archive_member_names import ancestors, normalize_member_name
from pitloom.core.path_confine import DanglingLinkError
from pitloom.extract._license_file_name import pick_license_names
from pitloom.messages.files import warn_file_unreadable

__all__ = [
    "dangling_licences",
    "dangling_members",
    "say_dangling_link",
    "tar_links",
    "zip_links",
]

log = logging.getLogger(__name__)

#: Longest link target read of a ZIP member: a path, not a text.
_TARGET_MAX_BYTES = 4096
#: Most links followed from one: Linux takes more for a loop.
_STEPS_MAX = 40


def say_dangling_link(shown: str, key: str) -> None:
    """The one ``WARNING:`` (``file-unreadable``) that the licence file
    *shown* is a dangling link, once per *key*, its path."""
    warn_file_unreadable(
        log,
        DanglingLinkError(),
        file=shown,
        use="for license files",
        once=f"license-unreadable:{key}",
    )


def dangling_licences(folder: Path) -> list[str]:
    """The names of the licence files right in *folder* that are dangling
    links (:func:`~pitloom.extract._license_file_name.pick_license_names`).
    ``[]`` when it cannot be listed."""
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    paths = ((name, os.path.join(folder, name)) for name in names)
    # islink and exists never raise; exists follows the link
    dangling = (n for n, p in paths if os.path.islink(p) and not os.path.exists(p))
    return pick_license_names(dangling)


def tar_links(tf: tarfile.TarFile) -> dict[str, str]:
    """The links of the archive *tf*, by member name: where each leads, as a
    member name (one that leaves the archive keeps its ``..`` or ``/``)."""
    links: dict[str, str] = {}
    for member in tf.getmembers():
        name = normalize_member_name(member.name).name
        if member.issym():
            links[name] = _target(name, member.linkname)
        elif member.islnk():
            links[name] = normalize_member_name(member.linkname).name
    return links


def zip_links(
    zf: zipfile.ZipFile, members: Iterable[tuple[str, zipfile.ZipInfo]]
) -> dict[str, str]:
    """:func:`tar_links` for *members*, a name and its entry each, of the ZIP
    archive *zf*: a link's data is its target."""
    links: dict[str, str] = {}
    for name, info in members:
        if not stat.S_ISLNK(info.external_attr >> 16):
            continue
        with zf.open(info) as fh:
            target = fh.read(_TARGET_MAX_BYTES)
        links[name] = _target(name, target.decode("utf-8", "replace"))
    return links


def _target(name: str, link: str) -> str:
    """Where the symbolic *link* of the member *name* leads."""
    return posixpath.normpath(posixpath.join(posixpath.dirname(name), link))


def dangling_members(
    names: Iterable[str], links: Mapping[str, str], members: Collection[str]
) -> list[str]:
    """Those of *names*, licence files of an archive, that are among its *links*
    (:func:`tar_links`) and lead, by any number of links, to none of
    *members*, its files, nor to a directory of them."""
    linked = [name for name in names if name in links]
    held = {*members, *ancestors(members)} if linked else set()
    return [name for name in linked if _end_of(name, links) not in held]


def _end_of(name: str, links: Mapping[str, str]) -> str | None:
    """Where the link *name* leads in the end, a link above it followed too;
    ``None`` for a loop."""
    for _ in range(_STEPS_MAX):
        above = [name, *map(str, PurePosixPath(name).parents)]
        link = next((one for one in above if one in links), None)
        if link is None:
            return name
        name = posixpath.normpath(links[link] + name[len(link) :])
    return None
