# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The credential in one value the check reads.

See also: :mod:`pitloom.export._spdx3_credentials._find` (the walk that asks).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import find_url_credentials

if TYPE_CHECKING:
    from pitloom.core.url_masking import Finding
    from pitloom.export._spdx3_credentials._fields import Reading

__all__ = ["read_hit"]


def _first_hit(read: str, reading: Reading) -> Finding | None:
    """The first strong credential in *read*, else the first weak one, read
    as *reading* says; ``None`` for none."""
    hits = find_url_credentials(
        read, scp=reading.scp, account=reading.account, embedded=reading.embedded
    )
    return next((hit for hit in hits if not hit.weak), hits[0] if hits else None)


def read_hit(value: str, reading: Reading) -> tuple[str, Finding] | None:
    """*value* as read and the first strong credential in it, else the first
    weak one; ``None`` for none. Read as written, then with every
    display escape written back, whichever field holds it
    (:func:`~pitloom.core.untrusted_text.unescape_display_controls_any`):
    the display escape of a build or a merge runs before this check, as
    text, percent-encoded or in JSON by the property, so a format character
    in front of a scheme or inside a parameter name hides nothing."""
    weak = None
    for read in dict.fromkeys((value, unescape_display_controls_any(value))):
        hit = _first_hit(read, reading)
        if hit is not None and not hit.weak:
            return read, hit
        if weak is None and hit is not None:
            weak = (read, hit)
    return weak
