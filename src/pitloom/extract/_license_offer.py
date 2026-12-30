# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A text that LicenseID reads as an offer of licences (``This software is
dual-licensed under MIT OR ISC``), compared with no text: whether one of the
texts that follow it is changed.

See also: :mod:`pitloom.extract._license_statement` (the caller),
:mod:`pitloom.extract._license_changed_words` (the words) and
:mod:`pitloom.extract._license_notice` (an offer that names no whole text).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from licenseid import Detection, LicenseDetector

from pitloom.extract._license_changed_words import WordCheck
from pitloom.extract._license_notice import is_offer
from pitloom.extract._license_texts_held import checked_words
from pitloom.extract._license_variant import listed_id

__all__ = ["changed_in_offer"]

#: What stands between the licences of an expression: an operator, with the
#: exception after ``WITH``, or a parenthesis.
_BETWEEN = re.compile(r"\s+WITH\s+[^\s()]+|\s+(?:AND|OR)\s+|[()]")


#: The part of its place that a licence has in another's when the text is that
#: one's: two texts beside each other share a few words of a title at most.
_MOST: Final = 0.9


def _is_within(one: WordCheck, other: WordCheck) -> bool:
    """Whether the licence of *one* was found in the text of *other*'s."""
    if one.place is None or other.place is None:
        return False
    shared = min(one.place[1], other.place[1]) - max(one.place[0], other.place[0])
    return shared >= _MOST * (one.place[1] - one.place[0])


def changed_in_offer(
    detector: LicenseDetector, results: Sequence[Detection], text: str
) -> tuple[str, WordCheck] | None:
    """The first licence that *text* offers, LicenseID's one answer in *results*,
    whose own text in it has a word changed, with what differs; ``None`` with
    none, or when *text* is no offer. A text that is one of the others',
    unchanged, is not its own (``X11`` in the text of ``MIT``). Raises what
    LicenseID raises."""
    if not is_offer(results):
        return None
    offered = _BETWEEN.split(str(results[0]["expression"]))
    names = list(dict.fromkeys(filter(None, map(str.strip, offered))))
    checks = {
        name: checked_words(detector, text, listed_id(name))
        for name in names
        if not name.startswith(("LicenseRef-", "DocumentRef-"))
    }
    whole = [c for c in checks.values() if c.problem is None and not c.is_changed]
    for name, check in checks.items():
        if check.is_changed and not any(_is_within(check, one) for one in whole):
            return name, check
    return None
