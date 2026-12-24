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
from pathlib import PurePath
from typing import NamedTuple

from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_below import anchored, below_root, nfc, on_disk_parts

__all__ = [
    "SourceNames",
    "single_file_names",
    "single_file_root",
    "single_file_source",
    "label_names",
    "listed_names",
    "source_names",
    "source_path",
]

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


def _last_part(path: PurePath) -> str:
    """The file name of *path* (``..`` already collapsed), or
    :data:`NAMELESS` when it has none (a root) or only a parent step."""
    name = path.name
    return NAMELESS if name in ("", ".", "..") else name


class SourceNames(NamedTuple):
    """How provenance names a file on disk: *label*, its ``Source`` (NFC),
    and *listed*, the same path as the directories list it, ``None`` when
    that is the label (``Listed`` is written only when it differs)."""

    label: str
    listed: str | None = None


def listed_names(listed: str) -> SourceNames:
    """The names of a file on disk whose path, as the directories list it,
    is *listed* already (no look at the disk)."""
    label = nfc(listed)
    return SourceNames(label, None if listed == label else listed)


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


def source_names(path: str | os.PathLike[str], root: PurePath | None) -> SourceNames:
    """*path* as a provenance ``Source`` names it, with its listed form
    when that differs (:class:`SourceNames`). Never raises.

    The label is NFC. Below *root* (or *root* itself: :data:`NAMELESS`):
    the parts below it, each spelt as its directory lists it, joined with
    ``/``. A *path* with a ``..`` part is first resolved as the OS opens
    it (:func:`_opened`: on POSIX a ``..`` after a symbolic link leaves
    the link's target, on Windows the link's own directory), so the file
    named is the file read. The root is then matched as an ID registry path key matches
    its own (:func:`~pitloom.core.path_below.below_root`): *path* made
    absolute from the current directory, the root found by spelling or by
    file identity, else through ``os.path.realpath``. Anywhere else
    (another drive or share, a ``..`` leaving the root, no *root*): the
    file's name alone, as its directory lists it.
    """
    path = _opened(path)
    found = None if root is None else below_root(root, path)
    if found is not None:
        ancestor, parts = found
        return listed_names("/".join(on_disk_parts(ancestor, parts)) or NAMELESS)
    lexical = anchored(path)
    if lexical is None:  # relative, and no current directory to take it from
        return listed_names(_last_part(PurePath(os.path.normpath(path))))
    name = _last_part(lexical)
    if name == NAMELESS:
        return SourceNames(name)
    return listed_names(on_disk_parts(lexical.parent, (name,))[0])


def label_names(
    label: str, path: str | os.PathLike[str], root: PurePath | None
) -> SourceNames:
    """*label*, the name a writer already gives the file at *path*, in
    NFC, with the listed form :func:`source_names` finds for *path* below
    *root* when that is the listed form of this very label. An ASCII
    label is its own NFC and listed form: the disk is not asked. A label
    that names the file another way (a typed letter case, a link) has no
    listed form of its own."""
    if label.isascii():
        return SourceNames(label)
    composed = nfc(label)
    names = source_names(path, root)
    return SourceNames(composed, names.listed if names.label == composed else None)


def source_path(path: str | os.PathLike[str], root: PurePath | None) -> str:
    """The label of :func:`source_names`: *path* as a ``Source`` names
    it, in NFC."""
    return source_names(path, root).label


def single_file_names(path: str | os.PathLike[str]) -> SourceNames:
    """:func:`source_names` of a file given with no project directory,
    from :func:`single_file_root`."""
    return source_names(path, single_file_root())


def single_file_source(path: str | os.PathLike[str]) -> str:
    """:func:`source_path` of a file given with no project directory, from
    :func:`single_file_root`."""
    return source_path(path, single_file_root())
