# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One model in several serialisations: which model files of a directory are
one model, which of them is the model's package (its primary), and the
record of the others on the primary's metadata. The one rule of every
surface: a project or wheel scan (:func:`~pitloom.extract.scanner.
discover_ai_models`), ``loom model`` on a file or a folder, and the ID
registry's model walk, through the one plan
(:func:`~pitloom.extract._model_scan_plan.plan_scan`).

**Same model.** Model files are serialisations of one model only when they
are in one directory (the same directory in the distribution and on disk)
whose ``config.json`` is a Hugging Face model config (a JSON object with a
string ``model_type`` or a list ``architectures``:
:attr:`~pitloom.extract.scan_candidates.ModelCandidate.model_config`; an
app's ``config.json`` is not), and they are of different formats: two files
of one format are never serialisations of each other, each stays its own
model. Nothing else is evidence: files in different directories never are.

**What is grouped.** Only a file in a format Pitloom recognises but does
not read (:func:`~pitloom.extract.ai_model.format_roles.
attached_as_serialisation`) is listed under another; a serialisation
Pitloom reads stays its own model, as before, and is recorded as a variant
of the primary
(:mod:`pitloom.extract._model_variants`); but in a run that lists one model
(``loom model``), a file of a format recognised with no suffix of its own
(:func:`~pitloom.extract.ai_model.format_roles.listed_in_single_model`, a
``.tflite``) is grouped as it was before Pitloom read it: listed, not read,
and never the primary. In a directory with such a ``config.json``:

- with a read model file the folder's config describes
  (:func:`~pitloom.extract.ai_model.format_roles.may_anchor`; any read
  format but GGUF, which describes itself:
  :data:`~pitloom.extract._hf_sidecar.SELF_DESCRIBING_FORMATS`), every unread
  file of a format met once there is a file of the primary of those read
  files;
- with none, and two or more unread files of formats met once, the primary
  of those is the model's package and the others are its files;
- a lone unread file is its own model, as before;
- a model directory (:mod:`pitloom.extract._model_directory`) beside such a
  read model file is another serialisation of it: its files are files of
  that file's model. Beside none it is its own model: never under an unread
  file or another directory (three ``.mlmodelc`` beside one ``config.json``
  are the encoder, decoder and preprocessor of a pipeline, not three
  serialisations of one model);
- a container marker (``saved_model.pb``, ``_CHECKPOINT_METADATA``) in the
  read model file's own directory: the container's own files are files of
  that model. Without the evidence they are left as they are, said in one
  ``INFO:`` (:func:`say_unlisted_containers`), with its reason (no such
  config; only GGUF files read there); so they are when that model file
  gives no entry, said after the read (:func:`say_containers_left`).

**The primary** is the first by :func:`primary_rank` (safetensors, GGUF,
ONNX, PyTorch, then every other format by name: of the unread ones Core ML,
Flax, OpenVINO IR, ``rust_model.ot``), then by distribution
path, then by the stable physical path (:data:`Key`): never by scan order.

A file grouped under a primary gives no entry and no ``reader-missing``
line: its record is a :class:`~pitloom.core.model_companion.CompanionFile`
of the primary (:func:`~pitloom.extract._sidecar_only_entry.
serialisation_files`), said in one ``INFO:`` per model. When the primary
gives no entry, the files grouped under it are listed as if ungrouped
(:func:`~pitloom.extract.scanner.discover_ai_models`).

See also: :mod:`pitloom.core.model_companion` (the record) and
:mod:`pitloom.assemble.spdx3._ai_contained_files` (its SPDX mapping).
"""

from __future__ import annotations

import functools
import logging
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence, Set
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Final, NamedTuple

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.model_companion import CompanionFile
from pitloom.extract._hf_sidecar import SELF_DESCRIBING_FORMATS, shown_beside
from pitloom.extract._model_directory import (
    DirectoryCandidate,
    container_serialisation_files,
    directory_serialisation_files,
)
from pitloom.extract._sidecar_only_entry import serialisation_files
from pitloom.extract.ai_model.format_roles import (
    attached_as_serialisation,
    listed_in_single_model,
    may_anchor,
)
from pitloom.messages import emit
from pitloom.messages.model_formats import (
    CONTAINER_BESIDE_SELF_DESCRIBING_LINE,
    CONTAINER_IN_PACKAGE_LINE,
    CONTAINER_NOT_GROUPED_LINE,
    CONTAINER_PRIMARY_NO_ENTRY_LINE,
    SERIALISATION_AMBIGUOUS,
    SERIALISATION_AMBIGUOUS_MARKER,
    SERIALISATION_NOT_LISTED_LINE,
    SERIALISATIONS_LISTED_LINE,
    SERIALISATIONS_NAMED_LINE,
)

if TYPE_CHECKING:
    from pitloom.extract.scan_candidates import ModelCandidate

__all__ = [
    "PRIMARY_ORDER",
    "Demoted",
    "Folder",
    "Grouping",
    "Key",
    "Member",
    "ScanPlan",
    "anchors",
    "attach_planned",
    "folder_of",
    "group_serialisations",
    "key_of",
    "member_order",
    "own_folder",
    "primary_rank",
    "say_container_unlisted",
    "say_containers_left",
    "say_named_not_primary",
    "say_unlisted_containers",
]

log = logging.getLogger(__name__)

#: The formats a folder's primary is chosen from first, in this order; every
#: other format follows by its name (:func:`primary_rank`).
PRIMARY_ORDER: Final = (
    AiModelFormat.SAFETENSORS,
    AiModelFormat.GGUF,
    AiModelFormat.ONNX,
    AiModelFormat.PYTORCH,
)


def primary_rank(fmt: AiModelFormat) -> tuple[int, str]:
    """The place of *fmt* in the primary order: its index in
    :data:`PRIMARY_ORDER`, else after them all, by format name."""
    if fmt in PRIMARY_ORDER:
        return (PRIMARY_ORDER.index(fmt), str(fmt))
    return (len(PRIMARY_ORDER), str(fmt))


#: A model file's identity in a grouping: its distribution path and its
#: stable physical path (a scan's sort key, so two files never share one).
Key = tuple[str, str]
#: A directory in the distribution and on disk (its stable physical path,
#: with no separator at its end; ``.`` for none): two files are in one
#: directory only when both agree.
Folder = tuple[str, str]


def _folder(distribution: str, physical: str) -> Folder:
    """The :data:`Folder` of the distribution directory *distribution* and
    the physical one *physical*, each spelt one way."""
    return (distribution or ".", physical.rstrip("/\\") or ".")


def key_of(candidate: ModelCandidate | DirectoryCandidate) -> Key:
    """The :data:`Key` of *candidate*."""
    return (candidate.distribution_path, candidate.physical_path)


def folder_of(candidate: ModelCandidate | DirectoryCandidate) -> Folder:
    """The directory *candidate* is in (its stable physical path cut after
    its last separator, of this system's or ``/``)."""
    distribution = PurePosixPath(candidate.distribution_path).parent.as_posix()
    return _folder(distribution, shown_beside(candidate.physical_path, ""))


def own_folder(directory: DirectoryCandidate) -> Folder:
    """The :data:`Folder` the model directory *directory* is."""
    return _folder(directory.distribution_path, directory.physical_path)


class Member(NamedTuple):
    """A model file, as the grouping rule sees it.

    Attributes:
        key: Its :data:`Key`; the order of paths.
        folder: Its directory (:data:`Folder`).
        model_format: The format its header confirmed.
    """

    key: Key
    folder: Folder
    model_format: AiModelFormat


def member_order(member: Member) -> tuple[tuple[int, str], Key]:
    """The primary order of *member*: format (:func:`primary_rank`), then
    path."""
    return (primary_rank(member.model_format), member.key)


@dataclass(frozen=True)
class Grouping:
    """Which files are listed under which primary.

    Attributes:
        attached: Each primary's key to the keys of its files, in path
            order.
        primary_of: Each such file's key to its primary's key.
    """

    attached: Mapping[Key, tuple[Key, ...]] = field(default_factory=dict)
    primary_of: Mapping[Key, Key] = field(default_factory=dict)


def anchors(group: Iterable[Member], *, single_model: bool) -> list[Member]:
    """The read model files of *group* that the folder's ``config.json``
    describes: any but a format that describes itself, and in a
    *single_model* run none listed there as another serialisation
    (:func:`~pitloom.extract.ai_model.format_roles.listed_in_single_model`):
    such a run groups them as before they had a reader, so a file named
    there lists what it listed then."""
    return [
        m
        for m in group
        if may_anchor(m.model_format)
        and m.model_format not in SELF_DESCRIBING_FORMATS
        and not (single_model and listed_in_single_model(m.model_format))
    ]


def _listed_under_primary(fmt: AiModelFormat, *, single_model: bool) -> bool:
    """Whether a file of *fmt*, beside its folder's primary, is listed under
    it as another serialisation, not read: a format Pitloom does not read
    (:func:`~pitloom.extract.ai_model.format_roles.attached_as_serialisation`),
    and in a *single_model* run (``loom model``) one of
    :func:`~pitloom.extract.ai_model.format_roles.listed_in_single_model`."""
    return attached_as_serialisation(fmt) or (
        single_model and listed_in_single_model(fmt)
    )


def group_serialisations(
    members: Iterable[Member],
    configured: Callable[[Folder], bool],
    *,
    single_model: bool = False,
) -> Grouping:
    """The grouping of *members* by the module's rule: per directory, its
    files listed under a primary (:func:`_listed_under_primary`, in a
    *single_model* run or a scan) of a format met once there under its
    primary, when the directory's ``config.json`` is a model's
    (*configured*, asked only where a file would be grouped). Whatever the
    order of *members*."""
    by_folder: dict[Folder, list[Member]] = {}
    for member in members:
        by_folder.setdefault(member.folder, []).append(member)
    attached: dict[Key, tuple[Key, ...]] = {}
    primary_of: dict[Key, Key] = {}
    for folder in sorted(by_folder):
        group = sorted(by_folder[folder], key=lambda m: m.key)
        unread = [
            m
            for m in group
            if _listed_under_primary(m.model_format, single_model=single_model)
        ]
        seen = Counter(m.model_format for m in unread)
        once = [m for m in unread if seen[m.model_format] == 1]
        found = anchors(group, single_model=single_model)
        if not once or (not found and len(once) < 2):
            continue
        primary = min(found or once, key=member_order)
        grouped = tuple(m.key for m in once if m is not primary)
        if not grouped or not configured(folder):
            continue
        attached[primary.key] = grouped
        primary_of.update(dict.fromkeys(grouped, primary.key))
    return Grouping(attached, primary_of)


@dataclass(frozen=True)
class Demoted:
    """A container marker (a SavedModel's, an Orbax step's) whose directory
    is no model directory.

    Attributes:
        directory: The directory, as confirmed by its marker.
        package: Why: it is a Python package or project; else a model file
            of a format Pitloom reads lies directly in it.
        primary: The read model file whose package lists the container's
            own files (the folder's evidence held), else ``None``: left as
            they are.
        self_describing: Whether the folder's ``config.json`` is a Hugging
            Face model config, no file there is one it describes (no
            primary) and a model file that describes itself (GGUF) is
            there: found among the files present, so the line that names
            that format is said only where one is.
    """

    directory: DirectoryCandidate
    package: bool
    primary: Key | None = None
    self_describing: bool = False


@dataclass(frozen=True)
class ScanPlan:
    """The grouping of one scan's candidates.

    Attributes:
        grouping: Which file is listed under which primary.
        formats: The format each sniffed candidate's header confirmed, by
            key: a scan reads it with that format, not sniffing it again.
        candidates: Each candidate by key.
        directories: Each primary's key to the model directories listed as
            its other serialisations, in path order.
        directory_primary: Each such directory's key to its primary's key.
        variants: Each primary read model file's key to the keys of the read
            files that are variants of its model, in path order
            (:func:`~pitloom.extract._model_variants.variant_sets`).
        files: The candidates a scan lists or reads, in path order: none
            under a model directory in a format Pitloom does not read (a
            file of it).
        models: The model directories a scan lists, outermost only, in path
            order (a container with a read model file in it, or in a
            Python package, is none).
        demoted: The containers that are no model directory, in path order.
    """

    grouping: Grouping = field(default_factory=Grouping)
    formats: Mapping[Key, AiModelFormat] = field(default_factory=dict)
    candidates: Mapping[Key, ModelCandidate] = field(default_factory=dict)
    directories: Mapping[Key, tuple[DirectoryCandidate, ...]] = field(
        default_factory=dict
    )
    directory_primary: Mapping[Key, Key] = field(default_factory=dict)
    files: tuple[ModelCandidate, ...] = ()
    models: tuple[DirectoryCandidate, ...] = ()
    demoted: tuple[Demoted, ...] = ()
    variants: Mapping[Key, tuple[Key, ...]] = field(default_factory=dict)

    def is_attached(self, candidate: ModelCandidate | DirectoryCandidate) -> bool:
        """Whether *candidate* is listed as a file of another's model."""
        if isinstance(candidate, DirectoryCandidate):
            return key_of(candidate) in self.directory_primary
        return key_of(candidate) in self.grouping.primary_of

    def primary_of(self, candidate: ModelCandidate | DirectoryCandidate) -> Key | None:
        """The key of the primary *candidate* is listed under, else
        ``None``."""
        if isinstance(candidate, DirectoryCandidate):
            return self.directory_primary.get(key_of(candidate))
        return self.grouping.primary_of.get(key_of(candidate))

    def format_of(self, candidate: ModelCandidate) -> AiModelFormat | None:
        """The format *candidate*'s header confirmed when it was sniffed for
        the plan, else ``None``."""
        return self.formats.get(key_of(candidate))

    @functools.cached_property
    def _containers(self) -> dict[Key, list[DirectoryCandidate]]:
        """Each primary's key to the containers whose own files it lists."""
        found: dict[Key, list[DirectoryCandidate]] = {}
        for demoted in self.demoted:
            if demoted.primary is not None:
                found.setdefault(demoted.primary, []).append(demoted.directory)
        return found

    def containers_of(self, key: Key) -> list[DirectoryCandidate]:
        """The containers whose own files the primary *key* lists (at most
        one: the container of the primary's own directory)."""
        return self._containers.get(key, [])


def attach_planned(
    meta: AiModelMetadata, candidate: ModelCandidate, plan: ScanPlan
) -> None:
    """Record on *meta*, the entry of *candidate*, its other serialisations
    that *plan* lists under it, files, model directories and a container in
    its own directory (each file measured, its format and how it was
    recognised kept), sorted with its other companion files by role then
    name, and say so in one ``INFO:``; nothing for a candidate with none. A
    directory whose listing met a problem is not listed, said in its own
    ``INFO:``."""
    key = key_of(candidate)
    others = plan.grouping.attached.get(key, ())
    if not others and key not in plan.directories and not plan.containers_of(key):
        return
    files = list(meta.companion_files)
    for other in others:
        files.extend(serialisation_files(plan.candidates[other], plan.formats[other]))
    formats = [str(plan.formats[other]) for other in others]
    for directory, listed in _listed_directories(candidate, plan):
        files.extend(listed)
        formats.append(str(directory.model_format))
    if not formats:
        return
    meta.companion_files = sorted(files, key=lambda f: (f.role, f.name))
    emit(
        log,
        SERIALISATION_AMBIGUOUS,
        logging.INFO,
        line=SERIALISATIONS_LISTED_LINE,
        file=candidate.physical_path,
        number=len(formats),
        formats=sorted(set(formats)),
    )


def _listed_directories(
    candidate: ModelCandidate, plan: ScanPlan
) -> list[tuple[DirectoryCandidate, list[CompanionFile]]]:
    """The model directories and the container that *plan* lists under
    *candidate*, each with its files; one whose listing met a problem is
    left out, said in one ``INFO:`` naming why."""
    key = key_of(candidate)
    found: list[tuple[DirectoryCandidate, list[CompanionFile]]] = []
    for directory, (listed, problem) in [
        *((d, directory_serialisation_files(d)) for d in plan.directories.get(key, ())),
        *((c, container_serialisation_files(c)) for c in plan.containers_of(key)),
    ]:
        if problem is None:
            found.append((directory, listed))
            continue
        emit(
            log,
            SERIALISATION_AMBIGUOUS,
            logging.INFO,
            line=SERIALISATION_NOT_LISTED_LINE,
            file=directory.physical_path,
            files=candidate.physical_path,
            why=problem,
        )
    return found


def say_named_not_primary(
    candidate: ModelCandidate | DirectoryCandidate,
    plan: ScanPlan,
    *,
    shown: str | None = None,
) -> None:
    """Say, in one ``INFO:``, that *candidate*, named on its own (as *shown*,
    default its physical path) and listed as its own model, is a file of its
    directory's model in *plan*; nothing when it is not."""
    primary = plan.primary_of(candidate)
    if primary is None:
        return
    emit(
        log,
        SERIALISATION_AMBIGUOUS,
        logging.INFO,
        line=SERIALISATIONS_NAMED_LINE,
        file=candidate.physical_path if shown is None else shown,
        files=plan.candidates[primary].physical_path,
    )


def say_container_unlisted(
    shown: str, fmt: AiModelFormat, *, package: bool, self_describing: bool = False
) -> None:
    """Say, in one ``INFO:``, that the directory *shown* holds the marker of
    the container format *fmt* but is no model directory, and why: it is a
    Python package or project (*package*); else a model file Pitloom reads
    is in it, and either that file describes itself (*self_describing*: a
    GGUF file, which the folder's config does not describe) or nothing
    shows they are one model. Its files are left as they are."""
    if package:
        line = CONTAINER_IN_PACKAGE_LINE
    elif self_describing:
        line = CONTAINER_BESIDE_SELF_DESCRIBING_LINE
    else:
        line = CONTAINER_NOT_GROUPED_LINE
    emit(
        log,
        SERIALISATION_AMBIGUOUS_MARKER,
        logging.INFO,
        line=line,
        file=shown,
        format=fmt,
    )


def say_unlisted_containers(demoted: Sequence[Demoted]) -> None:
    """:func:`say_container_unlisted` for each container of *demoted* whose
    files are left as they are (none listed under a model)."""
    for found in demoted:
        if found.primary is None:
            directory = found.directory
            say_container_unlisted(
                directory.physical_path,
                directory.model_format,
                package=found.package,
                self_describing=found.self_describing,
            )


def say_containers_left(plan: ScanPlan, listed: Set[Key]) -> None:
    """Say, in one ``INFO:`` each, after the scan's reads, that a container
    of *plan* whose files its primary would list is left as it is: that
    primary gave no entry (its key not in *listed*)."""
    for found in plan.demoted:
        if found.primary is None or found.primary in listed:
            continue
        directory = found.directory
        emit(
            log,
            SERIALISATION_AMBIGUOUS_MARKER,
            logging.INFO,
            line=CONTAINER_PRIMARY_NO_ENTRY_LINE,
            file=directory.physical_path,
            format=directory.model_format,
            files=plan.candidates[found.primary].physical_path,
        )
