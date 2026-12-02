# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether two paths are one file, by identity rather than by spelling."""

from __future__ import annotations

import os
import unicodedata
from collections.abc import Callable
from pathlib import PurePath

from pitloom.core.internal_error import reraise_internal

FileId = tuple[int, int]


def file_id(path: PurePath | str | int) -> FileId | None:
    """``(st_dev, st_ino)`` of *path*, or ``None`` when it cannot be stat()ed
    (an embedded NUL included) or has no identity: ``st_ino`` is unique
    only when non-zero (FAT/exFAT and some network shares report 0 for
    every file). An ``int`` is an open file descriptor, ``fstat()``ed: the
    file opened, whatever its path names now.

    Unlike a resolved path, it is the same for a hard link and for a name
    spelt in another letter case on a case-insensitive file system.
    """
    try:
        result = os.fstat(path) if isinstance(path, int) else os.stat(path)
    except (OSError, ValueError) as exc:
        reraise_internal(exc)
        return None
    return stat_id(result)


def stat_id(result: os.stat_result) -> FileId | None:
    """:func:`file_id` from a ``stat()`` result already in hand."""
    return (result.st_dev, result.st_ino) if result.st_ino else None


def fold_name(name: str) -> str:
    """*name* as a case-insensitive file system may compare it (NFC, case
    folded): only to choose the names worth an identity check, never a key."""
    return unicodedata.normalize("NFC", name).casefold()


def _listdir(directory: str) -> list[str]:
    """The names in *directory* (a seam for tests)."""
    return os.listdir(directory)


def on_disk_name(
    directory: str,
    name: str,
    listdir: Callable[[str], list[str]] | None = None,
    identity: Callable[[str], FileId | None] | None = None,
) -> str:
    """*name* in *directory* as the directory lists it: as given when
    listed so; else the first in sort order of the listed names that fold
    alike and are the same file (by identity); else as given (unlistable,
    missing, or no identity). Never raises.

    A name typed in another letter case on a case-insensitive file system
    is so spelt as the file is; a hard or symbolic link, listed under its
    own name, keeps it. *listdir* and *identity* replace ``os.listdir`` and
    :func:`file_id` (a caller's own seams for tests)."""
    same_file = identity or file_id
    try:
        names = (listdir or _listdir)(directory)
    except (OSError, ValueError) as exc:
        reraise_internal(exc)
        return name
    if name in names:
        return name
    wanted = same_file(os.path.join(directory, name))
    if wanted is None:
        return name
    folded = fold_name(name)
    same = sorted(
        listed
        for listed in names
        if fold_name(listed) == folded
        and same_file(os.path.join(directory, listed)) == wanted
    )
    return same[0] if same else name
