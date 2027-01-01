# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What an SBOM describes when a user names a path, a folder, or a folder
and a file in it: a Python project or one AI model file. The one rule of
``loom model``, :func:`pitloom.assemble.generate` and a Git URL, for every
model format: a file is a model by its content (the scan's header sniff),
a folder's candidates are chosen by the scan's name filter
(:func:`~pitloom.extract.scan_candidates.plausible_model_names`), and a
refusal is worded as for a model file named on its own.

A folder is read non-recursively. Under :data:`AUTO` a named model file
wins over the folder's project; a folder with a project config is a
project; a folder that is itself a model directory (a Core ML
``.mlpackage``, a SavedModel: :mod:`pitloom.extract._model_directory`) is
that model; else its one model, a file or a model directory in it, is the
target, counting one model in several serialisations once
(:mod:`pitloom.extract._model_grouping`). Several models, or none, are
refused (``model-ambiguous``, ``project-or-model-not-found``).

See also: :mod:`pitloom.extract._model_named` (a file named on its own,
whose public names this module re-exports),
:mod:`pitloom.extract._model_folder` (the models in a folder),
:mod:`pitloom.extract.scanner` (the read rule),
:mod:`pitloom.core.project_markers` (what makes a project) and
:mod:`pitloom.core.lfs_pointer` (a Git LFS pointer in place of a model).
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final, NoReturn

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.internal_error import InternalError
from pitloom.core.lfs_pointer import warn_pointers_not_read
from pitloom.core.project import is_sdist_archive
from pitloom.core.project_markers import has_project_config
from pitloom.core.wheel_dist_info import looks_like_wheel_path
from pitloom.extract._beside import shown_in
from pitloom.extract._model_directory import is_container, is_package_root
from pitloom.extract._model_directory_disk import (
    listed_names,
    model_directory_name,
    recognise_on_disk,
)
from pitloom.extract._model_folder import (
    MAX_FOLDER_CANDIDATES,
    FolderModels,
    model_files_in,
    read_models,
    say_unlisted,
    unread_models,
)
from pitloom.extract._model_grouping import say_container_unlisted
from pitloom.extract._model_left_out import LeftOut
from pitloom.extract._model_named import (
    ModelFile,
    has_model_suffix,
    named_file,
    named_model_file,
    read_model_file,
    refuse_not_a_model,
    require_model_file,
)
from pitloom.extract.ai_model import (
    detect_ai_model_format_from_header,
    read_ai_model_header,
)
from pitloom.extract.ai_model.directory_formats import bundle_format
from pitloom.extract.ai_model.format_roles import demotes_container
from pitloom.extract.ai_model.unread_formats import beside
from pitloom.extract.scanner_project import remote_reader_gate
from pitloom.messages import CodedValueError, Line, emit
from pitloom.messages.models import (
    AMBIGUOUS_DIRECTORY_LINE,
    AMBIGUOUS_ERROR_LINE,
    AMBIGUOUS_FILE_LINE,
    AMBIGUOUS_MIXED_FILE_LINE,
    AMBIGUOUS_MODELS_ERROR_LINE,
    MODEL_AMBIGUOUS,
    MODEL_WRONG_FORMAT,
    NO_MODEL_IN_DIRECTORY_LINE,
)
from pitloom.messages.targets import (
    NAMED_NOT_A_MODEL_LINE,
    NO_PROJECT_ONE_DIRECTORY_LINE,
    NO_PROJECT_ONE_MODEL_LINE,
    NO_SBOM_TARGET,
    ONE_DIRECTORY_LINE,
    ONE_MODEL_LINE,
    TARGET_AMBIGUOUS,
)

__all__ = [
    "AUTO",
    "MAX_FOLDER_CANDIDATES",
    "MODEL",
    "PROJECT",
    "ModelFile",
    "SbomTarget",
    "has_model_suffix",
    "is_model_file_target",
    "model_files_in",
    "model_path_of",
    "named_model_file",
    "read_model_file",
    "refuse_not_a_model",
    "remote_reader_gate",
    "require_model_file",
    "resolve_model_file",
    "resolve_sbom_target",
    "say_reading_folder",
]

log = logging.getLogger(__name__)

#: The kind of SBOM wanted: whichever the folder holds, a project's only, or
#: a model's only.
AUTO: Final = "auto"
PROJECT: Final = "project"
MODEL: Final = "model"
_MODES: Final = frozenset({AUTO, PROJECT, MODEL})


@dataclass(frozen=True)
class SbomTarget:
    """What an SBOM describes.

    Attributes:
        kind: :data:`PROJECT` or :data:`MODEL`.
        folder: The folder that was resolved.
        model: The model file, for :data:`MODEL`; else ``None``.
        is_named: Whether *model* is a file the target names, not the one
            model of a folder.
    """

    kind: str
    folder: Path
    model: ModelFile | None = None
    is_named: bool = False

    @property
    def licence_folder(self) -> Path | None:
        """The folder whose licence files are the model's own: that of a target
        that is a folder; ``None`` for a file named, or a project."""
        return None if self.is_named or self.model is None else self.folder


def say_reading_folder(shown: str) -> None:
    """Say, in one ``INFO:``, that the file named *shown* is not read as a
    model and its folder is read instead."""
    emit(log, TARGET_AMBIGUOUS, logging.INFO, line=NAMED_NOT_A_MODEL_LINE, file=shown)


def is_model_file_target(path: str | os.PathLike[str]) -> bool:
    """Whether :func:`pitloom.assemble.generate` reads the existing file
    *path* as a model file: not an sdist or wheel, and a model suffix or a
    header that confirms a format. Silent (a classifier asks it more than
    once per run); a header that cannot be read leaves the suffix alone to
    decide."""
    target = Path(path)
    if (
        not os.path.isfile(target)
        or is_sdist_archive(target)
        or looks_like_wheel_path(target)
    ):
        return False
    if has_model_suffix(target):
        return True
    try:
        header = read_ai_model_header(target)
    except OSError:
        return False
    fmt = detect_ai_model_format_from_header(
        header, target.name, sibling=beside(target)
    )
    return fmt != AiModelFormat.UNKNOWN


def _refuse_folder(subject: str, mode: str) -> NoReturn:
    """Refuse the folder *subject*, which holds no model file: for a model
    only, as a path that is not a model (``model-wrong-format``); else as
    neither a project nor a model (``project-or-model-not-found``)."""
    if mode == MODEL:
        raise CodedValueError(
            MODEL_WRONG_FORMAT, line=NO_MODEL_IN_DIRECTORY_LINE, path=subject
        )
    raise CodedValueError(NO_SBOM_TARGET, path=subject)


def resolve_sbom_target(
    folder: str | os.PathLike[str],
    *,
    subject: str,
    file: str = "",
    mode: str = AUTO,
    shown_prefix: str = "",
) -> SbomTarget:
    """What an SBOM of *folder* (and its file *file*, when named) describes.

    1. A named *file* (not under :data:`PROJECT`) whose header confirms a
       model format is the model. Under :data:`MODEL` any other file is
       refused, and so under :data:`AUTO` is one whose name has a model
       suffix (:func:`has_model_suffix`: an empty ``x.gguf``); under
       :data:`AUTO` any other name (``pyproject.toml``, ``README.md``),
       plainly not a model or no regular file, leaves the folder to
       decide, said in one ``INFO:``.
    2. :data:`PROJECT`, or :data:`AUTO` with a project config
       (:func:`~pitloom.core.project_markers.has_project_config`): the
       project; its reader keeps its own errors.
    3. The folder itself, when it is a model directory (a Core ML
       ``.mlpackage``, a SavedModel, an Orbax checkpoint:
       :func:`~pitloom.extract._model_directory.recognise_on_disk`): a
       bundle (``.mlpackage``, ``.mlmodelc``) always, which owns every
       file in it, a model file of a format Pitloom reads too
       (:func:`_bundle_itself`); a container only when no such file that
       demotes a container
       (:func:`~pitloom.extract.ai_model.format_roles.demotes_container`)
       is directly in it.
    4. The folder's one model, a file or a model directory in it
       (:func:`model_files_in`), said in one ``INFO:``.

    Messages name a file *shown_prefix* ``/`` its name, and the folder
    *subject* (a path, or a URL with no credentials). In a Git URL's clone a
    named file that is a link, or whose real path is out of *folder*, is
    never opened: refused when strict, else the folder decides.

    Raises:
        pitloom.messages.CodedValueError: ``model-ambiguous`` (several model
            files, one ``INFO:`` naming each first), ``project-or-model-not-found``
            (none, under :data:`AUTO`), ``model-wrong-format`` (none, or
            the named file not a model, under :data:`MODEL`),
            the cause of a candidate left out (none, and one could not be
            read or is a link out: :func:`model_files_in`), or a refusal of
            the named file (:func:`named_model_file`).
        pitloom.messages.CodedFileNotFoundError: The named file does not
            exist, under :data:`MODEL` or with a model suffix
            (``input-not-found``).
        pitloom.messages.CodedOSError: The folder cannot be listed
            (``dir-unlistable``), or a named file's header cannot be read
            (``file-unreadable``).
        pitloom.core.internal_error.InternalError: *mode* is unknown.
    """
    if mode not in _MODES:
        raise InternalError(f"unknown SBOM target mode {mode!r}")
    where = Path(folder)
    named = _named_target(where, file, mode, shown_prefix)
    if named is not None:
        return named
    if mode == PROJECT or (mode == AUTO and has_project_config(where)):
        return SbomTarget(PROJECT, where)
    left_out = LeftOut(log)
    bundle = _bundle_itself(where, shown_prefix or subject, left_out)
    if bundle is not None:  # the outermost model directory owns its files
        return SbomTarget(MODEL, where, bundle)
    found = FolderModels(where, shown_prefix, subject, left_out)
    read = read_models(found)
    if not any(demotes_container(model.model_format) for _, model in read):
        itself = _folder_itself(where, shown_prefix or subject, left_out)
        if itself is not None:  # the folder is a model directory: that model
            left_out.say()
            return SbomTarget(MODEL, where, itself)
    if read:
        left_out.say()
        warn_pointers_not_read(found.pointers)
        models = [model for _, model in read]
    else:
        models = unread_models(found)
    if len(models) == 1:
        model = models[0]
        emit(
            log,
            TARGET_AMBIGUOUS,
            logging.INFO,
            line=_one_line(model, mode),
            file=model.shown,
        )
        if read:
            say_unlisted(found, read[0])
        return SbomTarget(MODEL, where, model)
    if not models:
        _refuse_folder(subject, mode)
    _refuse_several(models, subject)


def _named_target(
    where: Path, file: str, mode: str, shown_prefix: str
) -> SbomTarget | None:
    """The model *file* of the folder *where* names (step 1 of
    :func:`resolve_sbom_target`), else ``None``: no file named, under
    :data:`PROJECT`, or one the folder decides on, said in one ``INFO:``."""
    if not file or mode == PROJECT:
        return None
    shown = shown_in(shown_prefix, file)
    strict = mode == MODEL or has_model_suffix(file)
    model = named_file(where / file, shown, strict=strict, root=where)
    if model is not None:
        return SbomTarget(MODEL, where, model, is_named=True)
    say_reading_folder(shown)
    return None


def _refuse_several(models: list[ModelFile], subject: str) -> NoReturn:
    """Refuse the folder *subject*, which holds several *models*, naming
    each first in one ``INFO:``: a model directory among them as one."""
    directories = [os.path.isdir(model.path) for model in models]
    mixed = any(directories)
    for model, directory in zip(models, directories, strict=True):
        if directory:
            line = AMBIGUOUS_DIRECTORY_LINE
        else:
            line = AMBIGUOUS_MIXED_FILE_LINE if mixed else AMBIGUOUS_FILE_LINE
        emit(log, MODEL_AMBIGUOUS, logging.INFO, line=line, file=model.shown)
    if mixed:
        raise CodedValueError(
            MODEL_AMBIGUOUS,
            line=AMBIGUOUS_MODELS_ERROR_LINE,
            path=subject,
            number=len(models),
        )
    raise CodedValueError(
        MODEL_AMBIGUOUS, line=AMBIGUOUS_ERROR_LINE, path=subject, count=len(models)
    )


def _one_line(model: ModelFile, mode: str) -> Line:
    """The ``target-ambiguous`` line that names the folder's one model
    *model*, a file or a model directory, for an SBOM of *mode*."""
    directory = os.path.isdir(model.path)
    if mode == AUTO:
        return NO_PROJECT_ONE_DIRECTORY_LINE if directory else NO_PROJECT_ONE_MODEL_LINE
    return ONE_DIRECTORY_LINE if directory else ONE_MODEL_LINE


def _bundle_itself(where: Path, shown: str, left_out: LeftOut) -> ModelFile | None:
    """The folder *where* (named *shown*) as its model when its name is a
    bundle's (an ``.mlpackage``, an ``.mlmodelc``) and its marker confirms
    it: always a model directory, whatever model files lie in it (*left_out*
    holds why its marker was not read)."""
    if bundle_format(model_directory_name(where)) is None:
        return None
    found = recognise_on_disk(where, shown, left_out=left_out)
    return None if found is None else ModelFile(where, shown, found.model_format)


def _folder_itself(where: Path, shown: str, left_out: LeftOut) -> ModelFile | None:
    """The folder *where* (named *shown*) as its model when it is a model
    directory (it holds no model file of a format Pitloom reads that demotes
    a container,
    :func:`~pitloom.extract.ai_model.format_roles.demotes_container`: the
    caller asked); a container's marker in a Python package or project is none,
    said in one ``INFO:``. *left_out* holds why a marker was not read."""
    found = recognise_on_disk(where, shown, left_out=left_out)
    if found is None:
        return None
    fmt = found.model_format
    if is_container(fmt) and is_package_root(listed_names(where)):
        say_container_unlisted(shown, fmt, package=True)
        return None
    return ModelFile(where, shown, fmt)


def resolve_model_file(
    folder: str | os.PathLike[str],
    *,
    subject: str,
    file: str = "",
    shown_prefix: str = "",
) -> ModelFile:
    """:func:`resolve_sbom_target` under :data:`MODEL`: the model file of
    *folder* (its named *file*, else its one model file).

    Raises:
        As :func:`resolve_sbom_target`.
    """
    target = resolve_sbom_target(
        folder, subject=subject, file=file, mode=MODEL, shown_prefix=shown_prefix
    )
    if target.model is None:
        raise InternalError("a model target without its model file")
    return target.model


def model_path_of(source: Path, *, subject: str) -> Path:
    """*source*, or for a folder its model file (:func:`resolve_model_file`,
    the folder named *subject* in messages)."""
    if os.path.isdir(source):
        return resolve_model_file(source, subject=subject).path
    return source
