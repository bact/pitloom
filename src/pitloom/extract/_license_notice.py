# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a licence file is by its name, and a licence notice by its words.

Three tests the reading of one statement needs and LicenseID does not
give: the text of a file without its plain copyright notice lines (a
notice that is the whole file is judged on the rest), which of several licences
ranked first alike a text names, and whether a file's name is a licence
file's.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.extract._license_statement` (the reading that
uses these) and :mod:`pitloom.extract.copyright_notices` (the notice
lines).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import PurePosixPath
from typing import Final

from licenseid import Detection, LicenseDetector

from pitloom.extract.copyright_notices import find_copyright_notices

_BOM: Final = "\ufeff"
_WORDS: Final = re.compile(r"[a-z0-9]+")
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
#: Words of a condition or restriction, in any case: a line that holds
#: one is no plain notice.
_CONDITION_WORDS: Final = frozenset(
    "commercial confidential educational evaluation except internal may "
    "military must no non not only permitted personal prohibited "
    "proprietary research resale restricted shall unless use without".split()
)

#: A licence file's name: a licence word alone or set off by ``-``, ``_``
#: or ``.``. ``NOTICE`` is none: it holds attribution, not terms.
_LICENCE_NAME: Final = re.compile(
    r"^(?:.*[-_.])?(?:licen[sc]es?|copying|copyright)(?:[-_.].*)?$",
    re.IGNORECASE,
)
#: Suffixes of code and data that carry a licence word in their name
#: (``licenses.json``, ``license.py``) and are no licence file.
_NOT_TEXT: Final = frozenset(
    ".py .pyc .pyi .json .toml .yaml .yml .html .js .css .cfg .ini .xml "
    ".csv .tsv .typed .png .svg".split()
)


def is_plain_notice(line: str) -> bool:
    """Whether the copyright notice *line* holds a notice and nothing
    else. An e-mail address and a URL of a host alone are not read, nor
    an ``All rights reserved`` at the end. It is plain when: it is no
    longer than 300 characters; it has no other URL; after its first
    year (in the whole line when it has none) no sentence goes on after
    a ``;``, ``:``, ``|``, a ``/`` or a dash after a word, or the full
    stop of a word that is no abbreviation of a holder (``Inc.``); every
    word in small letters is one a notice is written with (``and``,
    ``contributors``); and no word, in any case, is one of a condition
    (``no``, ``only``, ``use``, ``commercial``).

    It errs towards "not plain": a holder in small letters is none. It
    is a test of shape and of a word list, so a condition in words of
    neither (``Jane Doe Keep Out``, a script with no case) passes."""
    if len(line) > _MAX_NOTICE_LINE:
        return False
    tokens = [token for token in line.split() if "@" not in token]
    kept = [token for token in tokens if not _HOST_URL.match(token)]
    if any("://" in token for token in kept):
        return False
    read = _RESERVED.sub("", " ".join(kept))
    year = _YEAR.search(read)
    tail = _ABBREVIATION.sub(r"\1", read[year.end() :] if year else read)
    if _GOES_ON.search(tail):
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


def names_licence(detector: LicenseDetector, licence_id: str, text: str) -> bool:
    """Whether *text* names the licence *licence_id*: the words of its name
    in the licence list, up to its version (``apache license``, ``gnu
    lesser general public license``), stand in *text* in that order. A
    name of one word, and an id the list does not know, name nothing."""
    details = detector.db.get_license_details(licence_id)
    name = details.get("norm_name") if isinstance(details, dict) else None
    if not isinstance(name, str):
        return False
    stem = _VERSION.split(name, maxsplit=1)[0].strip()
    words = " ".join(_WORDS.findall(text.lower()))
    return " " in stem and f" {stem} " in f" {words} "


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


def is_licence_file_name(path: str) -> bool:
    """Whether the last part of *path* is a licence file's name:
    ``LICENSE``, ``LICENCE``, ``COPYING`` or ``COPYRIGHT``, any case, alone
    or set off by ``-``, ``_`` or ``.`` (``LICENSE-MIT``, ``COPYING.txt``),
    and no code or data suffix. ``NOTICE`` and ``AUTHORS`` are none."""
    name = PurePosixPath(path.replace("\\", "/")).name
    suffix = PurePosixPath(name).suffix.casefold()
    return suffix not in _NOT_TEXT and bool(_LICENCE_NAME.match(name))


__all__ = [
    "is_licence_file_name",
    "is_plain_notice",
    "named_among",
    "names_licence",
    "without_copyright_lines",
]
