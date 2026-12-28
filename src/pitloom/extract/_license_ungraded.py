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

__all__ = ["GRADES_CAP", "are_graded", "say_ungraded", "ungraded_statements"]

log = logging.getLogger(__name__)

#: Most licences of one conflict record whose pairs are graded.
GRADES_CAP: Final = Cap(100, "entry", "licence-grades")


def are_graded(licences: Collection[object]) -> bool:
    """Whether the pairs of *licences*, those that stand, are graded."""
    return len(licences) <= GRADES_CAP.limit


def say_ungraded(
    licences: Iterable[str], source: cm.SourceRef, path: str
) -> tuple[cm.SourceOutcome, ...]:
    """When *licences*, the values of all that stand, are too many to grade:
    say so once of the file at *path*, and return the outcome ``partial`` of
    *source*, the source that states them; else nothing."""
    if are_graded({standing_key(one) for one in licences} - {None}):
        return ()
    warn_over_cap(log, GRADES_CAP, path, "no pair of its licences graded", once=True)
    return (
        cm.SourceOutcome(
            source=source,
            outcome=cm.OUTCOME_PARTIAL,
            reason=setting_reason(SETTING_READER_FIELD_LIMIT),
            note=GRADES_CAP.note,
        ),
    )


def ungraded_statements(declared: Sequence[RootRead]) -> tuple[cm.SourceOutcome, ...]:
    """:func:`say_ungraded` for the licences *declared* of a package, of the
    source that states the most of them (the first of two alike)."""
    if are_graded(declared):
        return ()
    # Each value's own place in a list is left out: they are one source.
    stated = (side_of(one).claim.source for one in declared)
    sources = Counter(replace(one, location=None) for one in stated if one is not None)
    source = sources.most_common(1)[0][0]
    return say_ungraded((one.licence.value for one in declared), source, source.label)
