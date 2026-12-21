# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The format-only entry of a model the scanner did not read, and the
source outcome that says why.

A source outcome names the file by its path inside what holds it (a
wheel, a Git URL's repository) and that by ``Container``: a wheel's
canonical file name from its own metadata
(:func:`pitloom.core.wheel_canonical_name.wheel_canonical_name`), a
repository's URL without its user information
(:func:`pitloom.core.clone_mark.remote_clone_url`): ``Source:
demo/a/m.gguf | Kind: artifact-content | Container:
demo-1.0-py3-none-any.whl | Outcome: refused | Reason: ...``.

See also: :mod:`pitloom.extract.scanner` (the caller) and
:mod:`pitloom.core.claim._outcome` (the string).
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Final

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.claim import (
    KIND_ARTIFACT_CONTENT,
    OUTCOME_FAILED,
    OUTCOME_REFUSED,
    Outcome,
    SourceOutcome,
    SourceRef,
)
from pitloom.core.claim.outcome_names import REASON_NO_READER
from pitloom.core.source_path import label_names

if TYPE_CHECKING:
    from pitloom.extract.scan_candidates import ModelCandidate

__all__ = [
    "NO_READER",
    "candidate_outcome",
    "format_only",
    "no_reader",
    "no_reader_outcome",
    "set_paths",
    "source_outcome",
]


#: The outcome and the reason of a model in a recognised format Pitloom has
#: no reader for: Pitloom went to the source and took no fact from it, and
#: no install and no option changes that. The one place that pairs them.
NO_READER: Final[tuple[Outcome, str]] = (OUTCOME_FAILED, REASON_NO_READER)


def source_outcome(
    label: str,
    outcome: Outcome,
    reason: str,
    container: str | None = None,
    note: str | None = None,
    *,
    listed: str | None = None,
) -> SourceOutcome:
    """The source outcome of a model file Pitloom did not read, or not in
    full, for *reason*: the file, named *label* (its path inside
    *container*, the wheel or repository that holds it, when there is
    one), as its own content (``artifact-content``), *outcome*
    (``refused``, ``partial``, ``failed``); *note*, a limit reached or the
    library at fault; *listed*, the name of a file on disk as its
    directory lists it, when that differs. The one builder of
    :attr:`pitloom.core.ai_metadata.AiModelMetadata.source_outcome`."""
    source = SourceRef(
        label=label, kind=KIND_ARTIFACT_CONTENT, container=container, listed=listed
    )
    return SourceOutcome(source=source, outcome=outcome, reason=reason, note=note)


def own_source(candidate: ModelCandidate) -> SourceRef:
    """How a claim names *candidate*'s file when nothing holds it: by its
    name. Of the user's own file on disk
    (:attr:`~pitloom.extract.scan_candidates.ModelCandidate.disk`) the name is
    NFC, with the name as its directory lists it when that differs
    (:func:`pitloom.core.source_path.label_names`); a file read under
    another name (a typed letter case) has no listed form of this one."""
    name = PurePosixPath(candidate.distribution_path).name
    if not candidate.disk or candidate.read_path is None:
        return SourceRef(label=name)
    names = label_names(name, candidate.read_path, None)
    return SourceRef(label=names.label, listed=names.listed)


def candidate_outcome(
    candidate: ModelCandidate, outcome: Outcome, reason: str, note: str | None = None
) -> SourceOutcome:
    """:func:`source_outcome` of *candidate*'s file: labelled by its
    :attr:`~pitloom.extract.scan_candidates.ModelCandidate.source_label` (none:
    the file's name) in its ``container``; *note* after its
    ``container_note``, when both are there."""
    own = SourceRef(label=candidate.source_label or "")
    if candidate.source_label is None:  # no path inside a container: its name
        own = own_source(candidate)
    notes = [text for text in (candidate.container_note, note) if text]
    return source_outcome(
        own.label,
        outcome,
        reason,
        candidate.container,
        "; ".join(notes) or None,
        listed=own.listed,
    )


def set_paths(info: AiModelFormatInfo, candidate: ModelCandidate) -> None:
    """Record the candidate's stable names on *info*, and how its claims
    name the file and what holds it."""
    info.file_name = PurePosixPath(candidate.distribution_path).name
    info.source_label = candidate.source_label
    if candidate.source_label is None and candidate.disk:
        own = own_source(candidate)
        if own.label != info.file_name:  # a name not in NFC: its NFC label
            info.source_label, info.source_listed = own.label, own.listed
            info.file_name = own.label  # the name a stem, an id or a PURL is of
    info.container = candidate.container
    info.file_path_relative = candidate.distribution_path
    info.physical_path = candidate.physical_path


def format_only(
    fmt: AiModelFormat,
    candidate: ModelCandidate,
    reason: str | None = None,
    *,
    outcome: Outcome = OUTCOME_REFUSED,
    note: str | None = None,
) -> AiModelMetadata:
    """A format-only entry: the model's file and format, no metadata read;
    with *reason*, the file's source outcome *outcome* for it and its
    *note* (:func:`candidate_outcome`)."""
    stub = AiModelMetadata(format_info=AiModelFormatInfo(model_format=fmt))
    set_paths(stub.format_info, candidate)
    if reason is not None:
        stub.source_outcome.append(candidate_outcome(candidate, outcome, reason, note))
    return stub


def no_reader_outcome(
    label: str,
    container: str | None = None,
    note: str | None = None,
    *,
    listed: str | None = None,
) -> SourceOutcome:
    """:func:`source_outcome` of a model in a recognised format Pitloom has
    no reader for (:data:`NO_READER`), named *label*: a model file, or the
    directory that is the model (a directory is then the source)."""
    outcome, reason = NO_READER
    return source_outcome(label, outcome, reason, container, note, listed=listed)


def no_reader(fmt: AiModelFormat, candidate: ModelCandidate) -> AiModelMetadata:
    """The format-only entry of *candidate*'s file, of the recognised format
    *fmt* Pitloom has no reader for, with its source outcome
    (:data:`NO_READER`): the file is listed, and no fact is taken from its
    content."""
    outcome, reason = NO_READER
    return format_only(fmt, candidate, reason, outcome=outcome)
