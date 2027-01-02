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
from collections.abc import Collection, Iterator, Sequence
from typing import Final

from pitloom.extract._license_creative_commons import with_creative_commons_ids
from pitloom.extract._license_notice import (
    ListedName,
    listed_name,
    without_copyright_lines,
)
from pitloom.extract._license_own_name import ID, ids_of, with_own_names
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_value_names import names_one_of, starts_by_page
from pitloom.extract._license_words import named_firmly

__all__ = ["names_another_than", "names_one_of_licences", "sentences_said"]

#: Where a part of a sentence ends, and what stands before the name of a licence in it.
_PART: Final = re.compile(r"[\n,;:()]|\s(?:that|which)\s|\.(?=\s|$)")
_BEFORE_NAME: Final = re.compile(
    r"^.*\b(?:is|are|under)\b(?: the terms of)?|^\W+", re.IGNORECASE
)
#: The same, which a name may hold too (``CC BY``).
_ALSO_BEFORE: Final = re.compile(
    r"^.*\b(?:by|in|of|to|uses?|using|with)\b", re.IGNORECASE
)
_LINK: Final = re.compile(r"\bhttps?://[^\s()<>\[\]\"']+", re.IGNORECASE)
#: More characters than the part of a sentence that only names a licence has.
_PART_CHARACTERS: Final = 100
#: How many parts are asked, for their time (each asks LicenseID).
_MOST_PARTS: Final = 50
#: Where a sentence ends, the full stop of ``v. 2`` and ``ver. 2`` aside.
_SENTENCE: Final = re.compile(
    r";|(?<!\bv)(?<!\bver)[.!?](?=\s|$)|\n\s*\n", re.IGNORECASE
)
#: What denies, anywhere in a sentence (``the licence is no longer MIT``), but for a
#: word in an id (``MPL-2.0-no-copyleft-exception``).
_DENIES: Final = re.compile(
    r"(?<![^\W_]-)\b(?:cannot|except|neither|never|no|nor|not|unlike|without)\b|n't\b",
    re.IGNORECASE,
)
#: What is denied in a notice and is no licence: a warranty, or what is noted; and
#: another licence that is only said to go with it.
_DISCLAIMS: Final = re.compile(
    r"(?<![\w-])(?:with(?:out)?\s{1,9})?(?:absolutely\s{1,9})?"
    r"(?:(?:any|no|not)\s{1,9})?(?:implied\s{1,9})?warrant(?:y|ies)\b"
    r"|\bexcept\s{1,9}(?:as|when|where)\s{1,9}(?:otherwise\s{1,9})?"
    r"(?:indicated|noted|specified|stated)\b"
    r"|\b(?:in\s{1,9}no\s{1,9}way|not)\s{1,9}(?:affiliated|associated|endorsed)\b"
    r"|\bcompatible\s{1,9}with\b[^.;\n]{0,200}",
    re.IGNORECASE,
)
#: Licences that the notice of another names too, by the first part of their ids.
_ALSO: Final = {
    "agpl": {"gpl"},
    "lgpl": {"gpl"},
    "mit": {"cmu", "x11"},
    "psf": {"python"},
    "python": {"psf"},
    "zlib": {"libpng"},
}
_BY: Final = "CC-BY-"
#: A holder's name after a copyright sign, and the name of a file, which name no
#: licence by themselves.
_HOLDER: Final = re.compile(
    r"^[^\w\n\u00a9]*(?:copyright\b|\(c\)|\u00a9)(?!.*licen[cs])[^.\n]*",
    re.IGNORECASE | re.MULTILINE,
)
_FILE: Final = re.compile(
    r"(?<![\w./-])(?:\.{0,2}/|(?:licen[cs]es?|copying)[./_-])[\w./-]+"
    r"|(?<![\w./-])[\w/-]{1,80}\.(?:md|rst|txt)\b",
    re.IGNORECASE,
)
#: What parts a version from a number after it (``Version 3, 29 June 2007``).
_APART: Final = re.compile(r"(?<=\d)(?:\s{0,9}[,;:(]\s{0,9}|\s{1,9})(?=\d)")
#: The version in the name of a page or a file, with no point: ``epl-v20.html``,
#: ``epl-20.html``, ``epl-v20``.
_NO_POINT: Final = re.compile(
    r"(?<=[a-z][_-])(?:v|(?=\d\d\.(?:html?|md|php|rst|txt)\b))([1-9])(\d)\b(?!\.\d)"
)
_WORD: Final = re.compile(r"[a-z]+?(?=v?\d)|[a-z]+|\d+")
#: Spellings in the licence list, of words in small letters.
_LISTED: Final = {
    "library": "lesser",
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
#: The signs for it, after the version (``v2+``, ``2 plus``) or before (``>= 2``).
_SIGN_AFTER: Final = re.compile(r"(?<=\d)\s{0,2}(?:\+(?![\w+])|plus\b)")
_SIGN_BEFORE: Final = re.compile(r">=\s{0,3}v?(\d{1,4}(?:\.\d{1,4}){0,3})(?![\d.]*\d)")
_ABBREVIATED: Final = re.compile(r"(AGPL|EUPL|GPL|LGPL)-(\d\.\d)", re.IGNORECASE)
_ONLY: Final = re.compile(r" only\b")
#: A count of clauses, or the word that is used for it.
_CLAUSES: Final = re.compile(r"\b([2-4]) clauses?\b|\b(simplified)\b|\b(new|revised)\b")
#: A version as it follows a name, the abbreviation of that aside (``, version 2``,
#: ``(GPL) ver. 2``): one part of a sentence with it.
_VERSION_TOLD: Final = re.compile(
    r"(?:\s{1,9}\([a-z]{1,5}\))?,?\s{1,9}(?:version|ver\b\.?|v\.)\s{0,9}(?=\d)",
    re.IGNORECASE,
)


def _named_in_use(text: str, licences: Sequence[str], ids: Collection[str]) -> bool:
    """Whether a part of a sentence of *text* is a name in use of one of *licences*,
    as a value may state it (``Released under the BSD license``). Only the parts with
    the first word of one of the *ids*, or ``GNU``, are asked."""
    first = {one.partition("-")[0].casefold() for one in ids} | {"gnu"}
    parts = dict.fromkeys(
        before.sub("", part).strip()
        for part in _PART.split(without_copyright_lines(text))
        if len(part) <= _PART_CHARACTERS
        and any(word in part.casefold() for word in first)
        for before in (_BEFORE_NAME, _ALSO_BEFORE)
    )
    asked = itertools.islice(filter(None, parts), _MOST_PARTS)
    return any(names_one_of(part, licences) for part in asked)


def _words_of(text: str) -> str:
    """The words and numbers of *text*, as the licence list spells them, the signs for
    *or later* in words."""
    text = _NO_POINT.sub(r"\1.\2", text.lower())
    text = _SIGN_BEFORE.sub(r"\1 or later", _APART.sub(" and ", text))
    text = _SIGN_AFTER.sub(" or later ", text)
    words: list[str] = _WORD.findall(text)
    return f" {' '.join(_LISTED.get(word, word) for word in words)} "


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


def _has_short_name(licence_id: str, sentence: str) -> bool:
    """Whether *sentence*, in words, has the abbreviation and the version of
    *licence_id*, a GNU licence or the EUPL, with the later ones where it has them
    (``gpl v 3 or later``): no other licence has such a name."""
    found = _ABBREVIATED.match(licence_id)
    if found is None:
        return False
    version = " ".join(_version_of(found[2].replace(".", " ")))
    later = _LATER.pattern if licence_id.endswith(("+", "-or-later")) else ""
    name = rf"(?<!lesser )(?<!library )(?<!affero )\b{found[1].lower()}"
    words = rf"{name}(?: (?:v|ver|version))? {version}(?: 0)?{later}"
    return re.search(words, sentence) is not None


def sentences_said(text: str) -> list[str]:
    """The sentences of *text* that deny nothing."""
    sentences = _SENTENCE.split(_VERSION_TOLD.sub(" v", _DISCLAIMS.sub("", text)))
    return [one for one in sentences if not _DENIES.search(one)]


def _said_in(text: str, licences: Sequence[str]) -> list[str]:
    """:func:`sentences_said`, with the names of *licences* and of Creative Commons
    licences as ids."""
    return sentences_said(with_creative_commons_ids(with_own_names(text, licences)))


def _family_of(licence_id: str) -> str:
    return licence_id.partition("-")[0].casefold()


def _links_in(text: str) -> Iterator[str]:
    """The first links of *text*."""
    links = dict.fromkeys(one.rstrip(".,;") for one in _LINK.findall(text))
    return itertools.islice(links, _MOST_PARTS)


def names_another_than(text: str, licences: Sequence[str]) -> bool:
    """Whether *text* names a licence that is none of *licences*, nor of the ids of an
    expression (``Most is under the MIT License, part is under the GPL``), or has the
    page of one, in a sentence that denies nothing: which applies to what is open."""
    ids = ids_of(licences)
    own = set(map(_family_of, ids))
    for first, also in _ALSO.items():
        own |= also if first in own else set()
    beside = "\n".join(_said_in(text, licences))
    pages = (starts_by_page(link) for link in _links_in(beside))
    if any(ids and own.isdisjoint(map(_family_of, ids)) for ids in pages):
        return True
    said = _FILE.sub(" ", _HOLDER.sub("", beside))
    return any(
        own.isdisjoint(parts) or (name.startswith(_BY) and not _is_of(name, ids))
        for name, parts in named_firmly(said).items()
    )


def _is_of(name: str, ids: Collection[str]) -> bool:
    """Whether *name*, the id of a Creative Commons licence, is one of *ids*."""
    return any(one == name or one.startswith(f"{name}-") for one in ids)


def names_one_of_licences(text: str, licences: Sequence[str]) -> bool:
    """Whether *text* names one of *licences*, or of the ids of an expression: it is
    a name of it, or has its id or its name among other words, or a name in use. A
    sentence that denies something names none, and a licence that a sentence gives
    another version or variant is not named."""
    listed = ask_detector(
        lambda detector: {one: listed_name(detector, one) for one in ids_of(licences)},
        declared=True,
    )
    listed = {
        # the name of the LGPL was changed with version 2.1
        one: name and name._replace(stem=name.stem.replace(" library ", " lesser "))
        for one, name in (listed or dict.fromkeys(ids_of(licences))).items()
    }
    said = _said_in(text, licences)
    text = with_creative_commons_ids(with_own_names(text, licences))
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
        or not names.keys().isdisjoint(ID.findall(beside))
        or any(f" {stem} " in sentence for stem in stems for sentence in words)
        or any(_has_short_name(one, sentence) for one in names for sentence in words)
        or _named_in_use(beside, sorted(names), names)
        or any(names_one_of(link, sorted(names)) for link in _links_in(beside))
    )
