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

import logging
import re
from collections.abc import Callable, Sequence

from licenseid import Detection, LicenseDetector

from pitloom.extract._license_changed_words import WordCheck
from pitloom.extract._license_closest import if_closest, part_of
from pitloom.extract._license_notice import is_offer
from pitloom.extract._license_texts_held import (
    FILE_CAP,
    CompareBudget,
    checked_apart,
)
from pitloom.messages.files import warn_over_comparison

log = logging.getLogger(__name__)

__all__ = ["changed_in_offer"]

#: What stands between the licences of an expression: an operator, with the
#: exception after ``WITH``, or a parenthesis.
_BETWEEN = re.compile(r"\s+WITH\s+[^\s()]+|\s+(?:AND|OR)\s+|[()]")


def changed_in_offer(
    detector: LicenseDetector,
    results: Sequence[Detection],
    text: str,
    where: str,
    is_near_miss: Callable[[str], bool],
) -> tuple[str, WordCheck | None] | None:
    """The first licence that *text* offers, LicenseID's one answer in *results*,
    whose own text in it has a word changed, with what differs; ``None`` with
    none, or when *text* is no offer that holds a whole text
    (:func:`~pitloom.extract._license_notice.is_long_offer`). Raises what LicenseID
    raises. The words may look unchanged where a name may stand (``the name of`` for
    ``Neither the name of``): *is_near_miss* tells of the part alone, and no
    difference is told. The first licence that the cap of a file
    (:data:`~pitloom.extract._license_texts_held.FILE_CAP`) leaves not compared is
    taken for a changed one, which one ``WARNING:`` says of *where* the text is."""
    held = results[0].get("texts") if is_offer(results) else None
    if not held:
        return None
    offered = _BETWEEN.split(str(results[0]["expression"]))
    budget = CompareBudget(FILE_CAP)
    for name in dict.fromkeys(filter(None, map(str.strip, offered))):
        if name.startswith(("LicenseRef-", "DocumentRef-")):
            continue
        check, left = checked_apart(detector, text, name, held, budget)
        part = part_of(check, left)
        if part is not None and budget.take(part.cost):
            closest = if_closest(detector, part, name, check)
            if closest is not None and closest.is_changed:
                return name, closest
            if closest is not None and is_near_miss(part.own):
                return name, None
        if budget.reached is not None:
            warn_over_comparison(log, budget.reached, where, name, package=None)
            return name, None
    return None
