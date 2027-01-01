# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a changed text is of the licence it was compared with, or of a like one.

See also: pitloom.extract._license_texts_held (where the licence is found) and its
users pitloom.extract._license_root_changed (a licence file) and
pitloom.extract._license_offer (an offer with texts).
"""

from __future__ import annotations

from typing import Final, NamedTuple

from licenseid import LicenseDetector

from pitloom.extract._license_changed_words import WordCheck
from pitloom.extract._license_html_text import parseable
from pitloom.extract._license_texts_held import checked_words
from pitloom.extract._license_variant import listed_id
from pitloom.extract._licenseid_relay import relay_licenseid_warnings

__all__ = ["RIVALS", "Part", "if_closest", "part_of"]

#: How many of the licences ranked for a text a changed one is compared with, to
#: tell the closest.
RIVALS: Final = 5


class Part(NamedTuple):
    """A *text* that starts at the place of a licence, *size* characters long."""

    text: str
    size: int

    @property
    def own(self) -> str:
        """The text of the licence, without what is after it."""
        return self.text[: self.size]

    @property
    def cost(self) -> int:
        """The characters that are compared: with the licence once more
        (:func:`if_closest`), with its rivals, and when the part is read alone."""
        return (RIVALS + 2) * len(self.text)


def part_of(words: WordCheck, text: str) -> Part | None:
    """The part of *text* where *words* have their place; ``None`` without one, or
    when more words differ than are there: most are of another text."""
    if words.place is None:
        return None
    start, end = words.place
    if words.size > len(text[start:end].split()):
        return None
    return Part(text[start:], end - start)


def if_closest(
    detector: LicenseDetector, part: Part, licence: str, words: WordCheck
) -> WordCheck | None:
    """What differs from *licence*, whose *words* were found where *part* starts,
    unless another licence is clearly closer: it differs in under half as many words.
    A term added where a like licence has one of its own is a few words closer to
    that one. Words that only one of the two places covers count as differing from
    the other licence.

    The first :data:`RIVALS` that LicenseID ranks for the text are asked. One that
    starts before *part* is not seen."""
    text, end = part
    # the words of a text above it may have been counted
    again = checked_words(detector, text, licence)
    if again.place is not None and again.size < words.size:
        words = again
    with relay_licenseid_warnings(guesses=False):
        # as far again is read: another licence may have terms there, and the texts
        # after it would be ranked before it
        rows = detector.detect(parseable(text[: 2 * end]))[:RIVALS]
    for rival in dict.fromkeys(listed_id(str(row["expression"])) for row in rows):
        found = checked_words(detector, text, rival)
        if found.place is None:
            continue
        start, rival_end = found.place
        unread = len(text[:start].split()) + len(text[rival_end:end].split())
        beyond = len(text[end:rival_end].split())
        if start < end and 2 * (found.size + unread) < words.size + beyond:
            return None
    return words
