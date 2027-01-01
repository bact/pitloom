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

from pitloom.extract._license_creative_commons import with_creative_commons_ids
from pitloom.extract._license_notice import (
    ListedName,
    listed_name,
    without_copyright_lines,
)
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
_WORD: Final = re.compile(r"[a-z]+?(?=v?\d)|[a-z]+|\d+")
#: Spellings in the licence list, of words in small letters.
_LISTED: Final = {
    "licence": "license",
    "three": "3",
    "two": "2",
}
#: The words of a version (``version 2``, ``v3``); a year is none.
_NUMBER: Final = r"((?!(?:19|20)\d\d\b)\d+(?: \d+){0,3})\b"
_VERSION_BEFORE: Final = (
    rf"\b(?:v|ver|version) {_NUMBER} of (?:(?:the|this|gnu) ){{0,3}}"
)
_VERSION_AFTER: Final = (
    r"(?: as published by the free software foundation)?"
    r"(?: (?:either|[al]?gpl|epl|mpl|license|public|version|ver|v)){0,6}"
    rf" {_NUMBER}"
)
#: The variant of a GNU licence, in so many characters after its name.
_AFTER_CHARACTERS: Final = 120
_LATER: Final = re.compile(r" or (?:at your option )?(?:any )?(?:higher|later|newer)\b")
_ONLY: Final = re.compile(r" only\b")
#: A count of clauses, or the word that is used for it.
_CLAUSES: Final = re.compile(r"\b([2-4]) clauses?\b|\b(simplified)\b|\b(new|revised)\b")
#: A version as it follows a name, the abbreviation of that aside (``, version 2``,
#: ``(GPL) ver. 2``): one part of a sentence with it.
_VERSION_TOLD: Final = re.compile(
    r"(?:\s{1,9}\([a-z]{1,5}\))?,?\s{1,9}(?:version|ver\b\.?|v\.)\s{0,9}(?=\d)",
    re.IGNORECASE,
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


def _words_of(text: str) -> str:
    """The words and numbers of *text*, as the licence list spells them."""
    words = (_LISTED.get(word, word) for word in _WORD.findall(text.lower()))
    return f" {' '.join(words)} "


def _version_of(words: str) -> list[str]:
    """The numbers of a version in *words*, with no zero at the end."""
    numbers = words.split()
    while len(numbers) > 1 and numbers[-1] == "0":
        numbers.pop()
    return numbers


def _clauses_of(licence_id: str) -> str | None:
    """How many clauses *licence_id*, one of the BSD licences, has by its name."""
    found = re.match(r"BSD-([2-4])-Clause", licence_id, re.IGNORECASE)
    return found[1] if found else None


def _is_told_apart(licence_id: str, name: ListedName | None, sentence: str) -> bool:
    """Whether *sentence*, in words, gives the licence *licence_id* another version or
    variant than its own, after a name of it or before (``version 2 of the GNU ...``,
    ``version 2 of the License``)."""
    clauses = _clauses_of(licence_id)
    if clauses is not None:
        told = {
            number or ("2" if simplified else "3")
            for number, simplified, _ in _CLAUSES.findall(sentence)
        }
        return " bsd " in sentence and bool(told - {clauses})
    version = re.search(r"-v?(\d+(?:\.\d+)*)", licence_id)
    if version is None:
        return False
    own = _version_of(version[1].replace(".", " "))
    short = re.escape(licence_id.partition("-")[0].lower())
    names = [short, *([re.escape(name.stem)] if name else [])]
    if short == "lgpl":
        names += ["(?:lesser|library) gpl"]
    any_name = f"(?:{'|'.join(names)})\\b"
    other = _ONLY if licence_id.endswith(("+", "-or-later")) else _LATER
    places = [
        *re.finditer(rf"\b{any_name}(?:{_VERSION_AFTER})?", sentence),
        *re.finditer(rf"{_VERSION_BEFORE}(?:{any_name}|license\b)", sentence),
    ]
    return any(
        (found[1] and _version_of(found[1]) != own)
        or other.search(sentence[found.end() : found.end() + _AFTER_CHARACTERS])
        for found in places
    )


def _with_ids_that_deny(text: str, listed: dict[str, ListedName | None]) -> str:
    """*text* with each of the names *listed* that has a word that denies
    (``MIT No Attribution``) as its id, which has none."""
    for one, name in listed.items():
        if name is not None and _DENIES.search(name.stem):
            words = r"\W{1,40}".join(map(re.escape, name.stem.split()))
            text = re.sub(rf"\b{words}\b", one, text, flags=re.IGNORECASE)
    return text


def names_one_of_licences(text: str, licences: Sequence[str]) -> bool:
    """Whether *text* names one of *licences*, or of the ids of an expression: it is
    a name of it, or has its id or its name among other words, or a name in use. A
    sentence that denies something names none, and a licence that a sentence gives
    another version or variant is not named."""
    listed = ask_detector(
        lambda detector: {one: listed_name(detector, one) for one in ids_of(licences)},
        declared=True,
    )
    listed = listed or dict.fromkeys(ids_of(licences))
    text = _with_ids_that_deny(with_creative_commons_ids(text), listed)
    sentences = _SENTENCE.split(_VERSION_TOLD.sub(" v", text))
    said = [one for one in sentences if not _DENIES.search(one)]
    words = list(dict.fromkeys(map(_words_of, said)))
    names = {
        one: name
        for one, name in listed.items()
        if not any(_is_told_apart(one, name, sentence) for sentence in words)
    }
    if not names:
        return False
    beside = "\n".join(said)
    stems = [name.stem for name in names.values() if name is not None]
    return (
        names_one_of(text, licences)
        or not names.keys().isdisjoint(_ID.findall(beside))
        or any(f" {stem} " in sentence for stem in stems for sentence in words)
        or _named_in_use(beside, sorted(names), names)
    )
