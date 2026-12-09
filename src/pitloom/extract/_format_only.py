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
    SourceOutcome,
    SourceRef,
)

if TYPE_CHECKING:
    from pitloom.extract.scanner import ModelCandidate

__all__ = ["format_only", "refused_source", "set_paths"]


def refused_source(
    label: str, reason: str, container: str | None = None, note: str | None = None
) -> SourceOutcome:
    """The source outcome of a model file Pitloom did not read, for
    *reason* (``over-model-extract-size``, ``reader-not-run``): the file,
    named *label* (its path inside *container*, the wheel or repository
    that holds it, when there is one), as its own content (``artifact-content``),
    ``refused``; *note*, the limit a name in it reached. The one builder of
    :attr:`pitloom.core.ai_metadata.AiModelMetadata.source_outcome`."""
    source = SourceRef(label=label, kind=KIND_ARTIFACT_CONTENT, container=container)
    return SourceOutcome(
        source=source, outcome=OUTCOME_REFUSED, reason=reason, note=note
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
    fmt: AiModelFormat, candidate: ModelCandidate, reason: str | None = None
) -> AiModelMetadata:
    """A format-only entry: the model's file and format, no metadata read;
    with *reason*, the file's source outcome ``refused`` for it, labelled
    by :attr:`~pitloom.extract.scanner.ModelCandidate.source_label` (none:
    the file's name) in its ``container``, with its ``container_note``."""
    stub = AiModelMetadata(format_info=AiModelFormatInfo(model_format=fmt))
    set_paths(stub.format_info, candidate)
    if reason is not None:
        label = candidate.source_label
        if label is None:  # no path inside a container known: its name
            label = PurePosixPath(candidate.distribution_path).name
        outcome = refused_source(
            label, reason, candidate.container, candidate.container_note
        )
        stub.source_outcome.append(outcome)
    return stub
