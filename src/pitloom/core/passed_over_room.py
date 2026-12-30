# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How many values passed over the conflict records of one input list, and how
long together: a file can state a field any number of times, at any length, and
each value is written in the SBOM.

See also: :mod:`pitloom.core.field_conflict` (the candidates).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages.files import Cap

__all__ = ["PASSED_OVER_CHARS_CAP", "PassedOverRoom"]

#: The most characters of the values passed over, together.
MAX_PASSED_OVER_CHARS: Final = 1024 * 1024
PASSED_OVER_CHARS_CAP: Final = Cap(MAX_PASSED_OVER_CHARS, "character", "other-values")


class PassedOverRoom:
    """The room left for values passed over: of the most *entries* and *chars*
    together. The first values met are listed: none after one that is refused."""

    def __init__(self, entries: Cap, chars: Cap) -> None:
        self._entries = entries
        self._chars = chars
        self._used = 0
        #: How many values are listed.
        self.listed = 0
        #: The cap a value was over; ``None`` when each had room.
        self.reached: Cap | None = None

    def take(self, chars: int) -> bool:
        """Whether a value of *chars* characters has room, which it takes."""
        if self.reached is None:
            if self.listed >= self._entries.limit:
                self.reached = self._entries
            elif self._used + chars > self._chars.limit:
                self.reached = self._chars
        if self.reached is not None:
            return False
        self.listed += 1
        self._used += chars
        return True

    @property
    def outcome(self) -> str:
        """What was done with the values, for the warning of the cap reached."""
        return f"the first {self.listed} other values kept in conflict records"
