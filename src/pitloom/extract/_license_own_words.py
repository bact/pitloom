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

import itertools
import logging
import re
from collections.abc import Collection, Sequence
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.license_text_ref import is_plain_text
from pitloom.extract._license_file_name import is_licence_file_name
from pitloom.extract._license_limits import restricts
from pitloom.extract._license_notice import names_licence, without_copyright_lines
from pitloom.extract._license_root_read import RootRead
from pitloom.extract._license_statement import NO_MATCH, NOT_READ
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_unread import is_licence_file
from pitloom.extract._license_value_names import (
    names_no_licence_value,
    names_one_of,
)
from pitloom.messages import emit
from pitloom.messages.licences import (
    LICENSE_CUSTOM_TEXT,
    LICENSE_CUSTOM_TEXT_BLOCKS_LINE,
    LICENSE_CUSTOM_TEXT_BLOCKS_OPEN_LINE,
)

__all__ = [
    "is_custom_licence_text",
    "is_in_own_words",
    "is_notice_alone",
    "is_own_text",
    "is_unrecognised",
]
__all__ += ["say_own_words", "tells_licence_beside"]

log = logging.getLogger(__name__)

#: What a line is set off by in Markdown, or a comment is written with.
_DECORATION: Final = " \t#*-_=<>!/"
_RESERVED: Final = re.compile(r"all rights reserved\W*", re.IGNORECASE)

#: An SPDX id, with its letters, digits, ``-``, ``.`` and ``+``, whole.
_ID: Final = re.compile(r"[A-Za-z0-9](?:[\w.+-]*[A-Za-z0-9+])?")
#: The id of a custom licence, not one that is made of a text.
_CUSTOM: Final = re.compile(r"LicenseRef-(?!loom-)|DocumentRef-")
#: The operators of an expression, which are no ids.
_OPERATORS: Final = frozenset("and or with".split())
#: A name or a path of a file, with the full stop of a sentence.
_PATH: Final = re.compile(r"[\w./-]+")
_MARK: Final = re.compile(r"[./_-]")
#: What points to the file whose name follows, and what says it after the name.
_POINTS: Final = re.compile(
    r"\b(?:called|file|in|named|per|see|to|under)(?:\s*:)?\s+"
    r"(?:(?:file|its|our|the)\s+){0,2}[`'\"(\[<]*\Z",
    re.IGNORECASE,
)
_FILE_AFTER: Final = re.compile(r"[`'\")\]>]{0,3}\s+file\b", re.IGNORECASE)
#: What a path from the folder of the file starts with.
_ABOVE: Final = re.compile(r"^(?:\.{1,2}/)+")
#: How many characters before a name are read for it.
_BESIDE: Final = 40
#: Where a part of a sentence ends, and what stands before the name of a licence in it.
_PART: Final = re.compile(r"[\n,;:()]|\.(?=\s|$)")
_BEFORE_NAME: Final = re.compile(
    r"^.*\b(?:is|are|under)\b(?: the terms of)?|^\W+", re.IGNORECASE
)
_DENIES: Final = re.compile(r"\b(?:except|never|no|not|unlike)\b", re.IGNORECASE)
#: More characters than the part of a sentence that only names a licence has.
_PART_CHARACTERS: Final = 100
#: How many parts are asked, for their time (each asks LicenseID).
_MOST_PARTS: Final = 50
#: A heading that names no licence.
_HEADING: Final = re.compile(
    r"(?:the )?(?:copyright|copying|licen[cs]es?)(?: (?:and licen[cs]e|file"
    r"|information|notices?))?\W*",
    re.IGNORECASE,
)


def is_notice_alone(text: str) -> bool:
    """Whether *text* holds copyright lines and nothing else, a heading, a rule or
    ``All rights reserved.`` on a line of its own aside."""
    lines = (line.strip(_DECORATION) for line in text.splitlines())
    kept = [
        line
        for line in lines
        if line and not (_RESERVED.fullmatch(line) or _HEADING.fullmatch(line))
    ]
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
    if read.is_value:  # one word: ``Commercial``
        return True
    found = read.statement
    is_short = found.outcome == NOT_READ and found.method != cm.MATCHED
    return (
        (found.outcome == NO_MATCH or is_short)
        and is_plain_text(read.text)
        and not is_notice_alone(read.text)
    )


def _points_to(text: str, paths: Collection[str]) -> bool:
    """Whether *text* points to one of the files *paths*, by its path or the end of it:
    a name with a mark in it (``LICENSE.MIT``, ``../LICENSE``) anywhere, another
    (``LICENSE``) where the words beside it say that it is a file."""
    parted = [path.split("/") for path in paths]
    ends = {"/".join(parts[at:]) for parts in parted for at in range(len(parts))}
    for found in _PATH.finditer(text):
        path = found[0].rstrip(".")
        name = _ABOVE.sub("", path)
        if not name or name not in ends:
            continue
        start = found.start()
        if (
            _MARK.search(path)
            or _POINTS.search(text[max(0, start - _BESIDE) : start])
            or _FILE_AFTER.match(text, start + len(found[0]))
        ):
            return True
    return False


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
        and not _DENIES.search(part)
    )
    asked = itertools.islice(filter(None, parts), _MOST_PARTS)
    return any(names_one_of(part, licences) for part in asked)


def _ids(licences: Sequence[str]) -> set[str]:
    """The ids that the expressions *licences* hold."""
    words = {one for licence in licences for one in _ID.findall(licence)}
    return {one for one in words if one.casefold() not in _OPERATORS}


def is_custom_licence_text(licences: Sequence[str], files: int) -> bool:
    """Whether a text in words of its own, one of so many *files*, is taken as the
    text of the *licences* stated beside it: the only one, where each id stated is of a
    custom licence (``LicenseRef-Acme``), whose limits are then its own."""
    ids = _ids(licences)
    return files == 1 and bool(ids) and all(map(_CUSTOM.match, ids))


def _names_one_of(text: str, licences: Sequence[str]) -> bool:
    """Whether *text* names one of *licences*, or of the ids of an expression: it is
    a name of it, or has its id or its name among other words, or a name in use."""
    ids = _ids(licences)
    if names_one_of(text, licences) or not ids.isdisjoint(_ID.findall(text)):
        return True
    found = ask_detector(
        lambda detector: any(names_licence(detector, one, text) for one in sorted(ids)),
        declared=True,
    )
    return bool(found) or _named_in_use(text, licences, ids)


def tells_licence_beside(
    text: str, licences: Sequence[str], paths: Collection[str]
) -> bool:
    """Whether *text*, a licence file in words of its own, leaves the *licences*
    stated beside it as they are, the licence files *paths* read as one of them:
    see the module's docstring."""
    if restricts(text):
        return False
    return (
        is_notice_alone(text)
        or _points_to(text, paths)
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
    """Whether *read* is one of the package's licence files, whatever its name (a
    listed ``legal.txt``), or the text of the one that the metadata names, and is no
    known licence's text, one too short to be any too."""
    return (
        is_own_text(read)
        or read.is_named_text
        or (is_licence_file(read) and is_unrecognised(read))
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
