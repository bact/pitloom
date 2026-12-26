# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model directory on disk (:mod:`pitloom.extract._model_directory`): its
marker read bounded (:func:`recognise_on_disk`), its candidate
(:func:`local_directory_candidate`) and the model directories directly in a
folder (:func:`child_directories`).

A directory is resolved where it is named (:func:`os.path.abspath`,
lexically), so the same directory spelt ``.``, by its name or absolute is one
model: its name is its own (:func:`model_directory_name`; a Git URL's clone
root by its repository's name or one fixed name, never the temporary
directory's), and the files beside it are those of its parent
(:func:`parent_folder`; none for a clone root, whose parent is no part of
the repository).

See also: :mod:`pitloom.extract._model_directory_walk` (its files) and
:mod:`pitloom.extract.model_target` (``loom model DIR``).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from pathlib import Path, PurePath
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.clone_mark import (
    clone_path,
    in_remote_clone,
    remote_clone_name,
    remote_clone_root,
    remote_clone_url,
)
from pitloom.core.file_hash import HexDigests
from pitloom.core.model_format_recognition import FormatRecognition
from pitloom.core.path_confine import is_inside
from pitloom.core.path_probe import entry_is
from pitloom.extract._beside import folder_shown
from pitloom.extract._model_directory import (
    DirectoryCandidate,
    is_package_root,
    recognise_said,
)
from pitloom.extract._model_directory_walk import (
    ListedFile,
    walk_directory,
)
from pitloom.extract._model_left_out import LeftOut
from pitloom.extract._model_link_out import candidate_out, read_marker
from pitloom.extract.ai_model.directory_formats import (
    bundle_format,
    container_marker_names,
)
from pitloom.extract.ai_model.unread_formats import beside
from pitloom.logging_config import once_path
from pitloom.messages.files import Cap, warn_over_cap

__all__ = [
    "ROOT_DIRECTORY_NAME",
    "child_directories",
    "listed_names",
    "local_directory_candidate",
    "model_directory_name",
    "read_on_disk",
    "recognise_on_disk",
    "parent_folder",
]

# The model directory's: its lines are the directory's.
log = logging.getLogger("pitloom.extract._model_directory")


def listed_names(folder: Path) -> frozenset[str]:
    """The names *folder* lists, spelt as on disk (a file system that
    ignores case answers as one that does not); empty when it cannot be
    listed."""
    try:
        with os.scandir(folder) as entries:
            return frozenset(entry.name for entry in entries)
    except OSError:
        return frozenset()


def read_on_disk(
    directory: Path,
    name: str,
    limit: int,
    shown: str,
    left_out: LeftOut | None = None,
) -> bytes | None:
    """At most *limit* bytes of the regular file *name* directly in
    *directory* (named *shown*), spelt exactly; ``None`` when it is not
    there as one, or cannot be read (quietly: the directory is then not
    recognised by it, and its listing says what could not be read; with
    *left_out*, no listing follows and it is held there), or is
    a link out of *directory* (said once, so the user knows why it is not
    recognised by it:
    :func:`~pitloom.extract._model_link_out.read_marker`)."""
    if name not in listed_names(directory):
        return None
    return read_marker(directory / name, limit, directory, shown, left_out)


def recognise_on_disk(
    path: Path,
    shown: str,
    name: str | None = None,
    *,
    left_out: LeftOut | None = None,
) -> FormatRecognition | None:
    """The directory format of the directory *path* (named *shown*), or
    ``None``: not a directory (in a Git URL's clone a link is not followed),
    or no marker shows a format
    (:func:`~pitloom.extract._model_directory.recognise_said`). A bundle's
    suffix is asked of *name*, its name in the distribution, when given (a
    force-include can map ``assets/m`` to ``pkg/m.mlpackage``), else of its
    own name (:func:`model_directory_name`: a Git URL's clone root is asked
    by its repository's name, ``x.mlpackage.git``). *left_out* (a folder
    named for its model) holds why a marker of it was not read, or the
    directory not listed."""
    if in_remote_clone() and os.path.islink(path):
        return None
    if not os.path.isdir(path):
        return None
    path = Path(os.path.abspath(path))
    found = recognise_said(
        model_directory_name(path) if name is None else name,
        lambda marker: read_on_disk(path, marker.name, marker.limit, shown, left_out),
        shown,
        path,
    )
    if found is None and left_out is not None:
        left_out.unlisted(path, shown)
    return found


def _clone_root(path: str) -> bool:
    """Whether the absolute *path* is the root of the Git URL's clone being
    read."""
    root = remote_clone_root()
    if not in_remote_clone() or root is None:
        return False
    return os.path.normcase(os.path.realpath(path)) == os.path.normcase(
        os.path.realpath(root)
    )


#: The name of a model directory that has none of its own: a file system's
#: or a drive's root (``/``, ``C:\\``), and a Git URL's clone root whose URL
#: names no repository (``https://host/proj/.git``).
ROOT_DIRECTORY_NAME: Final = "model-directory"


def _clone_root_name() -> str:
    """The name of the root of the Git URL's clone being read: its
    repository's (:func:`~pitloom.core.clone_mark.remote_clone_name`), else
    :data:`ROOT_DIRECTORY_NAME`. Never the clone's own name, which is a
    temporary one that differs from run to run."""
    return remote_clone_name() or ROOT_DIRECTORY_NAME


def model_directory_name(path: Path) -> str:
    """The name of the model directory *path*: its own, resolved lexically
    (``.`` is the current directory's name); a Git URL's clone root's is its
    repository's (:func:`_clone_root_name`), never the temporary
    directory's; a root's, which has none, :data:`ROOT_DIRECTORY_NAME`."""
    absolute = os.path.abspath(path)
    if _clone_root(absolute):
        return _clone_root_name()
    return os.path.basename(absolute) or ROOT_DIRECTORY_NAME


def _clone_label(path: str) -> str | None:
    """The label of the source outcome of the directory *path* in a Git
    URL's clone: its path in the repository
    (:func:`~pitloom.core.clone_mark.clone_path`), the clone's root by
    :func:`_clone_root_name`; ``None`` outside a clone."""
    found = clone_path(path)
    return _clone_root_name() if found == "." else found


def parent_folder(path: Path) -> Path | None:
    """The folder the model directory *path* is in, whose files are beside
    it: its parent, resolved lexically; ``None`` for a root (its parent is itself)
    and in a Git URL's clone when that is out of the clone (the directory is
    the clone's root)."""
    absolute = Path(os.path.abspath(path))
    parent = absolute.parent
    if parent == absolute:
        return None
    root = remote_clone_root()
    if in_remote_clone() and root is not None:
        resolved = PurePath(os.path.realpath(parent))
        if not is_inside(resolved, PurePath(os.path.realpath(root))):
            return None
    return parent


def local_directory_candidate(
    path: Path,
    shown: str,
    found: FormatRecognition,
    *,
    distribution_path: str | None = None,
    measured: Callable[[str], HexDigests | None] | None = None,
) -> DirectoryCandidate:
    """The model directory *path* on disk (resolved lexically), its format
    *found* by a marker, named *shown* (its distribution path
    *distribution_path*, default its name: :func:`model_directory_name`):
    its files from one bounded walk
    (:func:`~pitloom.extract._model_directory_walk.walk_directory`, reusing
    digests the producer *measured*), and a directory in it recognised as
    it would be on its own (:func:`recognise_on_disk`, its marker read
    bounded)."""
    path = Path(os.path.abspath(path))
    parent = parent_folder(path)

    def files() -> list[ListedFile]:
        return walk_directory(path, shown, measured)

    def inner_format(rel: str) -> AiModelFormat | None:
        inner = path.joinpath(*rel.split("/"))
        found = recognise_on_disk(inner, f"{shown.rstrip('/' + os.sep)}/{rel}")
        return None if found is None else found.model_format

    return DirectoryCandidate(
        distribution_path=(
            model_directory_name(path)
            if distribution_path is None
            else distribution_path
        ),
        physical_path=shown,
        recognition=found,
        files=files,
        package_root=is_package_root(listed_names(path)),
        read_path=path,
        sibling=None if parent is None else beside(path),
        source_label=_clone_label(str(path)),
        container=remote_clone_url(),
        disk=not in_remote_clone(),
        inner_format=inner_format,
    )


def _could_be_model_directory(folder: Path, name: str) -> bool:
    """Whether the subdirectory *name* of *folder* could be a model
    directory by the names alone: a bundle's suffix, or a container
    marker's name listed in it (no marker is read)."""
    if bundle_format(name) is not None:
        return True
    return not container_marker_names().isdisjoint(listed_names(folder / name))


def child_directories(
    folder: Path,
    shown_of: Callable[[str], str],
    limit: int,
    where: str | None,
    left_out: LeftOut | None = None,
) -> list[DirectoryCandidate]:
    """The model directories directly in *folder*, in name order, each named
    *shown_of* its name: each subdirectory (in a Git URL's clone a link is
    not followed) that could be one by its names
    (:func:`_could_be_model_directory`), confirmed by its marker; one that
    is a link out of *folder* is none, said once
    (:func:`~pitloom.extract._model_link_out.candidate_out`). Over
    *limit* such subdirectories none is confirmed, said once in an
    ``over-cap`` line naming the folder *where* (as the user named it;
    ``None``: quietly, where a model file of a format Pitloom reads is
    listed alone). *left_out*: as for :func:`recognise_on_disk`.

    Raises:
        OSError: *folder* cannot be listed.
    """
    follow = not in_remote_clone()
    with os.scandir(folder) as entries:
        names = sorted(
            entry.name
            for entry in entries
            if entry_is(entry.is_dir, follow_symlinks=follow)
        )
    names = [name for name in names if _could_be_model_directory(folder, name)]
    if len(names) > limit:
        if where is None:
            log.debug("over %d model directories; none looked into", limit)
            return []
        cap = Cap(limit, "entry", "model-candidate", "DIR")
        outcome, key = "no subdirectory looked into", once_path(folder)
        warn_over_cap(log, cap, where, outcome, once=True, key=key)
        return []
    found: list[DirectoryCandidate] = []
    for name in names:
        path, shown = folder / name, shown_of(name)
        if candidate_out(folder, name, shown, folder_shown(shown), left_out):
            continue
        recognised = recognise_on_disk(path, shown, left_out=left_out)
        if recognised is not None:
            found.append(local_directory_candidate(path, shown, recognised))
    return found
