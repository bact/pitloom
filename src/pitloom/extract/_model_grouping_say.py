# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a scan plan of :mod:`pitloom.extract._model_grouping` says beyond
the files it lists: a file named on its own that its directory's model
lists, and a container marker whose directory is no model directory (why,
and what became of its files).

See also: :mod:`pitloom.extract._model_grouping` (the plan these lines
describe).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence, Set
from typing import TYPE_CHECKING

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract._model_directory import DirectoryCandidate
from pitloom.extract._model_grouping import Demoted, Key, ScanPlan
from pitloom.messages import emit
from pitloom.messages.model_formats import (
    CONTAINER_BESIDE_SELF_DESCRIBING_LINE,
    CONTAINER_IN_PACKAGE_LINE,
    CONTAINER_NOT_GROUPED_LINE,
    CONTAINER_PRIMARY_NO_ENTRY_LINE,
    SERIALISATION_AMBIGUOUS,
    SERIALISATION_AMBIGUOUS_MARKER,
    SERIALISATIONS_NAMED_LINE,
)

if TYPE_CHECKING:
    from pitloom.extract.scan_candidates import ModelCandidate

__all__ = [
    "say_container_unlisted",
    "say_containers_left",
    "say_named_not_primary",
    "say_unlisted_containers",
]

log = logging.getLogger(__name__)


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
