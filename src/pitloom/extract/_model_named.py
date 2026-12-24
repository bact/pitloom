# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model file named on its own: whether it is there and a regular file,
whether its name is a model's, its read, and its refusal in the words every
surface uses. In a Git URL's clone a named link, or a path out of the
folder read, is never opened.

Its read groups it with the other serialisations of its model beside it, by
the rule a scan applies (:mod:`pitloom.extract._model_grouping`): a primary
lists the files of formats Pitloom does not read, and the model directories
beside it, as its own; a file or model directory named that is listed under
another's model is still the model, as named, said in one ``INFO:``. A
directory named is read when it is a model directory
(:mod:`pitloom.extract._model_directory`), else refused.

See also: :mod:`pitloom.extract.model_target` (the rule that uses it, and
re-exports its public names).
"""

from __future__ import annotations

import dataclasses
import functools
import logging
import os
import stat
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final, NoReturn

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata, model_file_suffixes
from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.internal_error import reraise_internal
from pitloom.core.lfs_pointer import refuse_named_pointer
from pitloom.core.path_confine import regular_file_inside
from pitloom.core.path_probe import is_missing_errno
from pitloom.extract._beside import folder_shown, shown_beside, shown_from_parent
from pitloom.extract._model_directory import (
    DirectoryCandidate,
    is_container,
    read_directory_candidate,
)
from pitloom.extract._model_directory_disk import (
    child_directories,
    local_directory_candidate,
    recognise_on_disk,
)
from pitloom.extract._model_directory_walk import walk_directory
from pitloom.extract._model_grouping import (
    ScanPlan,
    key_of,
    say_named_not_primary,
)
from pitloom.extract._model_grouping_attach import attach_planned
from pitloom.extract._model_in_directory import say_in_directory
from pitloom.extract._model_link_out import candidate_out
from pitloom.extract._model_scan_plan import file_demotes, plan_scan, quiet_format
from pitloom.extract._model_sniff import sniff_model_format
from pitloom.extract.ai_model import LFS_POINTER_REASON, NotAModel, refusal_error
from pitloom.extract.ai_model.directory_formats import container_part
from pitloom.extract.ai_model.format_roles import probes_beside_quietly
from pitloom.extract.ai_model.hf_config import CONFIG_FILE
from pitloom.extract.scan_candidates import ModelCandidate, plausible_model_names
from pitloom.extract.scanner import read_model_candidate
from pitloom.extract.scanner_project import local_model_candidate, remote_reader_gate
from pitloom.logging_config import loggable
from pitloom.messages import (
    CodedValueError,
)
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.models import (
    MODEL_WRONG_FORMAT,
    NOT_A_MODEL_DIRECTORY_LINE,
    NOT_A_MODEL_LINE,
)
from pitloom.messages.targets import MODEL_FILE_KIND, input_not_found

__all__ = [
    "MAX_SIBLINGS",
    "ModelFile",
    "folder_shown",
    "has_model_suffix",
    "own_container",
    "read_model_directory",
    "named_file",
    "named_plan",
    "named_model_file",
    "read_model_file",
    "refuse_not_a_model",
    "require_model_file",
    "scan_candidate_names",
]

log = logging.getLogger(__name__)

#: Most files beside a named model file, whose names could be models, that
#: are sniffed to group it with them: over it none is, said in one
#: ``over-cap`` warning, and the file is its own model.
MAX_SIBLINGS: Final = 1000


@dataclass(frozen=True)
class ModelFile:
    """A file whose header confirms an AI model format.

    Attributes:
        path: The file on disk (possibly in a temporary clone).
        shown: How messages name it: never a temporary path.
        model_format: The format its header confirms.
    """

    path: Path
    shown: str
    model_format: AiModelFormat


def refuse_not_a_model(
    path: Path, exc: NotAModel, *, shown: str | None = None
) -> NoReturn:
    """Refuse the file at *path*, named on its own, that *exc* says is not a
    model, in the words every surface uses: a Git LFS pointer as
    :func:`~pitloom.core.lfs_pointer.refuse_named_pointer` says it, else
    :func:`~pitloom.extract.ai_model.refusal_error`. The error names the
    file *shown* (default: *path*).

    Raises:
        ValueError: Always (see :func:`~pitloom.extract.ai_model.refusal_error`).
    """
    if exc.reason == LFS_POINTER_REASON:
        refuse_named_pointer(path, exc, shown=shown)
    # shown is POSIX: a Path would write it with backslashes on Windows.
    named: str | os.PathLike[str] = path if shown is None else shown
    raise refusal_error(named, exc.model_format, str(exc)) from exc


def require_model_file(path: Path, shown: str | os.PathLike[str]) -> None:
    """Refuse the model file *path*, named on its own, when it does not
    exist (a link is followed), or is no regular file (a FIFO, whose open
    would wait for a writer; a device); the error names it *shown*. A path
    that is there but cannot be looked at is no missing file: its error
    stands.

    Raises:
        pitloom.messages.CodedFileNotFoundError: ``input-not-found``.
        pitloom.messages.CodedValueError: ``model-wrong-format``, no regular
            file.
        OSError: *path* cannot be looked at (permission denied).
    """
    try:
        found = os.stat(path)
    except OSError as exc:
        if not is_missing_errno(exc):
            raise
        raise input_not_found(MODEL_FILE_KIND, shown) from None
    if not stat.S_ISREG(found.st_mode):
        raise CodedValueError(MODEL_WRONG_FORMAT, line=NOT_A_MODEL_LINE, path=shown)


def read_model_file(
    path: Path, *, shown: str | None = None, group: bool = True
) -> AiModelMetadata:
    """Read the model file at *path*, named on its own, by the rule a scan
    applies (:func:`~pitloom.extract.scanner.read_model_candidate`), its
    messages naming it *shown* (default: *path*). In a Git URL's temporary
    clone the formats of
    :func:`~pitloom.extract.scanner_project.remote_reader_gate` are listed
    without their own metadata, said in one ``INFO:`` after the read.

    Grouped with the files beside it as a scan groups them
    (:mod:`pitloom.extract._model_grouping`): as its directory's primary it
    lists the unread serialisations there; as a file another serialisation's
    model would list, it is still the model, as named, said in one
    ``INFO:``; so is one that is in a model directory Pitloom reads
    (:mod:`pitloom.extract._model_in_directory`). With ``group=False``
    (``loom enrich``: its fragment lists no file of the model) none of
    that: nothing beside the file is looked at, attached or said, and no
    file of the model is hashed (an OpenVINO IR's weights file).

    A directory is read by :func:`read_model_directory`.

    Raises:
        pitloom.messages.CodedFileNotFoundError: *path* does not exist
            (:func:`require_model_file`).
        ValueError: The file is not a model (:func:`refuse_not_a_model`).
        OSError: The header cannot be read.
    """
    if os.path.isdir(path):
        return read_model_directory(path, shown=shown, group=group)
    require_model_file(path, path if shown is None else shown)
    gate = remote_reader_gate()
    candidate = local_model_candidate(path, shown=shown, gate=gate)
    try:
        model = read_model_candidate(candidate, listed=group)
    except NotAModel as exc:
        refuse_not_a_model(path, exc, shown=shown)
    if group:
        plan = named_plan(path, candidate, model.format_info.model_format)
        attach_planned(model, candidate, plan)
        say_named_not_primary(candidate, plan)
        say_in_directory(path, shown, model.format_info.model_format)
    if gate is not None:
        gate.report()
    return model


def read_model_directory(
    path: Path, *, shown: str | None = None, group: bool = True
) -> AiModelMetadata:
    """Read the model directory at *path*, named on its own, by the rule a
    scan applies (:func:`~pitloom.extract._model_directory.
    read_directory_candidate`), its messages naming it *shown* (default:
    *path*). It is resolved lexically first, so ``.``, its name and its
    absolute path are one model
    (:func:`~pitloom.extract._model_directory_disk.local_directory_candidate`).
    When it is another serialisation of the model beside it (a read model
    file and a Hugging Face ``config.json`` in its parent), it is still the
    model, as named, said in one ``INFO:``. With ``group=False`` (``loom
    enrich``: its fragment lists no file of the model) the files in it are
    not listed: none is walked or hashed.

    Raises:
        pitloom.messages.CodedValueError: ``model-wrong-format``: it is no
            model directory.
    """
    named = str(path) if shown is None else shown
    found = recognise_on_disk(path, named)
    if found is None:
        raise CodedValueError(
            MODEL_WRONG_FORMAT, line=NOT_A_MODEL_DIRECTORY_LINE, path=named
        )
    candidate = local_directory_candidate(path, named, found)
    model = read_directory_candidate(candidate, listed=group)
    if group and candidate.sibling is not None and candidate.sibling(CONFIG_FILE):
        # Named from its parent, so it and the files beside it are in one
        # folder (``.`` names the directory from inside it).
        root = candidate.read_path or path
        beside_it = dataclasses.replace(
            candidate, physical_path=shown_from_parent(named, root)
        )
        siblings = _siblings(root, beside_it.physical_path, exclude=None)
        if siblings is not None:
            plan = plan_scan(siblings, directories=[beside_it])
            say_named_not_primary(beside_it, plan, shown=named)
    return model


def scan_candidate_names(
    folder: Path, shown_of: Callable[[str], str], where: str
) -> list[str]:
    """The names of *folder*'s regular files that could be AI model files
    by their names
    (:func:`~pitloom.extract.scan_candidates.plausible_model_names`: an
    OpenVINO IR ``.xml`` only beside its ``.bin``), sorted as plain
    ``str``. In a Git URL's temporary clone a link is not followed: it could
    lead out of the clone. Elsewhere a link out of *folder* (named *where*)
    is none, said once by its name *shown_of* it
    (:func:`~pitloom.extract._model_link_out.candidate_out`): its
    header is not read.

    Raises:
        OSError: *folder* cannot be listed.
    """
    follow = not in_remote_clone()
    with os.scandir(folder) as entries:
        files = [
            entry.name for entry in entries if entry.is_file(follow_symlinks=follow)
        ]
    return [
        name
        for name in plausible_model_names(files)
        if not candidate_out(folder, name, shown_of(name), where)
    ]


def _is_named(path: Path, name: str) -> bool:
    """Whether *name*, listed beside *path*, is the file *path* names (its
    own name, or that spelt in another case on a file system that ignores
    case)."""
    if name == path.name:
        return True
    if name.casefold() != path.name.casefold():
        return False
    try:
        return os.path.samefile(path.with_name(name), path)
    except OSError:
        return False


def _siblings(
    path: Path, shown: str, *, exclude: Path | None, quiet: bool = False
) -> list[ModelCandidate] | None:
    """The files beside *path* (named *shown*) that could be models by
    their names (:func:`scan_candidate_names`), less *exclude* (in any
    spelling that names it), as candidates; ``None`` when its directory
    cannot be listed (quietly: *path* was just read there) or holds over
    :data:`MAX_SIBLINGS` (one ``over-cap``, once, naming the folder as the
    user named it; ``DEBUG`` only when *quiet*: a model file of a format
    Pitloom reads is then listed alone)."""
    try:
        names = scan_candidate_names(
            path.parent, functools.partial(shown_beside, shown), folder_shown(shown)
        )
    except OSError:
        return None
    if exclude is not None:
        names = [name for name in names if not _is_named(exclude, name)]
    if len(names) > MAX_SIBLINGS:
        where = folder_shown(shown)
        if quiet:
            log.debug(
                "%s: over %d model files, none grouped", loggable(where), MAX_SIBLINGS
            )
            return None
        cap = Cap(MAX_SIBLINGS, "entry", "model-candidate", "DIR")
        warn_over_cap(log, cap, where, "its model files not grouped", once=True)
        return None
    return [
        local_model_candidate(path.with_name(name), shown=shown_beside(shown, name))
        for name in names
    ]


def own_container(folder: Path, shown: str) -> DirectoryCandidate | None:
    """The folder *folder* (named *shown*, ``.`` for the current one) as a
    container (a SavedModel, an Orbax step) when its marker shows one, for a
    plan of the files in it: its distribution path ``.``, as theirs is their
    name alone, and only its own files listed
    (:func:`~pitloom.extract.ai_model.directory_formats.container_part`);
    else ``None``."""
    found = recognise_on_disk(folder, shown)
    if found is None or not is_container(found.model_format):
        return None
    fmt = found.model_format
    candidate = local_directory_candidate(folder, shown, found, distribution_path=".")
    root = candidate.read_path or folder

    def own(rel: str) -> bool:
        return container_part(fmt, rel, lambda name: os.path.isfile(root / name))

    return dataclasses.replace(
        candidate, files=functools.partial(walk_directory, root, shown, None, own)
    )


def named_plan(path: Path, candidate: ModelCandidate, fmt: AiModelFormat) -> ScanPlan:
    """The grouping of the model file *path* (its *candidate*, of *fmt*)
    with the files and model directories beside it, and a container whose
    marker is beside it when the file or one beside it demotes one
    (:func:`~pitloom.extract._model_scan_plan.file_demotes`, the question
    the plan asks of every file: the named file by *fmt* whatever its name,
    so its bytes are grouped as under their conventional name; a file
    beside it by its name, then its header), each
    sniffed quietly, once; none unless the ``config.json`` beside it is a Hugging
    Face model config, nor when its directory cannot be listed (quietly: the
    file was just read there) or over :data:`MAX_SIBLINGS` files (one
    ``over-cap``, but for a file of a format Pitloom reads, listed alone:
    ``DEBUG`` only,
    :func:`~pitloom.extract.ai_model.format_roles.probes_beside_quietly`)."""
    ask = candidate.beside.model_config
    if ask is None or not ask():
        return ScanPlan()
    quiet = probes_beside_quietly(fmt)
    siblings = _siblings(path, candidate.physical_path, exclude=path, quiet=quiet)
    if siblings is None:
        return ScanPlan()
    where = folder_shown(candidate.physical_path)
    try:
        directories = child_directories(
            path.parent,
            functools.partial(shown_beside, candidate.physical_path),
            MAX_SIBLINGS,
            None if quiet else where,
        )
    except OSError:
        directories = []
    named = key_of(candidate)
    known = {named: fmt}

    def sniffed(sibling: ModelCandidate) -> AiModelFormat | None:
        found = quiet_format(sibling)
        if found is not None:
            known[key_of(sibling)] = found  # the plan does not sniff it again
        return found

    # Asked as the plan asks it: a container it would not demote is not built.
    demoting = file_demotes(candidate, lambda _: fmt, named=True) or any(
        file_demotes(sibling, sniffed) for sibling in siblings
    )
    container = own_container(path.parent, where) if demoting else None
    if container is not None:  # a read model file in it: no model directory
        directories.append(container)
    return plan_scan(
        [candidate, *siblings], known, directories=directories, named=named
    )


def has_model_suffix(name: str | os.PathLike[str]) -> bool:
    """Whether the file name *name* has the suffix of a model file of a
    supported format (:func:`~pitloom.core.ai_metadata.model_file_suffixes`,
    the suffix :func:`~pitloom.extract.model_target.is_model_file_target`
    reads a file by): a file so named, but not a model, is refused, not
    passed over."""
    return Path(name).suffix.lower() in model_file_suffixes()


def _outside_clone_folder(path: Path, root: Path | None) -> bool:
    """Whether, in a Git URL's clone, *path* is a link (not followed) or,
    under the folder *root*, no regular file inside it spelled as on disk
    (:func:`~pitloom.core.path_confine.regular_file_inside`): it is not
    opened. Elsewhere, ``False``."""
    if not in_remote_clone():
        return False
    if os.path.islink(path):
        return True
    if root is None:
        return False
    try:
        relative = path.relative_to(root).as_posix()
    except ValueError as exc:  # an absolute name replaced the folder
        reraise_internal(exc)
        return True
    return not regular_file_inside(root, relative)


def named_file(
    path: Path, shown: str, *, strict: bool, root: Path | None = None
) -> ModelFile | None:
    """The model file named *path*, by its content; ``None`` for a file that
    is plainly not a model, or is no regular file (gone, a folder, or in a
    Git URL's clone a link or a path out of the folder *root*, none of them
    opened), unless *strict*, which refuses it. A Git LFS pointer, or a
    header that contradicts a model suffix, is refused either way."""
    if _outside_clone_folder(path, root):
        if strict:
            raise input_not_found(MODEL_FILE_KIND, shown)
        return None
    if not strict and not os.path.isfile(path):
        return None
    require_model_file(path, shown)
    try:
        fmt = sniff_model_format(local_model_candidate(path, shown=shown))
    except NotAModel as exc:
        if strict or exc.reason == LFS_POINTER_REASON or exc.model_format is not None:
            refuse_not_a_model(path, exc, shown=shown)
        return None
    return ModelFile(path, shown, fmt)


def named_model_file(path: Path, shown: str) -> ModelFile | None:
    """The file at *path*, named on its own, as a model file when its header
    confirms a format (whatever its suffix: a GGUF file named ``x.dat`` is
    one); ``None`` for a file whose name no model file has
    (:func:`has_model_suffix`) and that is plainly not a model
    (``README.md``, ``pyproject.toml``), or is no regular file. Messages
    name it *shown*.

    Raises:
        pitloom.messages.CodedFileNotFoundError: *path*, with a model
            suffix, does not exist (``input-not-found``).
        ValueError: It has a model suffix and is not a model (an empty
            ``x.gguf``), or is a Git LFS pointer, or its header contradicts
            a model suffix: see :func:`refuse_not_a_model`.
        OSError: Its header cannot be read.
    """
    return named_file(path, shown, strict=has_model_suffix(path.name))
