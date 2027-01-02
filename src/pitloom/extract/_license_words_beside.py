# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether words of no known licence's text leave a licence stated beside them as it is.

They do when they say which licence that is, by name or by the file that holds its text
(``found in LICENSE.APACHE or LICENSE.BSD``), or are no more than copyright lines, and
have no words of restriction. Any other text may be further terms.

See also: :mod:`pitloom.extract._license_own_words` (the files it is asked for) and
:mod:`pitloom.extract._license_value_beside` (values of several lines).
"""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence
from typing import Final

from pitloom.extract._license_creative_commons import with_creative_commons_ids
from pitloom.extract._license_limits import restricts
from pitloom.extract._license_named_in_text import (
    names_another_than,
    names_one_of_licences,
)
from pitloom.extract._license_notice import without_copyright_lines
from pitloom.extract._license_own_name import ids_of, with_own_names

__all__ = ["is_notice_alone", "tells_licence_beside"]

#: What a line is set off by in Markdown, or a comment is written with.
_DECORATION: Final = " \t#*-_=<>!/"
_RESERVED: Final = re.compile(r"all rights reserved\W*", re.IGNORECASE)

#: The id of a licence whose name has ``NonCommercial``, and such a name that is not
#: of Creative Commons, or the page of it: no limit but the licence's own.
_NON_COMMERCIAL: Final = re.compile(r"-(?:NC|Noncommercial)\b", re.IGNORECASE)
_BY_NC: Final = re.compile(r"\bCC-BY-NC\b", re.IGNORECASE)
_POLYFORM: Final = re.compile(
    r"\bpolyform(?:[\s*#/>-]{1,40}|project\.org/licenses/)non[\s-]?commercial\b",
    re.IGNORECASE,
)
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
#: A heading that names no licence.
#: The parts of a model that often have a licence of their own, beside that of its code.
_WEIGHTS: Final = re.compile(r"\b(?:weights|checkpoints?|data ?sets?)\b", re.IGNORECASE)
_TERMS_OF: Final = re.compile(
    r"\b(?:licen[cs]\w{1,4}|terms of|agreement|eula)\b", re.IGNORECASE
)
_SAME: Final = re.compile(r"\b(?:same|this|these)\b", re.IGNORECASE)
_SENTENCE_END: Final = re.compile(r"(?<=[.;])\s|\n")
#: More sentences about them than this are not each read.
_MOST_PARTS: Final = 20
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


def _has_part_apart(text: str, licences: Sequence[str]) -> bool:
    """Whether a line or sentence of *text* has the weights or the data under terms, and
    names none of *licences* (``Weights: Llama 2 Community License Agreement``)."""
    parts = [
        part
        for part in _SENTENCE_END.split(text)
        if _WEIGHTS.search(part) and _TERMS_OF.search(part) and not _SAME.search(part)
    ]
    return len(parts) > _MOST_PARTS or not all(
        names_one_of_licences(part, licences) for part in parts
    )


def tells_licence_beside(
    text: str, licences: Sequence[str], paths: Collection[str]
) -> bool:
    """Whether *text*, in words of its own, leaves the *licences* stated beside it
    as they are, the licence files *paths* read as one of them: see the module's
    docstring."""
    said = with_own_names(text, licences)
    as_ids = with_creative_commons_ids(said)
    if any(_NON_COMMERCIAL.search(one) for one in ids_of(licences)):
        said = _POLYFORM.sub("", as_ids)
    elif _BY_NC.search(as_ids):
        return False
    if restricts(said) or names_another_than(text, licences):
        return False
    if _has_part_apart(text, licences):
        return False
    return (
        is_notice_alone(text)
        or _points_to(text, paths)
        or names_one_of_licences(text, licences)
    )
