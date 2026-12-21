# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A file beside a model file, or in a model directory: how messages name
it (:func:`shown_beside`, :func:`shown_from_parent`), its opening as a
regular file, confined to a Git URL's clone (:func:`open_regular`), and
whether a link to it leaves the model's folder (:func:`link_leaves`).

**A link is followed only where it stays.** A symbolic link among a
model's files is hashed, or read, only when its file resolves inside the
model's folder (a model directory, or the folder of a model file) or inside
the one cache layout Pitloom knows: a Hugging Face hub cache, whose
``<repo>/snapshots/<revision>/`` links into ``<repo>/blobs/``
(:func:`hub_cache_blobs`). Any other link would let a hostile folder have
Pitloom confirm the content of a file the user can read.

See also: :mod:`pitloom.extract._model_directory_walk` and
:mod:`pitloom.extract._model_evidence` (the readers).
"""

from __future__ import annotations

import os
from pathlib import Path, PurePath
from typing import BinaryIO, Final

from pitloom.core.clone_mark import in_remote_clone, remote_clone_root
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_confine import is_inside, open_inside, open_regular_file

__all__ = [
    "HUB_REPO_PREFIXES",
    "hub_cache_blobs",
    "link_leaves",
    "open_regular",
    "shown_beside",
    "shown_from_parent",
]

#: How a Hugging Face hub cache names the folder of one repository
#: (``models--org--name``), by its kind.
HUB_REPO_PREFIXES: Final = ("models--", "datasets--", "spaces--")


def shown_beside(shown: str, name: str) -> str:
    """*name* in the directory of the model file named *shown*, as messages
    name the model (a separator of this system's kept as written)."""
    cut = max(shown.rfind(sep) for sep in ("/", os.sep, os.altsep) if sep)
    return shown[: cut + 1] + name


def shown_from_parent(shown: str, path: Path) -> str:
    """How messages name the model directory *path* (named *shown*) as an
    entry of its parent, so that a name beside it is said right
    (:func:`shown_beside`): *shown* less any
    separator at its end; when its last part is ``.`` or ``..`` (named from
    inside it), that and ``..`` on with the directory's own name
    (``.`` -> ``../x.mlpackage``)."""
    separators = "".join(sep for sep in ("/", os.sep, os.altsep) if sep)
    trimmed = shown.rstrip(separators)
    if not trimmed:
        return shown  # a root: its parent is itself
    last = trimmed[max(trimmed.rfind(sep) for sep in separators) + 1 :]
    if last not in (os.curdir, os.pardir):
        return trimmed
    base = os.pardir if trimmed == os.curdir else os.path.join(trimmed, os.pardir)
    return os.path.join(base, os.path.basename(os.path.abspath(path)))


def open_regular(path: Path) -> BinaryIO:
    """*path* opened for binary reading when it is a regular file: a FIFO
    opens without waiting for a writer and, like a directory or a device,
    is refused before any read. In a Git URL's clone, through
    :func:`~pitloom.core.path_confine.open_inside` (the clone, or the
    file's directory when its root is not known, is the bound).

    Raises:
        NotRegularFileError: It is no regular file.
        OutsideRootError: In a clone, it leads out of it.
        OSError: It cannot be looked at or opened.
    """
    if in_remote_clone():
        root = remote_clone_root()
        return open_inside(path, path.parent if root is None else Path(root))
    return open_regular_file(path)


def hub_cache_blobs(folder: PurePath) -> PurePath | None:
    """The ``blobs`` folder of the Hugging Face hub cache repository whose
    snapshot *folder* (resolved) is, or is in:
    ``<repo>/snapshots/<revision>/...`` with ``<repo>`` named as the cache
    names a repository (:data:`HUB_REPO_PREFIXES`); ``None`` for any
    other folder."""
    for ancestor in (folder, *folder.parents):
        repo = ancestor.parent
        if ancestor.name == "snapshots" and repo.name.startswith(HUB_REPO_PREFIXES):
            return repo / "blobs"
    return None


def link_leaves(path: Path, folder: Path) -> bool:
    """Whether *path* is a symbolic link whose file is neither inside
    *folder* nor in the ``blobs`` of the hub cache *folder* is a snapshot
    of (:func:`hub_cache_blobs`): each resolved (``os.path.realpath``),
    then compared by spelling, else by file identity
    (:func:`~pitloom.core.path_confine.is_inside`). A link that cannot be
    resolved leaves. A file that is no link never does: where it is was
    the producer's to say (a build's file list may place it anywhere). In a
    Git URL's clone a link out of the clone is left to :func:`open_regular`,
    which refuses it with the clone's own words."""
    if not os.path.islink(path):
        return False
    try:
        target = PurePath(os.path.realpath(path))
        root = PurePath(os.path.realpath(folder))
        clone = remote_clone_root() if in_remote_clone() else None
        if clone is not None and not is_inside(
            target, PurePath(os.path.realpath(clone))
        ):
            return False  # out of the clone: open_regular says it
    except (OSError, ValueError) as exc:  # unresolvable; a NUL
        reraise_internal(exc)
        return True
    if is_inside(target, root):
        return False
    blobs = hub_cache_blobs(root)
    return blobs is None or not is_inside(target, blobs)
