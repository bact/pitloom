# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a path lies below a root directory, and how the file system
spells the parts below it: the one mechanism an ID registry path key
(:func:`pitloom.id_registry.keys.path_key`) and a provenance ``Source``
(:func:`pitloom.core.source_path.source_path`) share.

See also: :mod:`pitloom.core.path_confine` (the ancestor match, by spelling
or identity) and :mod:`pitloom.core.file_identity` (the on-disk name).
"""

from __future__ import annotations

import os
import unicodedata
from collections.abc import Callable
from pathlib import PurePath

from pitloom.core.file_identity import on_disk_name
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_confine import inside_ancestor

__all__ = ["Below", "anchored", "below", "below_root", "on_disk_parts"]

#: A path's ancestor that is the root, and the parts below it.
Below = tuple[PurePath, tuple[str, ...]]


def nfc(text: str) -> str:
    """*text*, a file's name or path, in Unicode normalisation form C: the
    one form of an ID registry path key, of a ``Source`` and of the name
    of an element for a file on disk, so one file has one name on every
    file system. A lone surrogate (an undecodable byte of a name) stays
    as it is."""
    return unicodedata.normalize("NFC", text)


def below(path: PurePath, root: PurePath) -> Below | None:
    """*path*'s ancestor that is *root* (by spelling or identity) and the
    parts below it; ``None`` outside *root* (another drive included)."""
    ancestor = inside_ancestor(path, root)
    return None if ancestor is None else (ancestor, path.relative_to(ancestor).parts)


def anchored(path: str | os.PathLike[str]) -> PurePath | None:
    """*path* made absolute from the current directory, ``..`` collapsed
    lexically (no symlink followed); ``None`` when *path* is relative and
    the current directory was deleted."""
    try:
        base = "" if PurePath(path).is_absolute() else os.getcwd()
    except OSError:  # the current directory was deleted
        return None
    return PurePath(os.path.normpath(os.path.join(base, path)))


def below_root(
    root: PurePath, path: str | os.PathLike[str], *, resolve: bool = True
) -> Below | None:
    """:func:`below` of *path* lexically (:func:`anchored`), else, with
    *resolve*, through ``os.path.realpath``. A relative *path* is taken from the current
    directory; ``None`` when that is deleted."""
    lexical = anchored(path)
    if lexical is None:
        return None
    found = below(lexical, root)
    if found is not None or not resolve:
        return found
    try:
        real = PurePath(os.path.realpath(lexical))
    except ValueError as exc:  # a NUL: no file to resolve
        reraise_internal(exc)
        return None
    return below(real, root)


def on_disk_parts(
    ancestor: PurePath,
    parts: tuple[str, ...],
    name_of: Callable[[str, str], str] = on_disk_name,
) -> list[str]:
    """*parts* below *ancestor*, each spelt as its directory lists it
    (*name_of*: :func:`~pitloom.core.file_identity.on_disk_name`, or a
    caller's own with its seams)."""
    directory, spelt = os.fspath(ancestor), []
    for part in parts:
        name = name_of(directory, part)
        spelt.append(name)
        directory = os.path.join(directory, name)
    return spelt
