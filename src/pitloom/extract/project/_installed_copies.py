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
    kept = ConflictSide(merged.version, entry)
    found: list[cm.Candidate] = []
    room, over = PassedOverRoom(), 0
    for copy in copies:
        version = copy.message.get("Version")
        if not disagree(_VERSION, merged.version, version):
            continue
        if not room.take(len(str(version))):
            over += 1
            continue
        source = folder_metadata_source(copy.file, copy.folder)
        side = ConflictSide(str(version), core_metadata_entry(_VERSION, source))
        found.extend(ruled_conflict(_VERSION, rule, kept, side).candidates)
    if room.reached is not None and not quiet:
        cap = replace(room.reached, subject="DIR")
        warn_over_cap(log, cap, str(project_path), room.outcome)
    if not found:
        return
    first, *rest = distinct_candidates(found)
    if over:
        note = f"{over} more value(s) of the field not listed"
        first = replace(first, claim=replace(first.claim, note=note))
    record = cm.ConflictRecord(
        field=_VERSION, candidates=(first, *rest), rules=((_VERSION, rule),)
    )
    add_conflict(merged, _VERSION, record)
