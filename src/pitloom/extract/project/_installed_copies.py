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
from collections.abc import Sequence
from typing import NamedTuple

from pitloom.core import claim as cm
from pitloom.core.field_conflict import (
    ConflictSide,
    distinct_candidates,
    ruled_conflict,
)
from pitloom.core.project import ProjectMetadata
from pitloom.extract._core_metadata import core_metadata_entry, folder_metadata_source
from pitloom.extract.project._field_agreement import add_conflict, disagree

__all__ = ["InstalledCopy", "record_copies_left_out"]

_VERSION = "version"


class InstalledCopy(NamedTuple):
    """One folder left out: the marker *file* read, its *folder* and the
    *message* it holds."""

    file: str
    folder: str
    message: email.message.Message


def record_copies_left_out(
    merged: ProjectMetadata, used: ProjectMetadata, copies: Sequence[InstalledCopy]
) -> None:
    """Record in *merged*, the project's metadata with that of the folder
    *used* folded in, each version of *copies* that differs from the one that
    stands (:func:`~pitloom.extract.project._field_agreement.disagree`). The
    rule is ``tie-break`` when the version is that of the folder used, which an
    order of Pitloom's own picked (owner, step 8 Q5), and ``source-order`` when
    the project's own files state it. No version is changed; with none that
    stands there is no record."""
    entry = merged.provenance.get(_VERSION)
    if not merged.version or entry is None:
        return
    rule = cm.RULE_SOURCE_ORDER
    if entry == used.provenance.get(_VERSION):
        rule = cm.RULE_TIE_BREAK
    kept = ConflictSide(merged.version, entry)
    found: list[cm.Candidate] = []
    for copy in copies:
        version = copy.message.get("Version")
        if not disagree(_VERSION, merged.version, version):
            continue
        source = folder_metadata_source(copy.file, copy.folder)
        side = ConflictSide(str(version), core_metadata_entry(_VERSION, source))
        found.extend(ruled_conflict(_VERSION, rule, kept, side).candidates)
    if found:
        record = cm.ConflictRecord(
            field=_VERSION,
            candidates=distinct_candidates(found),
            rules=((_VERSION, rule),),
        )
        add_conflict(merged, _VERSION, record)
