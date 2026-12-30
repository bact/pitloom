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

from licenseid import Detection, LicenseDetector

from pitloom.extract._license_changed_words import WordCheck
from pitloom.extract._license_notice import is_offer
from pitloom.extract._license_texts_held import checked_apart

__all__ = ["changed_in_offer"]

#: What stands between the licences of an expression: an operator, with the
#: exception after ``WITH``, or a parenthesis.
_BETWEEN = re.compile(r"\s+WITH\s+[^\s()]+|\s+(?:AND|OR)\s+|[()]")
#: The end of a paragraph.
_BLANK_LINE = re.compile(r"\n[ \t\r]*\n")


def changed_in_offer(
    detector: LicenseDetector, results: Sequence[Detection], text: str
) -> tuple[str, WordCheck] | None:
    """The first licence that *text* offers, LicenseID's one answer in *results*,
    whose own text in it has a word changed, with what differs; ``None`` with
    none, or when *text* is no offer that holds a whole text
    (:func:`~pitloom.extract._license_notice.is_long_offer`). Raises what LicenseID
    raises."""
    held = results[0].get("texts") if is_offer(results) else None
    if not held:
        return None
    # LicenseID may take the offer for the first words of a text (``Unlicense``)
    body = _BLANK_LINE.split(text.lstrip(), maxsplit=1)[-1]
    offered = _BETWEEN.split(str(results[0]["expression"]))
    for name in dict.fromkeys(filter(None, map(str.strip, offered))):
        if name.startswith(("LicenseRef-", "DocumentRef-")):
            continue
        check = checked_apart(detector, text, name, held)
        if check.is_changed and checked_apart(detector, body, name, held).is_changed:
            return name, check
    return None
