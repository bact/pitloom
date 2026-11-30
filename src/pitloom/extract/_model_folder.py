# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The models directly in a folder named for an SBOM (``loom model
FOLDER``, a Git URL's folder): its model files of a format Pitloom reads
first, as every release found them (one is the folder's model, the models of
formats it does not read beside it named in one ``INFO:`` unless grouped
with it, and those of a format it reads but no read suffix names,
TensorFlow Lite and Core ML ``.mlmodel``, in another unless grouped with it:
a grouped one is a file of its model, not read here); with none, its files
of the formats recognised but not read and its model directories, counting
one model in several serialisations once
(:mod:`pitloom.extract._model_grouping`).

See also: :mod:`pitloom.extract.model_target` (the rule that uses it, and
re-exports :func:`model_files_in`).
"""

from __future__ import annotations

import functools
import logging
import operator
from pathlib import Path, PurePosixPath
from typing import Final

from pitloom.core.lfs_pointer import refuse_named_pointer, warn_pointers_not_read
from pitloom.extract._model_directory import DirectoryCandidate
from pitloom.extract._model_directory_disk import (
    child_directories,
    recognise_on_disk,
)
from pitloom.extract._model_grouping import key_of
from pitloom.extract._model_named import (
    ModelFile,
    named_plan,
    scan_candidate_names,
)
from pitloom.extract._model_scan_plan import plan_scan, quiet_format
from pitloom.extract.ai_model import detect_ai_model_format_from_name
from pitloom.extract.ai_model.format_roles import is_unread
from pitloom.extract.scan_candidates import ModelCandidate, is_model_candidate_name
from pitloom.extract.scanner import scan_step, sniff_model_format
from pitloom.extract.scanner_project import local_model_candidate
from pitloom.messages import CodedValueError, emit, escaped_name
from pitloom.messages.files import Cap, file_unreadable_error, warn_over_cap
from pitloom.messages.models import MODEL_AMBIGUOUS_OVER_CAP
from pitloom.messages.targets import (
    OTHER_MODELS_UNLISTED_LINE,
    OTHER_READ_MODELS_UNLISTED_LINE,
    TARGET_AMBIGUOUS,
)

__all__ = [
    "MAX_FOLDER_CANDIDATES",
    "FolderModels",
    "model_files_in",
    "read_models",
    "say_unlisted",
    "shown_in",
    "unread_models",
]

# The folder target's: its lines are the resolver's.
log = logging.getLogger("pitloom.extract.model_target")

#: Most files a folder may hold whose name could be a model's: each is
#: sniffed (a bounded header read), so a folder of more is not read, said in
#: one ``over-cap`` warning, and refused (``model-ambiguous/over-cap``).
MAX_FOLDER_CANDIDATES = 1000
#: How many names a line names before ``and N more``.
_NAMES_SHOWN: Final = 5


def shown_in(prefix: str, name: str) -> str:
    """*name* under the POSIX *prefix* (none: *name* alone)."""
    return f"{prefix}/{name}" if prefix else name


class FolderModels:
    """One folder read for its model: its files that could be models by
    their names, split into those of a format Pitloom reads and the others,
    each named *shown_prefix* ``/`` its name, and what sniffing them met."""

    def __init__(self, folder: Path, shown_prefix: str, subject: str | None) -> None:
        names = scan_candidate_names(folder)
        self.folder = folder
        self.shown_prefix = shown_prefix
        self.where = str(folder) if subject is None else subject
        #: How a line names the folder itself: as the user named it.
        self.shown_where = shown_prefix or self.where.rstrip("/\\") or "."
        self.read_names = [n for n in names if is_model_candidate_name(n)]
        self.unread_names = [n for n in names if not is_model_candidate_name(n)]
        self.pointers: list[str] = []
        self.unreadable: list[tuple[str, OSError]] = []
        self.paths: dict[str, Path] = {}

    def candidate(self, name: str) -> ModelCandidate:
        """The candidate of the file *name* of the folder."""
        path, shown = self.folder / name, shown_in(self.shown_prefix, name)
        self.paths[shown] = path
        return local_model_candidate(path, shown=shown)

    def refuse_over(self, names: list[str]) -> None:
        """Refuse the folder when *names* are over
        :data:`MAX_FOLDER_CANDIDATES`, after one ``over-cap`` warning: no file
        is read."""
        if len(names) <= MAX_FOLDER_CANDIDATES:
            return
        cap = Cap(MAX_FOLDER_CANDIDATES, "entry", "model-candidate", "DIR")
        warn_over_cap(log, cap, self.where, "no file read")
        raise CodedValueError(
            MODEL_AMBIGUOUS_OVER_CAP, path=self.where, limit=MAX_FOLDER_CANDIDATES
        )

    def sniffed(self, names: list[str]) -> list[tuple[ModelCandidate, ModelFile]]:
        """The files *names* whose header confirms a format, each sniffed in
        the scan's words (a file that is not a model said)."""
        found: list[tuple[ModelCandidate, ModelFile]] = []
        for name in names:
            candidate = self.candidate(name)
            fmt = scan_step(
                candidate, sniff_model_format, self.pointers, self.unreadable
            )
            if fmt is not None:
                found.append(
                    (
                        candidate,
                        ModelFile(self.folder / name, candidate.physical_path, fmt),
                    )
                )
        return found

    def directories(self, *, quiet: bool = False) -> list[DirectoryCandidate]:
        """The model directories directly in the folder (over the cap none,
        said in one ``over-cap`` unless *quiet*)."""
        return child_directories(
            self.folder,
            functools.partial(shown_in, self.shown_prefix),
            MAX_FOLDER_CANDIDATES,
            None if quiet else self.shown_where,
        )


def read_models(folder: FolderModels) -> list[tuple[ModelCandidate, ModelFile]]:
    """The folder's model files of a format Pitloom reads, as every release
    found them: over :data:`MAX_FOLDER_CANDIDATES` names the folder is
    refused; each is sniffed in the scan's words."""
    folder.refuse_over(folder.read_names)
    return folder.sniffed(folder.read_names)


def say_unlisted(folder: FolderModels, read: tuple[ModelCandidate, ModelFile]) -> None:
    """Say, in one ``INFO:``, which models of a format Pitloom does not read
    are in the folder beside its one *read* model file and are no part of
    its model (not grouped with it as its read groups it:
    :func:`~pitloom.extract._model_named.named_plan`), so none is listed: a
    file, a model directory in it, or the folder itself when a container's
    marker (a SavedModel's) is in it; and in a second ``INFO:`` the files
    there of a format Pitloom reads but no read suffix names (TensorFlow
    Lite, found by its content; Core ML ``.mlmodel``, by its suffix and
    content: neither is one of the folder's read model files) and that its
    read does not group with it, each a model of its own, not listed either
    (one its read groups with it is a file of its model, said by the read).
    Nothing when there is none; each file is sniffed quietly."""
    if len(folder.unread_names) > MAX_FOLDER_CANDIDATES:
        log.debug("over %d other model files: none named", MAX_FOLDER_CANDIDATES)
        return  # the model file is read exactly as it always was
    candidate, model = read
    plan = named_plan(model.path, candidate, model.model_format)
    unlisted: list[str] = []
    read_too: list[str] = []
    for other in map(folder.candidate, folder.unread_names):
        fmt = plan.format_of(other) or quiet_format(other)
        if fmt is not None and not plan.is_attached(other):
            (unlisted if is_unread(fmt) else read_too).append(other.physical_path)
    unlisted.extend(
        d.physical_path
        for d in folder.directories(quiet=True)
        if not plan.is_attached(d)
    )
    fmt = recognise_on_disk(folder.folder, folder.shown_where)
    if fmt is not None and not any(d.primary is not None for d in plan.demoted):
        unlisted.append(folder.shown_where)
    for names, line in (
        (unlisted, OTHER_MODELS_UNLISTED_LINE),
        (read_too, OTHER_READ_MODELS_UNLISTED_LINE),
    ):
        if names:
            emit(
                log,
                TARGET_AMBIGUOUS,
                logging.INFO,
                line=line,
                file=model.shown,
                number=len(names),
                files=_names(names),
            )


def _names(names: list[str]) -> str:
    """*names*, sorted, comma-separated, at most five, then ``and N more``."""
    shown = ", ".join(escaped_name(name) for name in sorted(names)[:_NAMES_SHOWN])
    more = len(names) - _NAMES_SHOWN
    return f"{shown} and {more} more" if more > 0 else shown


def unread_models(folder: FolderModels) -> list[ModelFile]:
    """The folder's models when it holds none of a format Pitloom reads:
    its files of the formats recognised but not read, each sniffed in the
    scan's words, and its model directories, less each one listed under
    another's model (:mod:`pitloom.extract._model_grouping`)."""
    folder.refuse_over(folder.unread_names)
    found = folder.sniffed(folder.unread_names)
    directories = folder.directories()
    if found or directories:
        warn_pointers_not_read(folder.pointers)
    else:
        # The refusal of a folder of pointers names the first and says what
        # to do, so a summary warning would repeat it with other advice.
        _refuse_unread(folder.paths, folder.pointers, folder.unreadable)
    return _models_of(folder.folder, found, directories)


def model_files_in(
    folder: Path, shown_prefix: str = "", *, subject: str | None = None
) -> list[ModelFile]:
    """The models directly in *folder* (no subfolder is searched), in name
    order. Its files of a format Pitloom reads first, as every release found
    them: each file the scan's suffix filter keeps
    (:func:`~pitloom.extract._model_named.scan_candidate_names`) whose header
    confirms a format, a file that is not one said in the scan's words; one
    of them is the folder's model, the files and model directories of
    formats Pitloom does not read beside it named in one ``INFO:`` unless
    they are files of its model. With none: its files of the formats
    recognised but not read and each subdirectory that is a model directory
    (:func:`~pitloom.extract._model_directory_disk.child_directories`), less
    each one listed under another serialisation's model, as a scan lists it
    (:mod:`pitloom.extract._model_grouping`). Each is named *shown_prefix*
    ``/`` its name (its name alone for ``""``). Git LFS pointers beside a
    model get one summary ``WARNING:``; a folder of pointers and no model is
    refused as its first pointer, with no warning.

    Raises:
        pitloom.messages.CodedValueError: ``model-ambiguous/over-cap``
            naming *subject* (default: *folder*), when more than
            :data:`MAX_FOLDER_CANDIDATES` names could be models of the
            formats looked at (after one ``over-cap`` warning: no file is
            read); ``lfs-pointer``, for pointers only; ``file-unreadable``,
            when no file is a model and one could not be read (each said in
            its ``WARNING:`` first).
        OSError: *folder* cannot be listed.
    """
    found = FolderModels(folder, shown_prefix, subject)
    read = read_models(found)
    if read:
        warn_pointers_not_read(found.pointers)
        if len(read) == 1:
            say_unlisted(found, read[0])
        return [model for _, model in read]
    return unread_models(found)


def _models_of(
    folder: Path,
    found: list[tuple[ModelCandidate, ModelFile]],
    directories: list[DirectoryCandidate],
) -> list[ModelFile]:
    """The model files *found* and the model *directories* in *folder*,
    less each one listed under another's model, by name."""
    plan = plan_scan(
        [candidate for candidate, _ in found],
        {key_of(candidate): model.model_format for candidate, model in found},
        directories=directories,
        single_model=True,
    )
    models = [model for candidate, model in found if not plan.is_attached(candidate)]
    models.extend(
        ModelFile(
            folder / PurePosixPath(directory.distribution_path).name,
            directory.physical_path,
            directory.model_format,
        )
        for directory in directories
        if not plan.is_attached(directory)
    )
    return sorted(models, key=lambda model: model.shown)


def _refuse_unread(
    paths: dict[str, Path],
    pointers: list[str],
    unreadable: list[tuple[str, OSError]],
) -> None:
    """For a folder with no model file: refuse it as its first Git LFS
    pointer, else as its first candidate that could not be read; return
    when there is neither (*paths*: each candidate by its shown name)."""
    if pointers:
        first = min(pointers)
        refuse_named_pointer(paths[first], shown=first)
    if unreadable:
        shown, exc = min(unreadable, key=operator.itemgetter(0))
        model_format = detect_ai_model_format_from_name(shown)
        raise file_unreadable_error(exc, file=shown, model_format=model_format)
