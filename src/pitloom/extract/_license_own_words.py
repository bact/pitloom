# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a licence file in words of its own, no known licence's text, leaves a
licence stated beside it as it is.

It does when it says which licence that is, by name or by the file that holds its text
(``found in LICENSE.APACHE or LICENSE.BSD``), or holds no more than copyright lines,
and has no words of restriction. Any other text may be further terms.

See also: :mod:`pitloom.extract._license_root_conclude` (projects and packages) and
:mod:`pitloom.assemble.spdx3._model_licences` (AI models).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Collection, Sequence
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.license_text_ref import is_plain_text
from pitloom.extract._license_file_name import is_licence_file_name
from pitloom.extract._license_notice import names_licence, without_copyright_lines
from pitloom.extract._license_root_read import RootRead
from pitloom.extract._license_statement import NO_MATCH, NOT_READ
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_unread import is_licence_file
from pitloom.extract._model_licence_conflict import names_no_licence_value
from pitloom.extract._model_licence_names import names_one_of
from pitloom.messages import emit
from pitloom.messages.licences import (
    LICENSE_CUSTOM_TEXT,
    LICENSE_CUSTOM_TEXT_BLOCKS_LINE,
    LICENSE_CUSTOM_TEXT_BLOCKS_OPEN_LINE,
)

__all__ = ["is_in_own_words", "is_notice_alone", "is_own_text", "is_unrecognised"]
__all__ += ["restricts", "say_own_words", "tells_licence_beside"]

log = logging.getLogger(__name__)

#: What a line is set off by in Markdown, or a comment is written with.
_DECORATION: Final = " \t#*-_=<>!/"
_RESERVED: Final = re.compile(r"all rights reserved\W*", re.IGNORECASE)

_FOR: Final = r"(?:use|purposes?|applications?|projects?)"
_KIND: Final = r"(?:academic|educational|evaluation|internal|personal|private|research)"
_ACT: Final = (
    r"(?:copy|copied|distributed?|modify|modified|redistributed?|sell|share|sold|used?)"
)
#: Phrases that restrict what may be done, in words parted by one space. Phrases, not
#: words: ``commercial`` and ``only`` alone are in harmless texts too.
_RESTRICTING: Final = re.compile(
    r"\b(?:"
    r"(?:may|must|shall) not|not for|no sale"
    rf"|(?:do not|cannot(?: be)?) {_ACT}"
    r"|not (?:allowed|covered|granted|licensed|permitted)|prohibited|forbidden"
    r"|non ?commercial(?:ly)?|only for|only with|only if"
    rf"|{_KIND}(?: \w+){{0,3}} only|{_KIND}(?: \w+)? {_FOR}"
    r"|without (?:\w+ ){0,4}(?:agreement|approval|consent|permission)"
    r"|(?<!without )(?<!without any )(?:additional|extra|further|other|special)"
    r" (?:conditions|restrictions|terms)"
    r"|resell|resale|rental|proprietary|confidential|commercial licen[cs]e"
    r")\b"
)
#: What the notice of the Apache License says of the licence itself.
_APACHE_NOTICE: Final = "you may not use this file except in compliance with"
_WORDS: Final = re.compile(r"[^\W_]+")
#: An SPDX id, with its letters, digits, ``-``, ``.`` and ``+``, whole.
_ID: Final = re.compile(r"[A-Za-z0-9](?:[\w.+-]*[A-Za-z0-9+])?")
#: The operators of an expression, which are no ids.
_OPERATORS: Final = frozenset("and or with".split())
#: What points to the file whose name follows, or stands before it.
_POINTS: Final = r"(?:file|in|per|see|under)\s+(?:(?:file|its|our|the)\s+)*[`'\"(\[<]*"


def is_notice_alone(text: str) -> bool:
    """Whether *text* holds copyright lines and nothing else, a heading, a rule or
    ``All rights reserved.`` on a line of its own aside."""
    lines = (line.strip(_DECORATION) for line in text.splitlines())
    kept = [line for line in lines if line and not _RESERVED.fullmatch(line)]
    return not (kept and without_copyright_lines("\n".join(kept)).strip())


def is_unrecognised(read: RootRead) -> bool:
    """Whether the text of *read*, a licence file, is no known licence's; not a
    placeholder, a file of copyright lines only, nor one that is not read as text or
    was not compared."""
    if (
        read.declares
        or read.is_broken
        or read.over_cap
        or names_no_licence_value(read.text.strip())
    ):
        return False
    if read.is_value:
        return True
    found = read.statement
    is_short = found.outcome == NOT_READ and found.method != cm.MATCHED
    return (
        (found.outcome == NO_MATCH or is_short)
        and is_plain_text(read.text)
        and not is_notice_alone(read.text)
    )


def restricts(text: str) -> bool:
    """Whether *text* has one of the phrases that restrict (:data:`_RESTRICTING`)."""
    words = " ".join(_WORDS.findall(text.casefold())).replace(_APACHE_NOTICE, "")
    return _RESTRICTING.search(words) is not None


def _points_to(text: str, name: str) -> bool:
    """Whether *text* points to the file *name*: one with a mark in it (``LICENSE.MIT``)
    anywhere, another (``LICENSE``) where the words beside it say that it is a file."""
    own = rf"(?<![\w./-]){re.escape(name)}(?![\w-]|\.\w)"
    if re.search(r"[.\-_]", name):
        return re.search(own, text) is not None
    beside = rf"{_POINTS}{own}|{own}[`'\")\]>]*\s+file\b"
    return re.search(beside, text) is not None


def _names_one_of(text: str, licences: Sequence[str]) -> bool:
    """Whether *text* names one of *licences*, or of the ids of an expression: it is
    a name of it, or has its id or its name among other words."""
    words = {one for licence in licences for one in _ID.findall(licence)}
    ids = {one for one in words if one.casefold() not in _OPERATORS}
    if names_one_of(text, licences) or not ids.isdisjoint(_ID.findall(text)):
        return True
    found = ask_detector(
        lambda detector: any(names_licence(detector, one, text) for one in sorted(ids)),
        declared=True,
    )
    return bool(found)


def tells_licence_beside(
    text: str, licences: Sequence[str], file_names: Collection[str]
) -> bool:
    """Whether *text*, a licence file in words of its own, leaves the *licences*
    stated beside it as they are, the licence files *file_names* read as one of them:
    see the module's docstring."""
    if restricts(text):
        return False
    return (
        is_notice_alone(text)
        or any(_points_to(text, name) for name in file_names)
        or _names_one_of(text, licences)
    )


def is_own_text(read: RootRead) -> bool:
    """Whether *read* is a licence in words of its own: a file named as a
    licence file, of plain text, matching no known licence, and more than
    copyright lines."""
    return (
        is_licence_file(read)
        and read.statement.outcome == NO_MATCH
        and is_licence_file_name(str(read.statement.path))
        and is_plain_text(read.text)
        and bool(without_copyright_lines(read.text).strip())
    )


def is_in_own_words(read: RootRead) -> bool:
    """Whether *read* is a file named as a licence file whose text is no known
    licence's (:func:`is_own_text`), one too short to be any too."""
    return is_own_text(read) or (
        is_licence_file(read)
        and not read.is_value
        and is_licence_file_name(str(read.statement.path))
        and is_unrecognised(read)
    )


def say_own_words(file: str, key: str, beside: str, *, is_open: bool) -> None:
    """The line, once by *key*, of the *file* in words of its own that leaves none
    concluded beside the licence *beside*: a ``WARNING:`` when *is_open*."""
    emit(
        log,
        LICENSE_CUSTOM_TEXT,
        logging.WARNING if is_open else logging.INFO,
        line=LICENSE_CUSTOM_TEXT_BLOCKS_OPEN_LINE
        if is_open
        else LICENSE_CUSTOM_TEXT_BLOCKS_LINE,
        once=f"{key}|{beside}|{is_open}",
        file=file,
        expression=beside,
    )
