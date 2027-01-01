# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tell a genuinely missing path apart from a present-but-inaccessible one.

``Path.exists()``/``Path.is_file()`` cannot do this portably: on Python
3.10-3.13 they raise ``PermissionError``, on 3.14 they return ``False``
for it -- the same answer as for a missing path. Shared by fragment
presence checks (:mod:`pitloom.assemble.spdx3.fragments`,
``loom fragment list``) and the wheel file scan
(:mod:`pitloom.core._models_wheel`), so all three classify a ``stat()``
failure identically.

A present path that cannot be read or listed is reported through the
catalogue (:func:`pitloom.messages.files.warn_file_unreadable`,
:func:`pitloom.messages.file_discovery.warn_dir_unlistable`), which refuses
an absent one.
"""

from __future__ import annotations

import errno
import os
import stat
from collections.abc import Callable
from pathlib import Path, PurePath

from pitloom.core.internal_error import reraise_internal

__all__ = [
    "NAME_MAX_BYTES",
    "STAT_MISSING_ERRNOS",
    "STAT_MISSING_WINERRORS",
    "entry_is",
    "is_missing_errno",
    "is_regular_file",
    "is_special_file",
    "names_too_long_component",
    "stat_if_present",
]

#: errno values that mean "nothing is at this path" rather than a real
#: failure (POSIX), those Path.exists()/is_file() themselves treat so.
#: ENAMETOOLONG is not here: it counts as missing only for a component no
#: file system can hold (:func:`is_missing_errno`).
STAT_MISSING_ERRNOS = frozenset({errno.ENOENT, errno.ENOTDIR, errno.EBADF, errno.ELOOP})
#: Longest name (one path component) a file system holds, in bytes: the
#: common NAME_MAX (Linux, the BSDs, macOS APFS/HFS+ in practice), fixed
#: rather than asked of ``os.pathconf`` per directory.
NAME_MAX_BYTES = 255
#: Windows counterparts of the same errno set, per CPython's
#: pathlib._ignore_error().
STAT_MISSING_WINERRORS = frozenset({21, 123, 1921})


def is_missing_errno(exc: OSError) -> bool:
    """True when *exc* (raised by a ``stat()``/``exists()``-style call)
    represents a genuinely missing path, using the same errno (POSIX) or
    ``winerror`` (Windows) classification ``Path.exists()`` uses
    internally on Python 3.10-3.13, plus a name too long to exist
    (:func:`names_too_long_component`) -- any other ``OSError`` (e.g.
    permission denied, or ``ENAMETOOLONG`` for a whole path past
    PATH_MAX whose every name may exist) means the path is present but
    inaccessible, not missing.

    Checks both unconditionally (``or``, not "prefer winerror when set"):
    a real Windows ``FileNotFoundError`` carries *both* ``errno=ENOENT``
    and a ``winerror`` that ``STAT_MISSING_WINERRORS`` doesn't cover
    (winerror 2/3, not 21/123/1921) -- short-circuiting on ``winerror is
    not None`` would misclassify that as "not missing". Matches CPython's
    own ``pathlib._ignore_error()``:
    ``errno in _IGNORED_ERRNOS or winerror in _IGNORED_WINERRORS``.
    """
    return (
        exc.errno in STAT_MISSING_ERRNOS
        or getattr(exc, "winerror", None) in STAT_MISSING_WINERRORS
        or (exc.errno == errno.ENAMETOOLONG and names_too_long_component(exc))
    )


def names_too_long_component(exc: OSError) -> bool:
    """Whether a component of *exc*'s ``filename`` is longer than
    :data:`NAME_MAX_BYTES` once encoded: a name no file system holds, so
    nothing is there. ``False`` without a filename to read."""
    name = exc.filename
    if not isinstance(name, (str, bytes, os.PathLike)):
        return False
    parts = PurePath(os.fsdecode(name)).parts
    return any(len(os.fsencode(part)) > NAME_MAX_BYTES for part in parts)


def is_directory_error(exc: OSError, path: str | os.PathLike[str]) -> bool:
    """Whether *exc*, raised opening *path* to read it, says *path* is a
    directory: ``IsADirectoryError`` (POSIX), or ``PermissionError`` on a
    directory (Windows opens none, with ``EACCES``)."""
    return isinstance(exc, IsADirectoryError) or (
        isinstance(exc, PermissionError) and os.path.isdir(path)
    )


def stat_if_present(path: str | os.PathLike[str]) -> os.stat_result | None:
    """``os.stat(path)``, or ``None`` for a missing path (per
    :func:`is_missing_errno`); any other ``OSError`` (e.g.
    ``PermissionError`` for a file under a directory without search
    permission) raises, on every Python version."""
    try:
        return os.stat(path)
    except OSError as exc:
        if is_missing_errno(exc):
            return None
        raise


def entry_is(ask: Callable[..., bool], *, follow_symlinks: bool) -> bool:
    """What *ask*, the ``is_file`` or ``is_dir`` of an :class:`os.DirEntry`,
    answers: ``False`` for a link that leads nowhere, a loop included, which
    ``os.DirEntry`` itself raises for (it takes ``ENOENT`` alone as missing).
    Any other ``OSError`` raises."""
    try:
        return ask(follow_symlinks=follow_symlinks)
    except OSError as exc:
        if is_missing_errno(exc):
            return False
        raise


def is_regular_file(path: Path) -> bool:
    """``Path.is_file()``, except a genuine access failure raises (see
    :func:`stat_if_present`); ``False`` for a missing or non-regular path."""
    result = stat_if_present(path)
    return result is not None and stat.S_ISREG(result.st_mode)


def is_special_file(path: str | os.PathLike[str]) -> bool:
    """Whether *path* is neither a regular file nor a directory: a FIFO, a
    socket or a device, whose open or read may never end. ``False`` for a
    missing path, or one the system refuses to look at."""
    try:
        mode = os.stat(path).st_mode
    except (OSError, ValueError) as exc:  # ValueError: a NUL in it
        reraise_internal(exc)
        return False
    return not (stat.S_ISREG(mode) or stat.S_ISDIR(mode))
