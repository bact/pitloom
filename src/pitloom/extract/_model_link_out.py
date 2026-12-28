# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a model's path lies through a link out of the folder that holds
it, and what is said of it: the first link out on a path, a reported
junction and one no system call reports (:func:`first_link_out`, fail
closed); a folder's or project's model file or model directory that is one,
not read as a model (:func:`candidate_out`, :func:`project_link_out`); a
directory's marker that is one (:func:`read_marker`); and the lines that
say each, once (``file-unreadable/outside-model``), or once per model for
a hub cache reached through a linked repository folder or ``blobs/``
(``file-unreadable/linked-hub-repo``).

See also: :mod:`pitloom.extract._beside` (the link check of one path) and
:mod:`pitloom.extract._model_directory_walk` (a model directory's files).
"""

from __future__ import annotations

import functools
import logging
import os
from collections.abc import Callable
from os.path import islink, realpath
from pathlib import Path, PurePath, PurePosixPath

from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.path_confine import is_inside
from pitloom.extract._beside import in_linked_hub, link_leaves, read_head, shown_in
from pitloom.extract._model_left_out import Cause, LeftOut
from pitloom.extract.ai_model.directory_formats import marker_format
from pitloom.logging_config import once_path
from pitloom.messages import CodedValueError, emit
from pitloom.messages.files import (
    FILE_UNREADABLE_LINKED_HUB_REPO,
    FILE_UNREADABLE_OUTSIDE_MODEL,
    LINKED_HUB_ERROR_LINE,
    OUTSIDE_MODEL_ERROR_LINE,
    OUTSIDE_MODEL_LINE,
    OUTSIDE_SCANNED_ERROR_LINE,
    OUTSIDE_SCANNED_LINE,
)

__all__ = [
    "candidate_out",
    "first_link_out",
    "is_junction",
    "isjunction",
    "placed_outside",
    "project_link_out",
    "read_marker",
    "say_linked_hub",
    "say_out",
    "say_outside",
]

# The model directory's: its lines are the directory's.
log = logging.getLogger("pitloom.extract._model_directory")

#: ``os.path.isjunction`` (Python 3.12), else ``None``: a junction is then
#: found by its real path.
# pylint: disable-next=invalid-name
isjunction: Callable[[str], bool] | None = getattr(os.path, "isjunction", None)


def is_junction(path: str, name: str, real_root: str) -> bool:
    """Whether the directory *path* (*name*, its POSIX path from a root
    whose real path, case-normalised, is *real_root*) is a Windows
    junction, which ``is_symlink()`` does not report: by
    ``os.path.isjunction`` (Python 3.12), else by its real path, which for
    any directory reached through no link is *real_root* joined with
    *name*."""
    # pylint: disable-next=not-callable
    if isjunction is not None and isjunction(path):
        return True
    expected = os.path.normcase(os.path.join(real_root, *name.split("/")))
    return os.path.normcase(realpath(path)) != expected


def say_outside(
    path: Path, file: str, *, scanned: bool = False, left_out: LeftOut | None = None
) -> None:
    """Say, once per run for *path* (*file* in a line), that it is a link
    out of the model's directory, not read (``file-unreadable/outside-model``);
    with *scanned*, a model file or model directory of a directory or project
    scanned that is not read as a model. Whichever reader meets the link
    first says it: a project's scan meets a file of a model as a candidate
    before its model lists it. Held in *left_out*, when given, until a
    folder's read knows whether it has a model."""
    key = f"outside-model:{once_path(path)}"
    warn = functools.partial(
        emit,
        log,
        FILE_UNREADABLE_OUTSIDE_MODEL,
        logging.WARNING,
        line=OUTSIDE_SCANNED_LINE if scanned else OUTSIDE_MODEL_LINE,
        once=key,
        file=file,
    )
    if left_out is None:
        warn()
        return
    error = functools.partial(
        CodedValueError,
        FILE_UNREADABLE_OUTSIDE_MODEL,
        line=OUTSIDE_SCANNED_ERROR_LINE if scanned else OUTSIDE_MODEL_ERROR_LINE,
        file=file,
    )
    left_out.add(key, Cause(file, False, warn, error))


def say_linked_hub(folder: Path, shown: str, left_out: LeftOut | None = None) -> None:
    """Say, in one ``WARNING:`` per model folder *folder* (named *shown*),
    that it is a snapshot of a hub cache repository reached through a link
    (``file-unreadable/linked-hub-repo``): its files that link into that
    cache's ``blobs`` are not hashed, none said on its own
    (:func:`~pitloom.extract._beside.in_linked_hub`). *left_out*: as for
    :func:`say_outside`."""
    key = f"linked-hub-repo:{os.path.normcase(os.path.abspath(folder))}"
    warn = functools.partial(
        emit,
        log,
        FILE_UNREADABLE_LINKED_HUB_REPO,
        logging.WARNING,
        once=key,
        dir=shown,
    )
    if left_out is None:
        warn()
        return
    error = functools.partial(
        CodedValueError,
        FILE_UNREADABLE_LINKED_HUB_REPO,
        line=LINKED_HUB_ERROR_LINE,
        dir=shown,
    )
    left_out.add(key, Cause(shown, False, warn, error))


def say_out(
    path: Path,
    folder: Path,
    said: tuple[str, str],
    left_out: LeftOut | None = None,
) -> None:
    """Say that the link *path* leads out of *folder*: *said* is how a line
    names the link and *folder*. Into the ``blobs`` of a linked hub cache
    repository, once for *folder* (:func:`say_linked_hub`); else one
    ``WARNING:`` for the link (:func:`say_outside`); *left_out*: as there."""
    if in_linked_hub(path, folder):
        say_linked_hub(folder, said[1], left_out)
    else:
        say_outside(path, said[0], left_out=left_out)


def first_link_out(directory: Path, name: str) -> str | None:
    """The first of the POSIX path *name* (from *directory*) and its
    ancestors below *directory*, from the top, that is a link out of it
    (:func:`~pitloom.extract._beside.link_leaves`) or a junction out of it,
    as a path from it; else ``None``. Only a path whose real path is out
    of *directory* is asked part by part. When no part reported as a link
    or a junction explains that (a junction the system does not report,
    before Python 3.12), the shortest part that resolves out is taken as
    one out: fail closed. Only a link into the hub cache's ``blobs``
    explains it."""
    parts = name.split("/")
    if not _resolves_out(directory, parts):
        return None
    explained = False
    for end in range(1, len(parts) + 1):
        path = directory.joinpath(*parts[:end])
        if islink(path):
            if link_leaves(path, directory):
                return "/".join(parts[:end])
            explained = explained or _resolves_out(directory, parts[:end])
        # pylint: disable-next=not-callable
        elif isjunction is not None and isjunction(os.fspath(path)):
            if _resolves_out(directory, parts[:end]):
                return "/".join(parts[:end])
    if explained:
        return None
    end = next(
        end for end in range(1, len(parts) + 1) if _resolves_out(directory, parts[:end])
    )
    return "/".join(parts[:end])


def _resolves_out(directory: Path, parts: list[str]) -> bool:
    """Whether the file at *parts* below *directory* resolves out of it
    (the one real path asked first, before each part is)."""
    target = os.path.realpath(directory.joinpath(*parts))
    return not is_inside(PurePath(target), PurePath(os.path.realpath(directory)))


def candidate_out(
    folder: Path,
    name: str,
    shown: str,
    where: str,
    left_out: LeftOut | None = None,
) -> bool:
    """Whether the model file or model directory *name* (a POSIX path from
    the *folder* scanned, named *shown*; *folder* named *where*) lies
    through a link out of *folder* (:func:`first_link_out`): it is then not
    read as a model, said once per link, by its own name: into a linked
    hub cache's ``blobs``, once for *folder* (:func:`say_linked_hub`);
    else one ``WARNING:`` (``file-unreadable/outside-model``). Never in a
    Git URL's clone, where no link is followed. *left_out*: as for
    :func:`say_outside`."""
    if in_remote_clone():
        return False
    link = first_link_out(folder, name)
    if link is None:
        return False
    path = folder.joinpath(*link.split("/"))
    if in_linked_hub(path, folder):
        say_linked_hub(folder, where, left_out)
        return True
    named = shown if link == name else shown_in(where, link)
    say_outside(path, named, scanned=True, left_out=left_out)
    return True


def read_marker(
    path: Path,
    limit: int,
    folder: Path,
    shown: str,
    left_out: LeftOut | None = None,
) -> bytes | None:
    """At most *limit* bytes of the marker *path* of the model directory
    *folder* (named *shown*), as
    :func:`~pitloom.extract._beside.read_head` reads them; a marker that is
    a link out of *folder* is not read, said once (:func:`say_out`), so a
    directory it would have recognised is not, and the user is told
    why. A marker the system refuses is held in *left_out*, when given: a
    scan says it where it lists the file."""
    said = shown_in(shown.rstrip("/\\"), path.name)
    if link_leaves(path, folder):
        say_out(path, folder, (said, shown), left_out)
        return None
    if left_out is None:
        return read_head(path, limit, folder)
    fmt = marker_format(folder.name, path.name)
    failed = functools.partial(left_out.unread, said, model_format=fmt)
    return read_head(path, limit, folder, failed=failed)


def placed_outside(raw: str, flavour: type[PurePath] = PurePath) -> bool:
    """Whether the physical path *raw* (spelt as *flavour* spells a path)
    is out of its project by its spelling: anchored (absolute, or on
    Windows rooted with no drive, ``/etc/x``, or with a drive and no root,
    ``C:x``), or leading up out of it once ``..`` is collapsed."""
    if flavour(raw).anchor:
        return True
    return PurePath(os.path.normpath(raw)).parts[:1] == (os.pardir,)


def project_link_out(project_dir: Path, raw: str) -> bool:
    """Whether the file or directory *raw* (a physical path) of the project
    *project_dir* lies through a link out of it, so it is not read as a
    model, said once per link (:func:`candidate_out`). A path out of the
    project by its spelling (:func:`placed_outside`) is where its producer
    placed it (``--allow-build``, a force-include): asked of no link."""
    if placed_outside(raw):
        return False
    relative = PurePosixPath(Path(os.path.normpath(raw)).as_posix())
    return candidate_out(project_dir, relative.as_posix(), relative.as_posix(), "")
