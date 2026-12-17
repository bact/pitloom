# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A file beside a model file, or in a model directory: how messages name
it (:func:`shown_beside`, :func:`shown_from_parent`) and its opening as a
regular file, confined to a Git URL's clone (:func:`open_regular`).

See also: :mod:`pitloom.extract._model_directory_walk` and
:mod:`pitloom.extract._model_evidence` (the readers).
"""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import BinaryIO

from pitloom.core.clone_mark import in_remote_clone, remote_clone_root
from pitloom.core.path_confine import (
    NotRegularFileError,
    open_inside,
    open_nonblocking,
)

__all__ = ["open_regular", "shown_beside", "shown_from_parent"]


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
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise NotRegularFileError
    # pylint: disable-next=consider-using-with
    handle = open(path, "rb", opener=open_nonblocking)  # closed by the caller
    if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
        handle.close()
        raise NotRegularFileError  # replaced since the look
    return handle
