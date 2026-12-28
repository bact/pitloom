# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The cap on the licences whose pairs a conflict record grades: the pairs
grow with the square of the licences, and a model card or a list of classifiers
can name as many as its size holds. Over it, the record names every licence and
holds no grade, which is said and recorded here.

See also: :mod:`pitloom.extract._license_root_record` (the grades),
:mod:`pitloom.extract._license_root` (the licences of a package) and
:mod:`pitloom.enrich._readme_licence` (those of a model and its card).
"""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from dataclasses import replace
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.run_settings import SETTING_READER_FIELD_LIMIT, setting_reason
from pitloom.extract._license_root_read import RootRead
from pitloom.extract._license_root_sides import side_of, standing_key
from pitloom.messages.files import Cap, warn_over_cap

__all__ = [
    "GRADES_CAP",
    "are_graded",
    "is_ungraded",
    "ungraded_card",
    "ungraded_package",
]

log = logging.getLogger(__name__)

#: Most licences of one conflict record whose pairs are graded.
GRADES_CAP: Final = Cap(100, "entry", "licence-grades")
_DONE: Final = "no pair of its licences graded"


def are_graded(licences: Collection[object]) -> bool:
    """Whether the pairs of *licences*, those that stand, are graded."""
    return len(licences) <= GRADES_CAP.limit


def _too_many(licences: Iterable[str]) -> bool:
    return not are_graded({standing_key(one) for one in licences} - {None})


def _outcome(source: cm.SourceRef) -> cm.SourceOutcome:
    return cm.SourceOutcome(
        source=source,
        outcome=cm.OUTCOME_PARTIAL,
        reason=setting_reason(SETTING_READER_FIELD_LIMIT),
        note=GRADES_CAP.note,
    )


def is_ungraded(outcome: cm.SourceOutcome) -> bool:
    """Whether *outcome* says that no pair of a record is graded."""
    return outcome.note == GRADES_CAP.note


def ungraded_card(
    licences: Iterable[str], card: cm.SourceRef, path: str
) -> tuple[cm.SourceOutcome, ...]:
    """When *licences*, all those of the conflict record of a model and its
    *card*, are too many to grade: say so once of the card at *path*, and
    return its outcome ``partial``; else nothing."""
    if not _too_many(licences):
        return ()
    warn_over_cap(log, GRADES_CAP, path, _DONE, once=True)
    return (_outcome(card),)


def ungraded_package(
    record: cm.ConflictRecord | None,
    declared: Sequence[RootRead],
    package: tuple[str, str | None],
) -> tuple[cm.SourceOutcome, ...]:
    """The same for the *record* of the licences *declared* of a *package*,
    its name and version: of the source that states the most of them (the first
    of two alike). Nothing without a record."""
    if record is None or not _too_many(one.licence.value for one in declared):
        return ()
    # Each value's own place in a list is left out: they are one source.
    stated = (side_of(one).claim.source for one in declared)
    sources = Counter(replace(one, location=None) for one in stated if one is not None)
    source = sources.most_common(1)[0][0]
    # Two packages have a METADATA each: known by the package too.
    key = "\n".join((*map(str, package), source.label))
    warn_over_cap(
        log, GRADES_CAP, source.label, _DONE, once=True, key=key, package=package[0]
    )
    return (_outcome(source),)
