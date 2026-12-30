# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The in-tree ``.egg-info``/``.dist-info`` folders of a project that lost to
another (:mod:`pitloom.extract.project.installed`): the version each states, as
a candidate of the ``conflict/1`` record of ``version``.

Only the version: the one record of the licence decides what is concluded, and
the other fields have no record against installed metadata either
(:data:`~pitloom.extract.project._field_agreement.GAP_FILL_ONLY_FIELDS`).

See also: :mod:`pitloom.extract.project._installed_reconcile` (the folder used,
against the static metadata).
"""

from __future__ import annotations

import email.message
import logging
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple

from pitloom.core import claim as cm
from pitloom.core.field_conflict import (
    ConflictSide,
    distinct_candidates,
    ruled_conflict,
)
from pitloom.core.passed_over_room import PassedOverRoom
from pitloom.core.project import ProjectMetadata
from pitloom.extract._core_metadata import core_metadata_entry, folder_metadata_source
from pitloom.extract.project._field_agreement import add_conflict, disagree
from pitloom.messages.files import warn_over_cap

__all__ = ["InstalledCopy", "record_copies_left_out"]

log = logging.getLogger(__name__)

_VERSION = "version"


class InstalledCopy(NamedTuple):
    """One folder left out: the marker *file* read, its *folder* and the
    *message* it holds."""

    file: str
    folder: str
    message: email.message.Message


def _sides(
    version: str, copies: Sequence[InstalledCopy], room: PassedOverRoom
) -> tuple[list[ConflictSide], int]:
    """Each version of *copies* that differs from *version* and has *room*,
    with its claim, and how many had none."""
    found: list[ConflictSide] = []
    over = 0
    for copy in copies:
        stated = copy.message.get("Version")
        if not disagree(_VERSION, version, stated):
            continue
        text = str(stated)
        if room.take(len(text)):
            source = folder_metadata_source(copy.file, copy.folder)
            found.append(ConflictSide(text, core_metadata_entry(_VERSION, source)))
        else:
            over += 1
    return found, over


def _count(metadata: ProjectMetadata, over: int) -> None:
    """Say in the last record of the version, in the note of the candidate
    that stands, that *over* more were met: once it holds every candidate, as
    two records of one version are joined only when they state it alike."""
    *before, record = metadata.field_conflicts[_VERSION]
    first, *rest = record.candidates
    note = f"{over} more value(s) of the field not listed"
    first = replace(first, claim=replace(first.claim, note=note))
    counted = replace(record, candidates=(first, *rest))
    metadata.field_conflicts[_VERSION] = (*before, counted)


def record_copies_left_out(
    merged: ProjectMetadata,
    used: ProjectMetadata,
    copies: Sequence[InstalledCopy],
    project_path: Path,
    *,
    quiet: bool = False,
) -> None:
    """Record in *merged*, the project's metadata with that of the folder
    *used* folded in, each version of *copies* that differs from the one that
    stands (:func:`~pitloom.extract.project._field_agreement.disagree`). The
    rule is ``tie-break`` when the version is that of the folder used, which an
    order of Pitloom's own picked (owner, step 8 Q5), and ``source-order`` when
    the project's own files state it. No version is changed; with none that
    stands there is no record. Those over the limit on what records list
    (:class:`~pitloom.core.passed_over_room.PassedOverRoom`) are counted in the
    note of the one that stands, with one ``WARNING:`` that names
    *project_path*, but not when *quiet* (a second read of the project)."""
    entry = merged.provenance.get(_VERSION)
    if not merged.version or entry is None:
        return
    rule = cm.RULE_SOURCE_ORDER
    if entry == used.provenance.get(_VERSION):
        rule = cm.RULE_TIE_BREAK
    room = PassedOverRoom()
    sides, over = _sides(merged.version, copies, room)
    if room.reached is not None and not quiet:
        cap = replace(room.reached, subject="DIR")
        warn_over_cap(log, cap, str(project_path), room.outcome)
    if sides:
        kept = ConflictSide(merged.version, entry)
        records = [ruled_conflict(_VERSION, rule, kept, side) for side in sides]
        found = distinct_candidates(one for each in records for one in each.candidates)
        record = replace(records[0], candidates=found)
        add_conflict(merged, _VERSION, record)
    if over and merged.field_conflicts.get(_VERSION):
        _count(merged, over)
