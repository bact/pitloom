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
from typing import TYPE_CHECKING

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.claim import (
    KIND_ARTIFACT_CONTENT,
    OUTCOME_REFUSED,
    Outcome,
    SourceOutcome,
    SourceRef,
)

if TYPE_CHECKING:
    from pitloom.extract.scanner import ModelCandidate

__all__ = [
    "candidate_outcome",
    "format_only",
    "set_paths",
    "source_outcome",
]


def source_outcome(
    label: str,
    outcome: Outcome,
    reason: str,
    container: str | None = None,
    note: str | None = None,
) -> SourceOutcome:
    """The source outcome of a model file Pitloom did not read, or not in
    full, for *reason*: the file, named *label* (its path inside
    *container*, the wheel or repository that holds it, when there is
    one), as its own content (``artifact-content``), *outcome*
    (``refused``, ``partial``, ``failed``); *note*, a limit reached or the
    library at fault. The one builder of
    :attr:`pitloom.core.ai_metadata.AiModelMetadata.source_outcome`."""
    source = SourceRef(label=label, kind=KIND_ARTIFACT_CONTENT, container=container)
    return SourceOutcome(source=source, outcome=outcome, reason=reason, note=note)


def candidate_outcome(
    candidate: ModelCandidate, outcome: Outcome, reason: str, note: str | None = None
) -> SourceOutcome:
    """:func:`source_outcome` of *candidate*'s file: labelled by its
    :attr:`~pitloom.extract.scanner.ModelCandidate.source_label` (none:
    the file's name) in its ``container``; *note* after its
    ``container_note``, when both are there."""
    label = candidate.source_label
    if label is None:  # no path inside a container known: its name
        label = PurePosixPath(candidate.distribution_path).name
    notes = [text for text in (candidate.container_note, note) if text]
    return source_outcome(
        label, outcome, reason, candidate.container, "; ".join(notes) or None
    )


def set_paths(info: AiModelFormatInfo, candidate: ModelCandidate) -> None:
    """Record the candidate's stable names on *info*, and how its claims
    name the file and what holds it."""
    info.file_name = PurePosixPath(candidate.distribution_path).name
    info.source_label = candidate.source_label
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
