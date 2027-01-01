# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The numbers a licence statement's reading is judged by.

See also: :mod:`pitloom.extract._license_statement` (the reading).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

#: The score a first-ranked match must meet (D10: the gate is on ``score``).
SCORE_GATE: Final = 0.85
#: Rule X (D8a): a notice is the whole file, and declares its id, when the
#: text without its copyright lines is a fragment ranked first with a
#: ``similarity`` at or over this and a ``coverage`` under
#: :data:`NOTICE_COVERAGE`. It admits the licence's own notice and
#: nothing added: a restriction of three words is under it.
NOTICE_SIMILARITY: Final = 0.99
#: The ``coverage`` a whole notice stays under: a truncated licence text
#: is over it.
NOTICE_COVERAGE: Final = 0.2
#: The ``similarity`` from which a match under the gate is a near miss
#: (D8b), under which it matches nothing. The owner's value, from the sweep.
NEAR_MISS_SIMILARITY: Final = 0.8


@dataclass(frozen=True)
class ReadingThresholds:
    """The numbers a reading is judged by: *gate*, the score a first-ranked
    match must meet; *notice_similarity* and *notice_coverage*, between
    which a notice is the whole file (rule X); *near_miss_similarity*,
    from which a match under the gate is a near miss."""

    gate: float = SCORE_GATE
    notice_similarity: float = NOTICE_SIMILARITY
    notice_coverage: float = NOTICE_COVERAGE
    near_miss_similarity: float = NEAR_MISS_SIMILARITY


#: The thresholds as ruled, the default of
#: :func:`~pitloom.extract._license_statement.read_statement`.
RULED_THRESHOLDS: Final = ReadingThresholds()


__all__ = [
    "NEAR_MISS_SIMILARITY",
    "NOTICE_COVERAGE",
    "NOTICE_SIMILARITY",
    "RULED_THRESHOLDS",
    "SCORE_GATE",
    "ReadingThresholds",
]
