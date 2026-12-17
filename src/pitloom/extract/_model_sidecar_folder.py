# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where the Hugging Face files beside a local model are, and how a claim
made from one names it (:class:`SidecarFolder`, :func:`sidecar_folder`):
by its own name, at its folder (``Container``), never a machine path.

See also: :mod:`pitloom.extract._model_sidecars` (the read of each file)
and :mod:`pitloom.extract._model_sidecar_facts` (the facts and claims).
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from os import getcwd
from pathlib import Path, PurePath

from pitloom.core import claim as cm
from pitloom.core.claim.kind_names import KIND_COMPANION_FILE
from pitloom.core.clone_mark import clone_path, in_remote_clone, remote_clone_url
from pitloom.core.file_hash import HexDigests
from pitloom.core.source_path import NAMELESS, source_path

__all__ = ["SidecarFolder", "sidecar_folder"]


@dataclass(frozen=True)
class SidecarFolder:
    """The files beside one model on disk, as its producer knows them.

    Attributes:
        shown: The model as messages name it; a sidecar is named beside it.
        present: Whether a file of a given name (a bare name) is beside
            the model, spelt exactly so.
        path_of: Where that file is on disk; ``None``: nowhere known.
        measured: The digests the producer already holds of it, else
            ``None``; ``None`` here: none known.
        kind: The source kind of a claim made from a file there:
            ``companion-file``, or ``repository`` in a Git URL's clone.
        container: What a claim names as holding the file: the folder, by
            its path below the project it was found in (``None`` for the
            project's own directory), else by its name alone, never a
            machine path (:func:`sidecar_folder`); in a clone, the
            repository's URL.
    """

    shown: str
    present: Callable[[str], bool]
    path_of: Callable[[str], Path | None]
    measured: Callable[[str], HexDigests | None] | None
    kind: cm.SourceKind
    container: str | None

    def source(self, name: str, pointer: str | None = None) -> cm.SourceRef:
        """The file *name* there as the source of a claim or an outcome,
        at the JSON Pointer *pointer* of its content: named by its path in
        the repository in a clone, else by its own name."""
        label = name
        path = self.path_of(name)
        if self.kind == cm.KIND_REPOSITORY and path is not None:
            label = clone_path(path) or name
        location = None if pointer is None else f"#{pointer}"
        return cm.SourceRef(
            label=label, kind=self.kind, location=location, container=self.container
        )


def sidecar_folder(
    folder: Path,
    shown: str,
    present: Callable[[str], bool],
    *,
    path_of: Callable[[str], Path | None] | None = None,
    measured: Callable[[str], HexDigests | None] | None = None,
    root: PurePath | None = None,
) -> SidecarFolder:
    """The :class:`SidecarFolder` of the model named *shown* whose files
    beside it are in *folder* on disk (*present* says which; *path_of*
    where, default in *folder*; *measured*: digests already held). The
    folder is named as :func:`_folder_name` names it."""
    where: Callable[[str], Path | None] = path_of or folder.joinpath
    if in_remote_clone():
        return SidecarFolder(
            shown, present, where, measured, cm.KIND_REPOSITORY, remote_clone_url()
        )
    named = _folder_name(folder, shown, root)
    return SidecarFolder(
        shown,
        present,
        where,
        measured,
        KIND_COMPANION_FILE,
        None if named == NAMELESS else named,
    )


def _folder_name(folder: Path, shown: str, root: PurePath | None) -> str:
    """The name of *folder*, where the files beside the model named
    *shown* are, as a claim's ``Container`` says it
    (:func:`~pitloom.core.source_path.source_path`): from *root*, a
    project's directory, its path below it. With none (a model named on
    its own) by a name alone: the one *shown* gives the folder when the
    caller named the model other than by where it is (a file read from a
    temporary folder under the name of its repository), else, when the
    path *shown* gives is the folder itself (absolute or relative), the
    folder's own name. :data:`NAMELESS` when *shown* names no folder: a
    bare file name (``m.safetensors`` or ``./m.safetensors``), whatever
    the current directory is, or a parent step that is not the folder."""
    if root is None:
        given = PurePath(os.path.normpath(shown)).parent
        if given == PurePath(os.curdir):  # a bare name: no folder given
            return NAMELESS
        if not _same_place(given, folder):
            named = given.name not in ("", os.curdir, os.pardir)
            return source_path(given, None) if named else NAMELESS
    return source_path(folder, root)


def _same_place(given: PurePath, folder: Path) -> bool:
    """Whether *given*, from the current directory, is *folder*, in the
    text of the two paths made absolute."""
    try:
        cwd = getcwd()
    except OSError:  # no current directory: no place to tell it from
        return False
    here, there = (os.path.normpath(os.path.join(cwd, p)) for p in (given, folder))
    return os.path.normcase(here) == os.path.normcase(there)
