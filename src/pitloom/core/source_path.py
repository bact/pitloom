# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How provenance names a file read from disk: by its path below a root
directory, ``/``-separated, else by its file name alone. Never an absolute
or OS-native path, never a ``..``, never empty.

The path is judged and split as a path object, never by editing text: on
POSIX a backslash is part of a file name and stays. The provenance escape
(:mod:`pitloom.core.provenance`) applies to the result, after this.

See also: :mod:`pitloom.core.path_below` (the mechanism, shared with the ID
registry's path keys) and
:func:`pitloom.core.project.project_relative_or_fallback` (a file whose
project-relative path the caller already holds).
"""

from __future__ import annotations

import os
import unicodedata
from pathlib import PurePath

from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_below import anchored, below_root, on_disk_parts

__all__ = ["single_file_root", "single_file_source", "source_path"]

#: What names a path with no last part (a drive or share root, ``/``) or
#: the root directory itself; a ``Source`` is never empty.
NAMELESS = "."


def single_file_root() -> PurePath | None:
    """The root a file is named from when the caller gave one file and no
    project directory (a library call): the current directory; ``None``
    (the file's name alone) when that was deleted."""
    try:
        return PurePath(os.getcwd())
    except OSError:
        return None


def _nfc(text: str) -> str:
    """The text of a ``Source`` for the path *text*: in Unicode
    normalisation form C, as an ID registry path key is, so one file has
    one name on every file system. A lone surrogate (an undecodable byte
    of a name) stays as it is."""
    return unicodedata.normalize("NFC", text)


def _last_part(path: PurePath) -> str:
    """The file name of *path* (``..`` already collapsed), or
    :data:`NAMELESS` when it has none (a root) or only a parent step."""
    name = path.name
    return NAMELESS if name in ("", ".", "..") else name


#: Whether the OS collapses a ``..`` in the text of a path before it opens
#: it, so ``in\\lnk\\..\\x`` is ``in\\x`` whatever ``lnk`` links to (Win32).
#: POSIX walks the path: a ``..`` after a symbolic link is the parent of
#: the link's target.
_LEXICAL_PARENT = os.name == "nt"

#: A Win32 path with this prefix is not normalised by the OS: handled as
#: a walked path.
_VERBATIM = "\\\\?\\"


def _opened(path: str | os.PathLike[str]) -> str | os.PathLike[str]:
    """*path* with its ``..`` parts taken as the OS takes them when it
    opens the file: collapsed in the text where the OS does that
    (:data:`_LEXICAL_PARENT`), else resolved through symbolic links
    (``os.path.realpath``); as given with no ``..`` part, or when it
    cannot be resolved (a NUL, no current directory)."""
    if ".." not in PurePath(path).parts:
        return path
    if _LEXICAL_PARENT and not os.fspath(path).startswith(_VERBATIM):
        return os.path.normpath(path)
    try:
        return os.path.realpath(path)
    except (OSError, ValueError) as exc:
        reraise_internal(exc)
        return path


def source_path(path: str | os.PathLike[str], root: PurePath | None) -> str:
    """*path* as a provenance ``Source`` names it. Never raises.

    The text is NFC. Below *root* (or *root* itself: :data:`NAMELESS`):
    the parts below it, each spelt as its directory lists it, joined with
    ``/``. A *path* with a ``..`` part is first resolved as the OS opens
    it (:func:`_opened`: on POSIX a ``..`` after a symbolic link leaves
    the link's target, on Windows the link's own directory), so the file
    named is the file read. The root is then matched as an ID registry path key matches
    its own (:func:`~pitloom.core.path_below.below_root`): *path* made
    absolute from the current directory, the root found by spelling or by
    file identity, else through ``os.path.realpath``. Anywhere else
    (another drive or share, a ``..`` leaving the root, no *root*): the
    file's name alone.
    """
    path = _opened(path)
    found = None if root is None else below_root(root, path)
    if found is not None:
        ancestor, parts = found
        return _nfc("/".join(on_disk_parts(ancestor, parts)) or NAMELESS)
    lexical = anchored(path)
    if lexical is None:  # relative, and no current directory to take it from
        lexical = PurePath(os.path.normpath(path))
    return _nfc(_last_part(lexical))


def single_file_source(path: str | os.PathLike[str]) -> str:
    """:func:`source_path` of a file given with no project directory, from
    :func:`single_file_root`."""
    return source_path(path, single_file_root())
