# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The mark of the reads of a temporary clone of a remote repository: whether
the run is within one (:func:`in_remote_clone`), the clone's root
(:func:`remote_clone_root`), nothing out of which is read, the
repository's URL as a source outcome names it (:func:`remote_clone_url`),
its name (:func:`remote_clone_name`) and a file's path in it
(:func:`clone_path`).

The mark is a stack of open blocks in a context variable: a block left out
of order (enter A, enter B, leave A) removes its own entry only, so the
block still open stays marked, with its own root. The mark belongs to the
calling thread's context alone.

See also: :mod:`pitloom.core.path_confine` (the reads it confines),
:mod:`pitloom.core.lfs_pointer` (the advice for a pointer left unread).
"""

from __future__ import annotations

import contextlib
import contextvars
import os
from collections.abc import Iterator
from pathlib import PurePath
from typing import Final
from urllib.parse import urlsplit

from pitloom.core.url_masking import split_userinfo, strip_secret_params

__all__ = [
    "clone_path",
    "in_remote_clone",
    "path_inside",
    "reading_remote_clone",
    "remote_clone_name",
    "remote_clone_root",
    "remote_clone_trusted",
    "remote_clone_url",
    "repository_url",
]


class _Block:  # pylint: disable=too-few-public-methods
    """One open :func:`reading_remote_clone` block, known by identity."""

    __slots__ = ("root", "trust_model_files", "url")

    def __init__(
        self, root: str | None, trust_model_files: bool, url: str | None
    ) -> None:
        self.root = root
        self.trust_model_files = trust_model_files
        self.url = url


#: The open blocks, the last entered last.
_BLOCKS: Final[contextvars.ContextVar[tuple[_Block, ...]]] = contextvars.ContextVar(
    "pitloom_remote_clone_blocks", default=()
)


@contextlib.contextmanager
def reading_remote_clone(
    root: str | None = None,
    *,
    trust_model_files: bool = False,
    url: str | None = None,
) -> Iterator[None]:
    """Mark the reads within as those of a temporary clone whose root
    directory is *root* (``None``: not known), so the warning for a Git LFS
    pointer left unread tells the user to clone with Git LFS instead of to
    pull, and no file out of the clone is read (:func:`remote_clone_root`).
    With *trust_model_files* the user vouches for the clone's model files, so
    the model readers a hostile file could crash or hang are run on them
    (:func:`remote_clone_trusted`). *url* is the repository's URL
    (:func:`remote_clone_url`, without its user information). On exit, by
    any route and in any order, only this block's entry is removed."""
    shown = None
    if url is not None:
        shown = repository_url(url)
    block = _Block(root, trust_model_files, shown)
    _BLOCKS.set((*_BLOCKS.get(), block))
    try:
        yield
    finally:
        _BLOCKS.set(tuple(open_ for open_ in _BLOCKS.get() if open_ is not block))


def in_remote_clone() -> bool:
    """Whether the run is within :func:`reading_remote_clone`: it reads a
    temporary clone of a remote repository, whose files were downloaded."""
    return bool(_BLOCKS.get())


def remote_clone_root() -> str | None:
    """The root directory of the clone of the last entered
    :func:`reading_remote_clone` block still open, nothing out of which is
    read; ``None`` outside one, or when not known (the folder read is the
    bound then)."""
    blocks = _BLOCKS.get()
    return blocks[-1].root if blocks else None


def remote_clone_trusted() -> bool:
    """Whether the last entered :func:`reading_remote_clone` block still
    open was entered with *trust_model_files*; ``False`` outside one. Only
    the innermost block decides."""
    blocks = _BLOCKS.get()
    return blocks[-1].trust_model_files if blocks else False


def remote_clone_url() -> str | None:
    """The repository's URL of the last entered :func:`reading_remote_clone`
    block still open, without user information or a secret parameter's
    value: the ``Container`` of a source outcome of its files; ``None``
    outside one, or when not given."""
    blocks = _BLOCKS.get()
    if not blocks:
        return None
    return blocks[-1].url


#: Last path segments of a URL that name no repository: empty, the
#: directory itself, its parent, and a non-bare repository's ``.git``.
_NO_NAME: Final = frozenset({"", ".", "..", ".git"})


def remote_clone_name() -> str | None:
    """The name of the repository of the last entered
    :func:`reading_remote_clone` block still open: the last path segment of
    its URL, without ``.git``, which names what the clone's root directory
    would otherwise be named by, its temporary name; ``None`` outside one,
    or when its URL is not given, has no path, or ends in a segment that
    names no repository (``.``, ``..``, ``.git``, with or without a
    ``.git`` after it)."""
    url = remote_clone_url()
    if url is None:
        return None
    parts = [part for part in urlsplit(url).path.split("/") if part]
    if not parts or parts[-1] in _NO_NAME:
        return None
    name = parts[-1].removesuffix(".git")
    return None if name in _NO_NAME else name


def path_inside(root: PurePath, path: PurePath) -> str | None:
    """*path* relative to *root*, with ``/`` on every OS, both already
    lexically normal; ``None`` when *path* is not below *root*."""
    if not path.is_relative_to(root):
        return None
    return path.relative_to(root).as_posix()


def clone_path(path: str | os.PathLike[str]) -> str | None:
    """The path of the file or directory *path* in the repository a Git
    URL's temporary clone holds (the label of its source outcome; ``.`` for
    the clone's root); ``None`` outside a clone, or when the clone's root
    is not known or does not hold it. The paths are compared lexically
    first (``normpath``), resolved (``realpath``) only when that finds
    *path* outside the root (a root named through a link, such as ``/tmp``
    for ``/private/tmp``)."""
    root = remote_clone_root()
    if root is None:
        return None
    found = path_inside(
        PurePath(os.path.normpath(root)), PurePath(os.path.normpath(path))
    )
    if found is not None:
        return found
    return path_inside(
        PurePath(os.path.realpath(root)), PurePath(os.path.realpath(path))
    )


def repository_url(url: str) -> str:
    """*url* with its user information dropped
    (:func:`pitloom.core.url_masking.split_userinfo`, the rule the masker
    and the Git credential split share) and each secret parameter written as
    its name alone (:func:`pitloom.core.url_masking.strip_secret_params`)."""
    split = split_userinfo(url)
    if split is not None:
        url = split[0]
    return strip_secret_params(url)
