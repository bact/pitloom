# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a licence notice is by its words.

Two tests the reading of one statement needs and LicenseID does not
give: the text of a file without its plain copyright notice lines (a
notice that is the whole file is judged on the rest), and which of several
licences ranked first alike a text names.

See also: :mod:`pitloom.extract._license_statement` (the reading that
uses these), :mod:`pitloom.extract._license_file_name` (a licence file by its
name) and :mod:`pitloom.extract.copyright_notices` (the notice
lines).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final, NamedTuple

from licenseid import Detection, LicenseDetector

from pitloom.extract.copyright_notices import find_copyright_notices

_BOM: Final = "\ufeff"
_WORDS: Final = re.compile(r"[a-z0-9]+")
#: More words than a sentence that offers licences (``MIT OR Unlicense``) has
#: with a notice beside it (52 of released files), fewer than a licence text of
#: two paragraphs.
_OFFER_WORDS: Final = 100
#: Where the name of a licence ends and its version starts.
_VERSION: Final = re.compile(r"\s(?:v|version)?\s?\d")

#: The longest line taken as a plain notice: a longer one stays in the
#: text, so no test here runs on a line of any length.
_MAX_NOTICE_LINE: Final = 300
_YEAR: Final = re.compile(r"\d{4}")
_RESERVED: Final = re.compile(r"all rights reserved\W*$", re.IGNORECASE)
#: A URL that names a host and no page.
_HOST_URL: Final = re.compile(r"^[<(]?https?://[^/\s]+/?[>).,]*$", re.IGNORECASE)
#: The full stop of an abbreviation a holder is written with ends no
#: sentence.
_ABBREVIATION: Final = re.compile(
    r"\b(inc|ltd|co|corp|llc|gmbh|jr|sr)\.", re.IGNORECASE
)
#: A sentence that goes on: a ``;``, ``:`` or ``|``, the full stop of a
#: word of two letters or more (an initial has one), a ``/`` between
#: spaces or a dash between a word and a space; then more text.
_GOES_ON: Final = re.compile(
    r"(?:[;:|]\s*|(?<=[^\W\d_]{2})\.\s+|\s/\s*|"
    r"(?<=[^\W\d_])\s[-\u2013\u2014]{1,2}\s+)\S"
)
_LETTERS: Final = re.compile(r"[^\W\d_]+")
#: The words in small letters a copyright notice is written with.
_HOLDER_WORDS: Final = frozenset(
    "affiliates al and authors by c co contributors copyright corp de del "
    "der developers et file for gmbh inc individual its la le llc ltd of "
    "other others present project respective see team the to van von".split()
)
#: Words of a condition, a restriction or a licensing statement, and
#: short names of licences, in any case: a line that holds one is no
#: plain notice. ``free`` keeps ``Free Software Foundation`` in the text
#: too: a line kept costs less than a condition lost.
_CONDITION_WORDS: Final = frozenset(
    "agpl artistic asl bsd cc cecill commercial confidential copyleft "
    "distributed distribution domain educational epl eupl evaluation except "
    "free gfdl gpl internal isc lgpl licence licenced licences license "
    "licensed licenses licensing may military mit mpl must nc nd no non "
    "noncommercial not ofl only patent patented permission permitted "
    "personal prohibited proprietary redistribute redistribution released "
    "research resale restricted rights sa secret shall subject terms under "
    "unless unlicense unlicensed use without wtfpl zlib".split()
)
#: A token shaped like a licence id: letters and a version after a
#: hyphen (``Apache-2.0``, ``CC-BY-NC-4.0``, ``MIT-0``), or capitals and
#: a version (``GPLv3``, ``LGPL2``). A holder's ``Web3`` or ``7-Zip`` is
#: none.
_LICENCE_ID: Final = re.compile(
    r"[A-Za-z]{2,12}(?:-[A-Za-z]{1,12}){0,4}-\d|[A-Z]{2,12}v?\d"
)
#: A token shaped like a version: a number of up to three digits (a year
#: has four), with up to three parts after a full stop, after letters or
#: none (``2``, ``2.0``, ``Apache2``, ``v1.1``).
_VERSION_TOKEN: Final = re.compile(r"[A-Za-z]{0,12}\d{1,3}(?:\.\d{1,3}){0,3}")
#: Characters a token is set off by: brackets, quotes, punctuation.
_SET_OFF: Final = "<>()[]\"',;."


def is_offer(results: Sequence[Detection]) -> bool:
    """Whether LicenseID read a text as a sentence that offers licences: its one
    answer, compared with no text."""
    if len(results) != 1:
        return False
    (offer,) = results
    return offer.get("method") == "text" and offer.get("similarity") is None


def is_long_offer(results: Sequence[Detection], text: str) -> bool:
    """Whether *text* is an offer (:func:`is_offer`) in which LicenseID found no
    whole text of a licence, and is long enough to hold a changed one."""
    if not is_offer(results) or results[0].get("texts"):
        return False
    return len(_WORDS.findall(text.casefold())) > _OFFER_WORDS


def _is_email(token: str) -> bool:
    """Whether *token* is an e-mail address: ``x@y.z``, no ``/``."""
    local, _, host = token.partition("@")
    return (
        bool(local)
        and "." in host.rstrip(_SET_OFF)
        and "@" not in host
        and "/" not in token
    )


def _holds_licence_token(tokens: Sequence[str]) -> bool:
    """Whether a token of *tokens* is shaped like a licence id
    (``GPLv3``), or like a version (``2``, ``2.0``, ``Apache2``) that has
    letters or follows a token with a letter and either has a full stop
    or ends the line or its clause (``Apache 2)``, ``Apache 2,``). A year
    is none, nor a number a word follows (``Studio 54 Ltd``)."""
    last = len(tokens) - 1
    for index, token in enumerate(tokens):
        core = token.strip(_SET_OFF)
        if _LICENCE_ID.match(token.lstrip(_SET_OFF)):
            return True
        if not _VERSION_TOKEN.fullmatch(core):
            continue
        after_word = not core[0].isdigit() or (
            index > 0 and bool(_LETTERS.search(tokens[index - 1]))
        )
        closes = "." in core or index == last or token[-1] in _SET_OFF
        if after_word and closes:
            return True
    return False


def holds_condition(text: str) -> bool:
    """Whether *text* has a word of a condition or a licensing statement, or a token
    shaped like a licence id."""
    words = (word.casefold() for word in re.findall(r"[^\W\d_]+", text))
    return not _CONDITION_WORDS.isdisjoint(words) or _holds_licence_token(text.split())


#: A name that is that of a host (``H2O.ai``).
_HOST_NAME: Final = re.compile(
    r"[(]?[a-z0-9][\w-]*\.(?:ai|app|co|com|dev|edu|eu|gov|io|net|org)[,;.)]*",
    re.IGNORECASE,
)


def is_plain_notice(line: str) -> bool:
    """Whether the copyright notice *line* holds a notice and nothing
    else. An e-mail address (``x@y.z``), a URL of a host alone and a host (``H2O.ai``)
    are not read, nor an ``All rights reserved`` at the end. It is plain when: it
    is no longer than 300 characters and has a letter; it has no other
    URL; after its first year (in the whole line when it has none) no
    sentence goes on after a ``;``, ``:``, ``|``, a ``/`` or a dash after
    a word, or the full stop of a word that is no abbreviation of a
    holder (``Inc.``); no token is shaped like a licence id
    (``Apache-2.0``, ``GPLv3``) or a version after a word
    (``Apache 2.0``, ``(Apache 2)``, ``Apache2``; :func:`_holds_licence_token`);
    every word in small letters is one a notice is written with (``and``,
    ``contributors``); and no word, in any case, is one of a condition or
    a licensing statement (``no``, ``only``, ``commercial``, ``licensed``,
    ``under``, ``domain``, ``patent``) or a short licence name (``GPL``,
    ``MIT``, ``NC``, ``ISC``, ``OFL``).

    It errs towards "not plain": a holder in small letters is none, nor
    one with a word of the list (``Free Software Foundation``), nor one
    that ends in a number (``Studio 54, Inc.``, ``Web3``). It is a test
    of shape and of a word list, so a condition in words of neither
    (``Jane Doe Keep Out``, ``Apache 2 and others``, a script with no
    case) passes."""
    if len(line) > _MAX_NOTICE_LINE or not _LETTERS.search(line):
        return False
    tokens = [token for token in line.split() if not _is_email(token)]
    hosts = (_HOST_URL.match, _HOST_NAME.fullmatch)
    kept = [token for token in tokens if not any(is_one(token) for is_one in hosts)]
    if any("://" in token for token in kept):
        return False
    read = _RESERVED.sub("", " ".join(kept))
    year = _YEAR.search(read)
    tail = _ABBREVIATION.sub(r"\1", read[year.end() :] if year else read)
    if _GOES_ON.search(tail) or _holds_licence_token(read.split()):
        return False
    words = _LETTERS.findall(read)
    if any(word.lower() in _CONDITION_WORDS for word in words):
        return False
    return all(word in _HOLDER_WORDS for word in words if word.islower())


def without_copyright_lines(text: str) -> str:
    """*text* without the lines that are copyright notices
    (:func:`pitloom.extract.copyright_notices.find_copyright_notices`) and
    hold nothing else (:func:`is_plain_notice`): a restriction written
    on a notice line stays. *text* itself when no line goes."""
    notices = {
        notice for notice in find_copyright_notices(text) if is_plain_notice(notice)
    }
    if not notices:
        return text
    lines = text.splitlines()
    kept = [line for line in lines if line.strip().lstrip(_BOM).strip() not in notices]
    return text if len(kept) == len(lines) else "\n".join(kept) + "\n"


class ListedName(NamedTuple):
    """The name of a licence in the licence list, in small letters with no marks:
    its words up to its version (``apache license``), and the numbers of that
    (``2 0``; empty for none)."""

    stem: str
    version: str


def listed_name(detector: LicenseDetector, licence_id: str) -> ListedName | None:
    """The name of *licence_id*; ``None`` for one of one word, or an id that the
    list does not know."""
    details = detector.db.get_license_details(licence_id)
    name = details.get("norm_name") if isinstance(details, dict) else None
    if not isinstance(name, str):
        return None
    stem = _VERSION.split(name, maxsplit=1)[0].strip()
    if " " not in stem:
        return None
    version = re.match(r"(?: |version|v)*(\d+(?: \d+)*)", name[len(stem) :])
    return ListedName(stem, version[1] if version else "")


def names_licence(detector: LicenseDetector, licence_id: str, text: str) -> bool:
    """Whether *text* names the licence *licence_id*: the words of its name
    in the licence list, up to its version (``apache license``, ``gnu
    lesser general public license``), stand in *text* in that order. A
    name of one word, and an id the list does not know, name nothing."""
    name = listed_name(detector, licence_id)
    words = " ".join(_WORDS.findall(text.lower()))
    return name is not None and f" {name.stem} " in f" {words} "


def named_among(
    detector: LicenseDetector, rows: Sequence[Detection], text: str
) -> Detection | None:
    """The one match of *rows*, licences ranked first alike, whose licence
    *text* names (:func:`names_licence`); ``None`` when it names none of
    them or several. Never by the order of *rows*."""
    named = [
        row for row in rows if names_licence(detector, str(row["expression"]), text)
    ]
    return named[0] if len(named) == 1 else None


__all__ = [
    "ListedName",
    "is_long_offer",
    "holds_condition",
    "is_plain_notice",
    "listed_name",
    "named_among",
    "names_licence",
    "without_copyright_lines",
]
