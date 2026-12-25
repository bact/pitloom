# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one order of a conflict record's candidates and grades.

See also: :mod:`pitloom.core.claim._conflict_json` (the statement).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Final

from pitloom.core.claim._candidate_json import candidate_text
from pitloom.core.claim._records import Candidate, ConflictRecord, Grade
from pitloom.core.claim._vocab import COEXISTING, PASSED_OVER, SELECTED

__all__ = ["ordered_conflict"]

#: The place of each status in the order of the candidates.
_STATUS_RANK: Final[Mapping[str, int]] = {SELECTED: 0, COEXISTING: 1, PASSED_OVER: 2}


def _text(value: str | None) -> str:
    if value is None:
        return ""
    return value


def _candidate_order(candidate: Candidate) -> tuple[int, str, str, str, str]:
    claim, label = candidate.claim, None
    if claim.source is not None:
        label = claim.source.label
    rank = _STATUS_RANK.get(candidate.status, len(_STATUS_RANK))
    # The whole candidate as written breaks a tie of the four: two that
    # are written differently have one order, whatever order is given
    # (two written alike are a problem of the checks).
    written = candidate_text(candidate)
    return rank, _text(candidate.slot), _text(claim.value), _text(label), written


def ordered_conflict(record: ConflictRecord) -> ConflictRecord:
    """*record* in the one order of its candidates and grades, whatever
    order its builder met them in.

    The candidates: by status (``selected``, ``coexisting``,
    ``passed-over``, any other word last), then slot, value and source
    label, then by everything else a candidate writes (its JSON text);
    only candidates written alike keep the order given, and the checks
    report those (``candidate-repeated``). The grades: each pair names the new places
    of its two candidates, the lower first (a place outside the list
    stays as given), and the grades are sorted by pair, then word. The
    printer writes the order it is given."""
    order = sorted(
        range(len(record.candidates)),
        key=lambda index: _candidate_order(record.candidates[index]),
    )
    moved = {old: new for new, old in enumerate(order)}
    grades: list[Grade] = []
    for grade in record.grades:
        first, second = (moved.get(place, place) for place in grade.pair)
        grades.append(Grade((min(first, second), max(first, second)), grade.grade))
    grades.sort(key=lambda grade: (grade.pair, grade.grade))
    return replace(
        record,
        candidates=tuple(record.candidates[index] for index in order),
        grades=tuple(grades),
    )
