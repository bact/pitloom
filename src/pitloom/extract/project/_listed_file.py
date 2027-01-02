# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The bytes of a file that a project's settings name for a value, read only
inside the project and under a cap, and whether a build backend may read one.

It imports little: the process that lists a project's files uses it
(:mod:`pitloom.core._discovery_child`).

See also: :mod:`pitloom.extract.project._setup_cfg_directives` (the values).
"""

from __future__ import annotations

import logging
from pathlib import Path

from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_confine import NotRegularFileError, open_inside
from pitloom.core.path_probe import is_missing_errno
from pitloom.logging_config import once_path
from pitloom.messages.files import Cap, warn_file_unreadable, warn_over_cap

__all__ = [
    "MAX_LISTED_FILE_BYTES",
    "listed_file_readable",
    "once_key",
    "read_listed_bytes",
    "version_files_inside",
    "warn_unread",
]

# The directives': one of their lines and one of these is said once for a file.
log = logging.getLogger("pitloom.extract.project._setup_cfg_directives")

#: Largest file a ``file:`` directive, or an ``attr:`` one's module, is read
#: from (``setup.cfg``, and the ``pyproject.toml`` dynamic version); a larger
#: one is skipped, warned.
MAX_LISTED_FILE_BYTES = 1024 * 1024


def read_listed_bytes(
    project_dir: Path, name: str, what: str, *, regular_only: bool = False
) -> tuple[bool, bytes | None]:
    """``(found, content)`` for the file *name* a directive lists, opened as
    written and only inside *project_dir*
    (:func:`~pitloom.core.path_confine.open_inside`). A missing one (a
    dangling symlink too) is ``(False, None)``, silently, as setuptools
    skips it; so is one that is no regular file, with *regular_only*. One
    that is not read (outside the project, not a regular
    file, no permission, over :data:`MAX_LISTED_FILE_BYTES`) is ``(True,
    None)`` with one ``WARNING:`` per file and *what* (e.g. ``"setup.cfg
    metadata.version"``) per process, since one run reads a project more
    than once, naming the file as written."""
    path = project_dir / name
    try:
        with open_inside(path, project_dir) as handle:
            raw = handle.read(MAX_LISTED_FILE_BYTES + 1)
    except OSError as exc:
        not_here = regular_only and isinstance(exc, NotRegularFileError)
        if not_here or is_missing_errno(exc):
            return False, None
        warn_unread(path, name, what, exc)
        return True, None
    except ValueError as error:
        reraise_internal(error)
        # An embedded NUL names no file; os.path.isfile is False too.
        return False, None
    if len(raw) > MAX_LISTED_FILE_BYTES:
        cap = Cap(MAX_LISTED_FILE_BYTES, "byte", "file-directive")
        once = once_key(path, what)
        outcome = f"skipped for {what}"
        warn_over_cap(log, cap, name, outcome, once=True, key=once)
        return True, None
    return True, raw


def once_key(path: Path, what: str) -> str:
    return f"setup-cfg-file:{once_path(path)}\x00{what}"


def warn_unread(path: Path, name: str, what: str, exc: Exception) -> None:
    """One ``file-unreadable`` ``WARNING:`` per *path* and *what*, per
    process, that the listed file *name* was not read for *what* (*exc*:
    outside the project, not UTF-8, or the file's own failure)."""
    warn_file_unreadable(log, exc, file=name, field=what, once=once_key(path, what))


def listed_file_readable(project_dir: Path, name: str, what: str) -> bool:
    """Whether a build backend may read the file *name* (a dynamic
    version's source) for *what*: missing (the backend reports that), or
    inside *project_dir*, a regular file and within
    :data:`MAX_LISTED_FILE_BYTES` (:func:`read_listed_bytes`, which warns
    otherwise). Its encoding is the backend's to read (PEP 263)."""
    found, raw = read_listed_bytes(project_dir, name, what)
    return not found or raw is not None


def version_files_inside(files: list[Path], project_dir: Path) -> bool:
    """Whether flit-core may read each of *files* (under *project_dir*,
    named relative to it): none that exists is outside it, not a regular
    file or over the cap
    (:func:`listed_file_readable`, which warns about it); flit-core decodes
    them itself (PEP 263)."""
    return all(
        listed_file_readable(
            project_dir, path.relative_to(project_dir).as_posix(), "tool.flit.module"
        )
        for path in files
    )
