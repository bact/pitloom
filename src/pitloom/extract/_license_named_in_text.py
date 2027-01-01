# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a licence file in words of its own names a licence that is stated beside
it: by its id, its name in the SPDX licence list or a name in use, of its version, in
a sentence that denies nothing.

See also: :mod:`pitloom.extract._license_own_words` (what it is asked for).
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Collection, Sequence
from typing import Final

from licenseid import LicenseDetector

from pitloom.extract._license_notice import listed_name, without_copyright_lines
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_value_names import names_one_of

__all__ = ["ids_of", "names_one_of_licences"]

#: An SPDX id, with its letters, digits, ``-``, ``.`` and ``+``, whole.
_ID: Final = re.compile(r"[A-Za-z0-9](?:[\w.+-]*[A-Za-z0-9+])?")
#: The operators of an expression, which are no ids.
_OPERATORS: Final = frozenset("and or with".split())
#: Where a part of a sentence ends, and what stands before the name of a licence in it.
_PART: Final = re.compile(r"[\n,;:()]|\.(?=\s|$)")
_BEFORE_NAME: Final = re.compile(
    r"^.*\b(?:is|are|under)\b(?: the terms of)?|^\W+", re.IGNORECASE
)
#: More characters than the part of a sentence that only names a licence has.
_PART_CHARACTERS: Final = 100
#: How many parts are asked, for their time (each asks LicenseID).
_MOST_PARTS: Final = 50
#: Where a sentence ends, the full stop of ``v. 2`` and ``ver. 2`` aside.
_SENTENCE: Final = re.compile(
    r";|(?<!\bv)(?<!\bver)[.!?](?=\s|$)|\n\s*\n", re.IGNORECASE
)
#: What denies, anywhere in a sentence (``the licence is no longer MIT``).
_DENIES: Final = re.compile(
    r"\b(?:cannot|except|neither|never|no|nor|not|unlike|without)\b|n't\b",
    re.IGNORECASE,
)
_WORD: Final = re.compile(r"[a-z0-9]+")
#: The version before a name (``version 2 of the GNU ...``) and after it (``License,
#: Version 2.0``), in words; a year is none.
_NUMBER: Final = r"((?!(?:19|20)\d\d\b)\d+(?: \d+)*)"
_BEFORE_CHARACTERS: Final = 40
_VERSION_BEFORE: Final = re.compile(rf"\b(?:v|ver|version) ?{_NUMBER} of (?:the )?\Z")
_VERSION_AFTER: Final = re.compile(
    r"(?: as published by the free software foundation)?"
    rf" (?:(?:either|gpl|lgpl|agpl|licen[cs]e|public|version|ver|v) )*v?{_NUMBER}"
)
#: The variant of a GNU licence, in so many characters after its name.
_AFTER_CHARACTERS: Final = 120
_LATER: Final = re.compile(r" or (?:at your option )?(?:any )?(?:higher|later|newer) ")
_ONLY: Final = re.compile(r" only ")
#: A version as it follows a name, the abbreviation of that aside (``, version 2``,
#: ``(GPL) ver. 2``): one part of a sentence with it.
_VERSION_TOLD: Final = re.compile(
    r"(?:\s{1,9}\([a-z]{1,5}\))?,?\s{1,9}(?:version|ver\b\.?|v\.)\s{0,9}(?=\d)",
    re.IGNORECASE,
)
#: What goes on with the name of another licence (``Attribution-NoDerivatives``).
_ANOTHER: Final = re.compile(
    r" (?:no ?derivatives|non ?commercial|share ?alike|nc|nd|sa)\b"
)


def ids_of(licences: Sequence[str]) -> set[str]:
    """The ids that the expressions *licences* hold."""
    words = {one for licence in licences for one in _ID.findall(licence)}
    return {one for one in words if one.casefold() not in _OPERATORS}


def _named_in_use(text: str, licences: Sequence[str], ids: Collection[str]) -> bool:
    """Whether a part of a sentence of *text* is a name in use of one of *licences*,
    as a value may state it (``Released under the BSD license``). Only the parts with
    the first word of one of the *ids*, or ``GNU``, are asked."""
    first = {one.partition("-")[0].casefold() for one in ids} | {"gnu"}
    parts = dict.fromkeys(
        _BEFORE_NAME.sub("", part).strip()
        for part in _PART.split(without_copyright_lines(text))
        if len(part) <= _PART_CHARACTERS
        and any(word in part.casefold() for word in first)
    )
    asked = itertools.islice(filter(None, parts), _MOST_PARTS)
    return any(names_one_of(part, licences) for part in asked)


def _version_of(words: str) -> list[str]:
    """The numbers of a version in *words*, with no zero at the end."""
    numbers = words.split()
    while len(numbers) > 1 and numbers[-1] == "0":
        numbers.pop()
    return numbers


def _has_name(detector: LicenseDetector, licence_id: str, text: str) -> bool:
    """Whether *text* has the name of *licence_id* in the licence list, its version
    the same or not told, and no other variant of a GNU licence beside it."""
    name = listed_name(detector, licence_id)
    if name is None:
        return False
    words = f" {' '.join(_WORD.findall(text.lower()))} "
    for found in re.finditer(rf"(?<= ){re.escape(name.stem)}(?= )", words):
        start, end = found.span()
        if _ANOTHER.match(words, end):
            continue
        before = words[max(0, start - _BEFORE_CHARACTERS) : start]
        other = _ONLY if licence_id.endswith(("+", "-or-later")) else _LATER
        if other.search(words[end : end + _AFTER_CHARACTERS]):
            continue
        told = _VERSION_BEFORE.search(before) or _VERSION_AFTER.match(words, end)
        if not told or _version_of(told[1]) == _version_of(name.version):
            return True
    return False


def names_one_of_licences(text: str, licences: Sequence[str]) -> bool:
    """Whether *text* names one of *licences*, or of the ids of an expression: it is
    a name of it, or has its id or its name among other words, or a name in use. A
    sentence that denies something names none."""
    ids = ids_of(licences)
    if names_one_of(text, licences):
        return True
    sentences = _SENTENCE.split(_VERSION_TOLD.sub(" v", text))
    said = [one for one in sentences if not _DENIES.search(one)]
    if not ids.isdisjoint(_ID.findall("\n".join(said))):
        return True
    found = ask_detector(
        lambda detector: any(
            _has_name(detector, one, sentence)
            for sentence in said
            for one in sorted(ids)
        ),
        declared=True,
    )
    return bool(found) or _named_in_use("\n".join(said), licences, ids)
