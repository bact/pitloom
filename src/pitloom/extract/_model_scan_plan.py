# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The plan of one scan (:func:`plan_scan`): which candidates a scan reads,
which model directories it lists, and which files are listed under another
serialisation's model (:mod:`pitloom.extract._model_grouping`). The one
decision of a project or wheel scan, ``loom model`` on a file or a folder
and the ID registry's model walk.

**Model directories.** A bundle (``.mlpackage``, ``.mlmodelc``) confirmed by
its marker is one. A container (a SavedModel's ``saved_model.pb``, an Orbax
step's ``_CHECKPOINT_METADATA`` in a directory of any name) is one only when
its directory is no Python package or project
(:attr:`~pitloom.extract._model_directory.DirectoryCandidate.package_root`)
and no model file of a format Pitloom reads lies directly in it (its header
sniffed, quietly: :func:`file_demotes`, the one question a scan and a named
file ask); else it is :class:`~pitloom.extract._model_grouping.
Demoted`, and that read model file is read exactly as before. Only the
outermost model directories are listed. Beside the read model file its
folder's config describes, a model directory is listed under that file's
model, unless it is of that file's format family
(:func:`~pitloom.extract.ai_model.format_roles.format_family`: a Core ML
bundle beside a ``.mlmodel``), which stays its own model (ruling 5).

**Files.** A model file of a format Pitloom reads is a candidate wherever it
lies, inside a model directory too, and is read as before; one of a format
Pitloom does not read under a model directory is a file of that directory's
model only (:func:`~pitloom.extract.ai_model.format_roles.
inner_file_is_own_model`; an unread name is not even sniffed). Read files
of one model are each read and recorded as variants of its primary
(:mod:`pitloom.extract._model_variants`); in a single-model run (``loom
model``) one of a format recognised with no suffix of its own is listed
under that primary instead, as before it had a reader
(:func:`~pitloom.extract.ai_model.format_roles.listed_in_single_model`).

Nothing is sniffed but what a decision needs, each file once, quietly: the
read uses the format found (:attr:`~pitloom.extract._model_grouping.
ScanPlan.formats`), and a header that cannot be read, or is no model, is said
when the scan reads it, as before.

See also: :mod:`pitloom.extract.scanner` (the scan that reads the plan).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence, Set
from typing import TYPE_CHECKING

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract._hf_sidecar import SELF_DESCRIBING_FORMATS
from pitloom.extract._model_directory import (
    DirectoryCandidate,
    is_container,
    sorted_candidates,
    under_any,
)
from pitloom.extract._model_grouping import (
    Demoted,
    Folder,
    Key,
    Member,
    ScanPlan,
    anchors,
    folder_of,
    group_serialisations,
    key_of,
    member_order,
    own_folder,
)
from pitloom.extract._model_variants import variant_sets
from pitloom.extract.ai_model import detect_ai_model_format_from_header
from pitloom.extract.ai_model.format_roles import (
    demotes_container,
    format_family,
    inner_file_is_own_model,
)
from pitloom.extract.scan_candidates import is_model_candidate_name

if TYPE_CHECKING:
    from pitloom.extract.scan_candidates import ModelCandidate

__all__ = ["file_demotes", "plan_scan", "quiet_format"]


def quiet_format(candidate: ModelCandidate) -> AiModelFormat | None:
    """The format the header of *candidate* confirms, else ``None``, saying
    nothing: a file whose header cannot be read, or that is no model, is
    said when it is read, as before."""
    try:
        header = candidate.sniff()
    except OSError:
        return None
    fmt = detect_ai_model_format_from_header(
        header, candidate.distribution_path, sibling=candidate.sibling
    )
    return None if fmt == AiModelFormat.UNKNOWN else fmt


# pylint: disable-next=too-few-public-methods
class _Sniffed:
    """The formats one plan found, each candidate sniffed at most once."""

    def __init__(self, known: Mapping[Key, AiModelFormat]) -> None:
        self.found: dict[Key, AiModelFormat | None] = dict(known)

    def __call__(self, candidate: ModelCandidate) -> AiModelFormat | None:
        key = key_of(candidate)
        if key not in self.found:
            self.found[key] = quiet_format(candidate)
        return self.found[key]

    def confirmed(self) -> dict[Key, AiModelFormat]:
        """Each candidate's confirmed format, by key."""
        return {key: fmt for key, fmt in self.found.items() if fmt is not None}


def file_demotes(
    candidate: ModelCandidate,
    format_of: Callable[[ModelCandidate], AiModelFormat | None],
) -> bool:
    """Whether the file *candidate*, directly in a container's directory,
    makes it no model directory: its name could be a model's of a format
    Pitloom reads (:func:`~pitloom.extract.scan_candidates.
    is_model_candidate_name`, asked first: no other file is sniffed) and
    the format its header confirmed (*format_of*; ``None``: no format)
    demotes one
    (:func:`~pitloom.extract.ai_model.format_roles.demotes_container`).

    The one question of every site that decides a container (a scan's
    :func:`plan_scan`, and :func:`~pitloom.extract._model_named.named_plan`
    before it builds the container of a named file), so none builds a
    container the other would not demote."""
    if not is_model_candidate_name(candidate.distribution_path):
        return False
    fmt = format_of(candidate)
    return fmt is not None and demotes_container(fmt)


def _settle_containers(
    directories: Sequence[DirectoryCandidate],
    by_folder: Mapping[Folder, list[ModelCandidate]],
    sniffed: _Sniffed,
) -> tuple[list[DirectoryCandidate], list[tuple[DirectoryCandidate, bool]]]:
    """*directories* split into model directories and the containers that
    are none, each of those with whether it is a Python package (else a
    read model file lies in it)."""
    kept: list[DirectoryCandidate] = []
    demoted: list[tuple[DirectoryCandidate, bool]] = []
    for directory in sorted(directories, key=key_of):
        if not is_container(directory.model_format):
            kept.append(directory)
        elif directory.package_root:
            demoted.append((directory, True))
        elif any(
            file_demotes(candidate, sniffed)
            for candidate in by_folder.get(own_folder(directory), [])
        ):
            demoted.append((directory, False))
        else:
            kept.append(directory)
    return kept, demoted


def _files(
    candidates: Sequence[ModelCandidate],
    models: Sequence[DirectoryCandidate],
    sniffed: _Sniffed,
) -> list[ModelCandidate]:
    """The *candidates* a scan reads, in path order: under a model directory
    of *models*, only one of a format Pitloom reads (or whose header is said
    when read)."""
    inside = frozenset(model.distribution_path for model in models)
    files: list[ModelCandidate] = []
    for candidate in sorted(candidates, key=key_of):
        if under_any(candidate.distribution_path, inside):
            if not is_model_candidate_name(candidate.distribution_path):
                continue  # a file of the directory's model
            fmt = sniffed(candidate)
            if fmt is not None and not inner_file_is_own_model(fmt):
                continue
        files.append(candidate)
    return files


# pylint: disable-next=too-few-public-methods
class _Evidence:
    """Whether a folder's ``config.json`` is a Hugging Face model config,
    asked of its first candidate by path, once per folder."""

    def __init__(self, by_folder: Mapping[Folder, list[ModelCandidate]]) -> None:
        self.by_folder = by_folder
        self.found: dict[Folder, bool] = {}

    def __call__(self, folder: Folder) -> bool:
        if folder not in self.found:
            group = self.by_folder.get(folder, [])
            ask = group[0].model_config if group else None
            self.found[folder] = ask is not None and ask()
        return self.found[folder]


def _primaries(
    members: Sequence[Member], *, single_model: bool
) -> dict[Folder, Member]:
    """Each folder's primary read model file among *members* that the
    folder's config describes (:func:`~pitloom.extract._model_grouping.
    anchors`, for a *single_model* run or a scan), by folder: one pass."""
    by_folder: dict[Folder, list[Member]] = {}
    for member in anchors(members, single_model=single_model):
        by_folder.setdefault(member.folder, []).append(member)
    return {folder: min(group, key=member_order) for folder, group in by_folder.items()}


def _attach_directories(
    models: Sequence[DirectoryCandidate],
    primaries: Mapping[Folder, Member],
    configured: Callable[[Folder], bool],
) -> tuple[dict[Key, tuple[DirectoryCandidate, ...]], dict[Key, Key]]:
    """Each model directory of *models* of a format met once in its folder,
    whose folder's config is a model's and holds a read model file the
    config describes, under that folder's primary read file; never one of
    the primary's format family (:func:`~pitloom.extract.ai_model.
    format_roles.format_family`: one format for ruling 5)."""
    by_folder: dict[Folder, list[DirectoryCandidate]] = {}
    for model in models:
        by_folder.setdefault(folder_of(model), []).append(model)
    attached: dict[Key, list[DirectoryCandidate]] = {}
    primary_of: dict[Key, Key] = {}
    for folder, group in sorted(by_folder.items()):
        primary = primaries.get(folder) if configured(folder) else None
        if primary is None:
            continue
        family = format_family(primary.model_format)
        seen = Counter(model.model_format for model in group)
        for model in group:
            if seen[model.model_format] == 1 and (
                format_family(model.model_format) != family
            ):
                attached.setdefault(primary.key, []).append(model)
                primary_of[key_of(model)] = primary.key
    return {k: tuple(v) for k, v in attached.items()}, primary_of


def _members(
    beside: set[Folder], configured: _Evidence, sniffed: _Sniffed
) -> list[Member]:
    """The grouping members among the files *configured* holds by folder:
    those of a folder with two or more of them, or beside a model directory
    or a container (*beside*), whose config is a model's, each with the
    format its header confirmed."""
    members: list[Member] = []
    for folder, group in sorted(configured.by_folder.items()):
        if (len(group) > 1 or folder in beside) and configured(folder):
            for candidate in group:
                fmt = sniffed(candidate)
                if fmt is not None:
                    members.append(Member(key_of(candidate), folder, fmt))
    return members


def _settled(
    directory: DirectoryCandidate,
    package: bool,
    primaries: Mapping[Folder, Member],
    self_described: Set[Folder],
) -> Demoted:
    """The :class:`~pitloom.extract._model_grouping.Demoted` record of the
    container *directory* (a Python package's when *package*): the primary
    of its folder that lists its own files (*primaries* has one only where
    the folder's config is a model's), else none, and whether, with none, a
    model file that describes itself is there (*self_described*: found
    among the files present, never inferred from the lack of a primary)."""
    folder = own_folder(directory)
    primary = primaries.get(folder)
    key = None if primary is None else primary.key
    return Demoted(
        directory, package, key, primary is None and folder in self_described
    )


def _self_described(members: Sequence[Member]) -> frozenset[Folder]:
    """The folders of *members* (each of a folder whose config is a
    model's) that hold a model file of a format that describes itself
    (:data:`~pitloom.extract._hf_sidecar.SELF_DESCRIBING_FORMATS`)."""
    return frozenset(
        m.folder for m in members if m.model_format in SELF_DESCRIBING_FORMATS
    )


def plan_scan(
    candidates: Sequence[ModelCandidate],
    known: Mapping[Key, AiModelFormat] | None = None,
    directories: Sequence[DirectoryCandidate] = (),
    *,
    single_model: bool,
) -> ScanPlan:
    """The plan of a scan of *candidates* (each :data:`~pitloom.extract.
    _model_grouping.Key` once) and of the model *directories* confirmed by
    their markers (the module docstring has the rules). A candidate whose
    format is *known* (by key) is not sniffed again; elsewhere only the
    candidates of a directory where something could be grouped, or that
    decide a container, are sniffed, quietly. *single_model*: the plan of a
    run that lists one model (``loom model`` on a file or a folder), which
    lists the files of
    :func:`~pitloom.extract.ai_model.format_roles.listed_in_single_model`
    under the primary beside them; a project or wheel scan, or the ID
    registry's walk, reads them as their own models."""
    sniffed = _Sniffed(known or {})
    kept, demoted = _settle_containers(directories, _by_folder(candidates), sniffed)
    models = sorted_candidates(kept)
    files = _files(candidates, models, sniffed)
    configured = _Evidence(_by_folder(files))
    beside = {folder_of(model) for model in models}
    beside.update(own_folder(directory) for directory, _ in demoted)
    members = _members(beside, configured, sniffed)
    primaries = _primaries(members, single_model=single_model)
    attached, primary_of = _attach_directories(models, primaries, configured)
    self_described = _self_described(members)
    settled = tuple(
        _settled(directory, package, primaries, self_described)
        for directory, package in demoted
    )
    return ScanPlan(
        group_serialisations(members, configured, single_model=single_model),
        sniffed.confirmed(),
        {key_of(c): c for c in candidates},
        attached,
        primary_of,
        tuple(files),
        tuple(models),
        settled,
        variant_sets(members, configured),
    )


def _by_folder(
    candidates: Sequence[ModelCandidate],
) -> dict[Folder, list[ModelCandidate]]:
    """*candidates* by folder, each folder's in path order."""
    found: dict[Folder, list[ModelCandidate]] = {}
    for candidate in sorted(candidates, key=key_of):
        found.setdefault(folder_of(candidate), []).append(candidate)
    return found
