# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence files that are a model's own: those right in its folder.

- A folder given as the target: that folder, also when it is itself a model
  directory (:func:`read_target_licences`). A model file given has none: a
  ``LICENSE`` beside it may be of something else.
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

import os
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import replace
from pathlib import Path, PurePosixPath
from typing import Final

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import SourceOutcome
from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.source_path import source_path
from pitloom.core.stated_licence import (
    LicenceFilesRead,
    LicenceFilesTried,
    StatedLicence,
    joined_licences,
    joined_tried,
)
from pitloom.extract._beside import link_leaves
from pitloom.extract._license_detect import (
    candidate_licence,
    license_candidates_from_members,
    read_license_sources,
)

__all__ = ["read_project_licences", "read_target_licences"]

#: What makes a folder a Python package.
_PACKAGE_MARKER: Final = "__init__.py"


def _read(folder: Path, place: str, root: Path | None = None) -> LicenceFilesRead:
    """The licence files right in *folder*, each named by its name after
    *place* (``""``, or a path that ends with ``/``). A link out of *root* is
    not read; out of *folder* by default, but for one into the hub cache that
    *folder* is a snapshot in (:func:`~pitloom.extract._beside.link_leaves`)."""

    def bound(path: Path) -> Path | None:
        if root is not None:
            return root
        if in_remote_clone() or not os.path.islink(path):
            return folder
        return folder if link_leaves(path, folder) else None

    found = read_license_sources(folder, place=place, bound=bound)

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
    reads = [_read(folder, "")]
    if model and os.path.isdir(model) and not os.path.samefile(model, folder):
        reads.insert(0, _read(model, f"{source_path(model, folder)}/", folder))
    return _joined(reads)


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
    for model in models:
        folders = list(_own_folders(model.format_info.physical_path, project_dir))
        for within in folders:
            if within not in read:
                folder = project_dir / within
                place = f"{source_path(folder, project_dir)}/"
                read[within] = _read(folder, place, project_dir)
        found = _joined([read[within] for within in folders])
        if found != LicenceFilesRead():
            model.licence_files = found
