# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How many values passed over the conflict records of one input list, and how
long together: a source can state a field any number of times, at any length,
and each value is written in the SBOM.

See also: :mod:`pitloom.core.field_conflict` (the candidates).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages.files import Cap

__all__ = ["PASSED_OVER_CAP", "PASSED_OVER_CHARS_CAP", "PassedOverRoom"]

#: The most values passed over, and the most characters of them, together.
MAX_PASSED_OVER: Final = 1000
MAX_PASSED_OVER_CHARS: Final = 1024 * 1024

PASSED_OVER_CAP: Final = Cap(MAX_PASSED_OVER, "entry", "conflict-record")
PASSED_OVER_CHARS_CAP: Final = Cap(
    MAX_PASSED_OVER_CHARS, "character", "conflict-record"
)


class PassedOverRoom:
    """The room for the values passed over of one input. The first values met
    are listed: none after one that is refused."""

    def __init__(self) -> None:
        self._used = 0
        #: How many values are listed.
        self.listed = 0
        #: The cap a value was over; ``None`` when each had room.
        self.reached: Cap | None = None

    def take(self, chars: int) -> bool:
        """Whether a value of *chars* characters has room, which it takes."""
        if self.reached is None:
            if self.listed >= PASSED_OVER_CAP.limit:
                self.reached = PASSED_OVER_CAP
            elif self._used + chars > PASSED_OVER_CHARS_CAP.limit:
                self.reached = PASSED_OVER_CHARS_CAP
        if self.reached is not None:
            return False
        self.listed += 1
        self._used += chars
        return True

    @property
    def outcome(self) -> str:
        """What was done with the values, for the warning of the cap reached."""
        return f"the first {self.listed} other values kept in conflict records"
