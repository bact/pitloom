# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence files that are a model's own: those right in its folder.

- A folder given as the target: that folder, also when it is itself a model
  directory (:func:`read_target_licences`). A model file given has none: a
  ``LICENSE`` beside it may be of something else (:func:`say_licence_beside`).
- A model found in a project: the folder it is in
  (:func:`read_project_licences`), but never the project's top folder, whose
  licence files are the project's, nor a Python package's (one with an
  ``__init__.py``), whose are as likely the code's.
- A model that is a directory (a SavedModel, an ``.mlpackage``) in such a
  folder: those right in the directory first, then the folder's.

No sub-folder is read, nor the folder above: the licence of the repository a
model folder is in is not the model's. Only licence files are
(:func:`~pitloom.extract._license_file_name.pick_license_names`): a
``CITATION.cff`` there may be of the paper.

See also: :mod:`pitloom.assemble.spdx3._model_licences` (what they declare and
conclude beside what the model states).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import replace
from functools import partial
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Final

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import SourceOutcome
from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.path_confine import OutsideRootError, open_inside
from pitloom.core.source_path import source_path
from pitloom.core.stated_licence import (
    LicenceFilesRead,
    LicenceFilesTried,
    StatedLicence,
    joined_licences,
    joined_tried,
)
from pitloom.extract._beside import (
    LeftFolderError,
    open_regular,
    shown_beside,
    shown_from_parent,
)
from pitloom.extract._license_detect import (
    candidate_licence,
    license_candidates_from_members,
    read_license_sources,
)
from pitloom.extract._license_file_name import pick_license_names
from pitloom.extract._license_link import Opener, link_failure
from pitloom.logging_config import once_path
from pitloom.messages import say_summary
from pitloom.messages.licences import LICENSE_FILE_BESIDE_MODEL

__all__ = ["read_project_licences", "read_target_licences", "say_licence_beside"]

log = logging.getLogger(__name__)

#: What makes a folder a Python package.
_PACKAGE_MARKER: Final = "__init__.py"
#: The most bytes of a licence file that are read to tell whether it is blank.
_BLANK_BYTES: Final = 1024


def _open_of_target(path: Path, folder: Path) -> BinaryIO:
    """*path*, a licence file of the model whose *folder* is the target, opened
    where it is in it, or a link into the hub cache that *folder* is a snapshot
    in (:func:`~pitloom.extract._beside.open_regular`).

    Raises:
        LeftFolderError: It is a link to a file out of *folder*.
        UnreadLinkError: It is a link to nothing, wherever that would be.
        OSError: It cannot be opened.
    """
    try:
        if in_remote_clone():
            return open_inside(path, folder)
        return open_regular(path, folder=folder)
    except OutsideRootError as exc:
        raise (link_failure(path) or LeftFolderError()) from exc


def _read(folder: Path, place: str, opened: Opener) -> LicenceFilesRead:
    """The licence files right in *folder*, each named by its name after
    *place* (``""``, or a path that ends with ``/``), and opened by *opened*."""
    found = read_license_sources(folder, place=place, opened=opened)

    def stated(one: StatedLicence) -> StatedLicence:
        source = replace(one.source, label=f"{place}{one.source.label}")
        return one._replace(source=source)

    def tried(one: SourceOutcome) -> SourceOutcome:
        source = replace(one.source, label=f"{place}{one.source.label}")
        return replace(one, source=source)

    candidates = license_candidates_from_members(found.members, project=folder)
    files = found.tried
    return LicenceFilesRead(
        tuple(stated(candidate_licence(one)) for one in candidates),
        files._replace(
            labels=tuple(f"{place}{label}" for label in files.labels),
            outcomes=tuple(map(tried, files.outcomes)),
            past=tuple(map(tried, files.past)),
        ),
    )


def _joined(reads: Sequence[LicenceFilesRead]) -> LicenceFilesRead:
    """The licence files of each of *reads*, in order."""
    stated = joined_licences(*(one.stated for one in reads))
    tried = joined_tried(*(one.tried for one in reads))
    return LicenceFilesRead(stated, tried or LicenceFilesTried())


def read_target_licences(folder: Path, model: Path | None = None) -> LicenceFilesRead:
    """The licence files of the model whose *folder* is the target, each named
    by its path in it. With *model*, the path of the one in it, those of that
    model come first where it is a directory of its own."""
    opened = partial(_open_of_target, folder=folder)
    reads = [_read(folder, "", opened)]
    if model and os.path.isdir(model) and not os.path.samefile(model, folder):
        reads.insert(0, _read(model, f"{source_path(model, folder)}/", opened))
    return _joined(reads)


def _is_blank(path: Path) -> bool:
    """Whether the file at *path* holds nothing but white space; ``False`` for one
    that is longer than a blank file is, or that cannot be read."""
    try:
        return os.path.getsize(path) <= _BLANK_BYTES and not path.read_bytes().strip()
    except OSError:
        return False


def say_licence_beside(model: Path, shown: str) -> None:
    """Say, in one ``INFO:`` per path, that the licence file beside *model* (the
    first of several) is not read: *model*, named *shown*, is the target, a file
    or a model that is a directory (an ``.mlpackage``, a SavedModel). Nothing
    where there is none, or a blank one."""
    if os.path.isdir(model):
        shown = shown_from_parent(shown, model)
        model = model.resolve()
    try:
        names = os.listdir(model.parent)
    except OSError:
        return  # beside the model named: no file of it
    for name in pick_license_names(names):
        path = model.parent / name
        skipped = in_remote_clone() and os.path.islink(path)  # it may lead out
        if name == model.name or skipped or not os.path.isfile(path):
            continue
        if not _is_blank(path):
            file, once = shown_beside(shown, name), f"beside-model:{once_path(path)}"
            say_summary(log, LICENSE_FILE_BESIDE_MODEL, once=once, file=file)
            return


def _own_folders(physical_path: str | None, project_dir: Path) -> Iterator[str]:
    """The folders of the model at *physical_path*, below *project_dir*, by
    their paths there, whose licence files are the model's own: itself, where
    it is a directory, then the one it is in, unless that one's are the
    project's or a Python package's. None when the path is not known."""
    path = PurePosixPath((physical_path or "").replace(os.sep, "/"))
    if not physical_path or os.path.isabs(physical_path):
        return  # a build's, in a directory of its own
    if os.path.isdir(project_dir / path):
        yield path.as_posix()
    folder = project_dir / path.parent
    if (
        os.path.isdir(folder)
        and not os.path.samefile(folder, project_dir)
        and not os.path.lexists(folder / _PACKAGE_MARKER)
    ):
        yield path.parent.as_posix()


def read_project_licences(models: Iterable[AiModelMetadata], project_dir: Path) -> None:
    """Record on each of *models*, found in the project at *project_dir*, the
    licence files of its folders, when they are its own (:func:`_own_folders`),
    each named by its path in the project; a folder of several is read once."""
    read: dict[str, LicenceFilesRead] = {}
    opened = partial(open_inside, root=project_dir)
    for model in models:
        folders = list(_own_folders(model.format_info.physical_path, project_dir))
        for within in folders:
            if within not in read:
                folder = project_dir / within
                place = f"{source_path(folder, project_dir)}/"
                read[within] = _read(folder, place, opened)
        found = _joined([read[within] for within in folders])
        if found != LicenceFilesRead():
            model.licence_files = found
