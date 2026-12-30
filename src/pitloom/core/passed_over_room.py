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

import json
from dataclasses import dataclass, replace
from typing import Final

from pitloom.core.claim import Claim
from pitloom.core.untrusted_text import escape_display_controls, escape_lone_surrogates
from pitloom.messages.files import Cap

__all__ = [
    "PASSED_OVER_CAP",
    "PASSED_OVER_CHARS_CAP",
    "PassedOverRoom",
    "with_count",
    "written_chars",
]

#: The most values passed over, and the most characters of them, together.
MAX_PASSED_OVER: Final = 1000
MAX_PASSED_OVER_CHARS: Final = 1024 * 1024

PASSED_OVER_CAP: Final = Cap(MAX_PASSED_OVER, "entry", "conflict-record")
PASSED_OVER_CHARS_CAP: Final = Cap(
    MAX_PASSED_OVER_CHARS, "character", "conflict-record"
)


def written_chars(text: str) -> int:
    """How many characters the SBOM takes for *text*, a value of a record: a
    string of a statement, itself a string of the document, so a control
    character written as an escape (``\\u0001``) is nine."""
    written = escape_display_controls(escape_lone_surrogates(text))
    for _ in range(2):
        written = json.dumps(written, ensure_ascii=False)
    return len(written) - len(json.dumps('""'))


@dataclass
class PassedOverRoom:
    """The room for the values passed over of one input, in the order met. One
    that has no room takes none, so a long value leaves the room to others."""

    #: How many values are listed, and their characters.
    listed: int = 0
    used: int = 0
    #: The cap the first value refused was over; ``None`` when none was.
    reached: Cap | None = None

    def take(self, chars: int) -> bool:
        """Whether a value has room, which it takes: *chars* characters, those
        a record writes for it."""
        over = None
        if self.listed >= PASSED_OVER_CAP.limit:
            over = PASSED_OVER_CAP
        elif self.used + chars > PASSED_OVER_CHARS_CAP.limit:
            over = PASSED_OVER_CHARS_CAP
        if over is not None:
            self.reached = self.reached or over
            return False
        self.listed += 1
        self.used += chars
        return True

    @property
    def outcome(self) -> str:
        """What was done with the values, for the warning of the cap reached."""
        return f"{self.listed} other values kept in conflict records"


def with_count(claim: Claim, over: int, of: str) -> Claim:
    """*claim*, of the value that stands, whose note says, after its own, that
    *over* more values *of* it (``the field``) are not listed; as it is with
    none."""
    if not over:
        return claim
    count = f"{over} more value(s) of {of} not listed"
    return replace(claim, note=f"{claim.note}; {count}" if claim.note else count)
