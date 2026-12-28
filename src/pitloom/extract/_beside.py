# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A file beside a model file, or in a model directory: how messages name
it (:func:`shown_beside`, :func:`shown_from_parent`), its opening as a
regular file, confined to a Git URL's clone or to the model's folder
(:func:`open_regular`), and whether a link to it leaves the model's folder
(:func:`link_leaves`).

**A link is followed only where it stays.** A symbolic link among a
model's files is hashed, or read, only when its file resolves inside the
model's folder (a model directory, or the folder of a model file) or inside
the one cache layout Pitloom knows: a Hugging Face hub cache, whose
``<repo>/snapshots/<revision>/`` links into ``<repo>/blobs/``
(:func:`hub_cache_blobs`), where the repository folder and its ``blobs``
are the cache's own, no links (:func:`in_linked_hub` tells a link into a
linked one). Any other link would let a hostile folder have Pitloom
confirm the content of a file the user can read. The check is made again
on the file opened, bound by the model's folder, so a link swapped
between the two, or a directory on the path swapped for one, is
refused.
A hard link cannot be told from the file it names (one inode, no target):
it is read as the folder's own.

See also: :mod:`pitloom.extract._model_directory_walk` and
:mod:`pitloom.extract._model_evidence` (the readers).
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path, PurePath
from typing import BinaryIO, Final

from pitloom.core.clone_mark import in_remote_clone, remote_clone_root
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_confine import (
    OutsideRootError,
    is_inside,
    open_inside,
    open_regular_file,
)

__all__ = [
    "HUB_REPO_PREFIXES",
    "LeftFolderError",
    "folder_shown",
    "hub_cache_blobs",
    "in_linked_hub",
    "link_leaves",
    "open_regular",
    "read_head",
    "shown_beside",
    "shown_from_parent",
    "shown_in",
]

#: How a Hugging Face hub cache names the folder of one repository
#: (``models--org--name``), by its kind.
HUB_REPO_PREFIXES: Final = ("models--", "datasets--", "spaces--")


def shown_beside(shown: str, name: str) -> str:
    """*name* in the directory of the model file named *shown*, as messages
    name the model (a separator of this system's kept as written)."""
    cut = max(shown.rfind(sep) for sep in ("/", os.sep, os.altsep) if sep)
    return shown[: cut + 1] + name


def folder_shown(shown: str) -> str:
    """How a line names the folder of the file named *shown*: as the user
    named it, ``.`` for none."""
    return shown_beside(shown, "").rstrip("/\\") or "."


def shown_in(prefix: str, name: str) -> str:
    """*name* under *prefix*, how messages name a model folder, joined by
    ``/`` (none: *name* alone): the POSIX path *name* of a file of a model
    directory, or a file in a folder, as a line names it."""
    return f"{prefix}/{name}" if prefix else name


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


class LeftFolderError(OutsideRootError):
    """The file opened through a link is out of the model's folder (and
    out of the hub cache blobs a snapshot may lead into): what
    :func:`open_regular` raises when a link was swapped since
    :func:`link_leaves` asked it."""


def open_regular(path: Path, *, folder: Path | None = None) -> BinaryIO:
    """*path* opened for binary reading when it is a regular file: a FIFO
    opens without waiting for a writer and, like a directory or a device,
    is refused before any read. In a Git URL's clone, through
    :func:`~pitloom.core.path_confine.open_inside` (the clone, or the
    file's directory when its root is not known, is the bound). Elsewhere,
    with *folder* (the model's folder), through
    :func:`~pitloom.core.path_confine.open_inside` too, bound by where
    :func:`link_leaves` lets the file be: a link's own target in *folder*,
    else in the hub cache blobs (:func:`hub_cache_blobs`); any other file
    in *folder*, so a directory on its path swapped for a link out is
    refused too. The check is made on the file opened, so a link swapped
    since it was asked is refused, not followed out.

    Raises:
        NotRegularFileError: It is no regular file.
        LeftFolderError: With *folder*, it leads out of it.
        OutsideRootError: In a clone, it leads out of it.
        OSError: It cannot be looked at or opened.
    """
    if in_remote_clone():
        root = remote_clone_root()
        return open_inside(path, path.parent if root is None else Path(root))
    if folder is None:
        return open_regular_file(path)
    bound = _bound(path, folder) if os.path.islink(path) else folder
    if bound is None:
        raise LeftFolderError
    try:
        return open_inside(path, Path(bound))
    except OutsideRootError as exc:
        raise LeftFolderError from exc


def read_head(
    path: Path,
    limit: int,
    folder: Path,
    *,
    failed: Callable[[OSError], None] | None = None,
) -> bytes | None:
    """At most *limit* bytes of the regular file *path* of the model whose
    folder is *folder* (:func:`open_regular`), else ``None``, quietly:
    absent, no regular file, unreadable, out of a Git URL's clone, or a
    link out of *folder* (:func:`link_leaves`, asked before any byte, so
    nothing is said of a file outside it, not even its size). *failed*, when
    given, is called with the error of the read."""
    if link_leaves(path, folder):
        return None
    try:
        with open_regular(path, folder=folder) as handle:
            return handle.read(limit)
    except OSError as exc:
        if failed is not None:
            failed(exc)
        return None


def _hub_repo(folder: PurePath) -> PurePath | None:
    """The repository folder of the hub cache snapshot *folder* is, or is
    in, by name only: ``<repo>/snapshots/<revision>/...`` with ``<repo>``
    named as the cache names a repository (:data:`HUB_REPO_PREFIXES`)."""
    for ancestor in (folder, *folder.parents):
        repo = ancestor.parent
        if ancestor.name == "snapshots" and repo.name.startswith(HUB_REPO_PREFIXES):
            return repo
    return None


def _same(one: str, other: str) -> bool:
    """Whether the real paths *one* and *other* are spelt alike (case
    folded where the system folds it)."""
    return os.path.normcase(one) == os.path.normcase(other)


def _hub_blobs(folder: Path) -> tuple[PurePath, bool] | None:
    """The real ``blobs`` folder of the Hugging Face hub cache repository
    whose snapshot *folder* is, or is in (:func:`_hub_repo`: as spelt,
    else resolved), and whether the repository folder and its ``blobs``
    are the cache's own: real directories where they are named, neither a
    link nor a junction (the cache makes neither); ``None`` for a folder
    in no hub cache layout.

    Raises:
        OSError: A path cannot be resolved (a link loop on Windows).
        ValueError: A path holds a NUL.
    """
    repo = _hub_repo(PurePath(os.path.abspath(folder)))
    if repo is None:
        repo = _hub_repo(PurePath(os.path.realpath(folder)))
    if repo is None:
        return None
    real_repo = os.path.realpath(repo)
    real_blobs = os.path.realpath(repo / "blobs")
    own = _same(
        real_repo, os.path.join(os.path.realpath(repo.parent), repo.name)
    ) and _same(real_blobs, os.path.join(real_repo, "blobs"))
    return PurePath(real_blobs), own


def hub_cache_blobs(folder: Path) -> PurePath | None:
    """The real ``blobs`` folder of the Hugging Face hub cache repository
    whose snapshot *folder* is, or is in, when the repository folder and
    its ``blobs`` are the cache's own (:func:`_hub_blobs`). ``None`` for
    any other folder: a ``blobs`` or repository that leads elsewhere would
    let a snapshot's links reach any file there.

    Raises:
        OSError: A path cannot be resolved (a link loop on Windows).
        ValueError: A path holds a NUL.
    """
    found = _hub_blobs(folder)
    return found[0] if found is not None and found[1] else None


def in_linked_hub(path: Path, folder: Path) -> bool:
    """Whether the link *path* leads into the ``blobs`` of the hub cache
    repository *folder* is a snapshot of, where that repository folder or
    its ``blobs`` is itself a link (:func:`_hub_blobs`): a cache reached
    through a link, whose snapshot links :func:`link_leaves` takes as links
    out. ``False`` when a path cannot be resolved."""
    try:
        found = _hub_blobs(folder)
        if found is None or found[1]:
            return False
        return is_inside(PurePath(os.path.realpath(path)), found[0])
    except (OSError, ValueError) as exc:  # unresolvable; a NUL
        reraise_internal(exc)
        return False


def _bound(path: Path, folder: Path) -> PurePath | None:
    """Where the file of the link *path* may be read: *folder* (resolved)
    when it is inside it, else the hub cache blobs that hold it
    (:func:`hub_cache_blobs`); ``None`` when it is in neither.

    Raises:
        OSError: A path cannot be resolved.
        ValueError: A path holds a NUL.
    """
    target = PurePath(os.path.realpath(path))
    root = PurePath(os.path.realpath(folder))
    if is_inside(target, root):
        return root
    blobs = hub_cache_blobs(folder)
    return blobs if blobs is not None and is_inside(target, blobs) else None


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
        if in_remote_clone():
            clone = remote_clone_root()
            target = PurePath(os.path.realpath(path))
            if clone is not None and not is_inside(
                target, PurePath(os.path.realpath(clone))
            ):
                return False  # out of the clone: open_regular says it
        return _bound(path, folder) is None
    except (OSError, ValueError) as exc:  # unresolvable; a NUL
        reraise_internal(exc)
        return True
