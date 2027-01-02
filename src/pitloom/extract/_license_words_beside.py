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
    sentences_said,
)
from pitloom.extract._license_notice import is_plain_notice, without_copyright_lines
from pitloom.extract._license_own_name import ids_of, with_own_names
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_texts_held import beside_whole_texts

__all__ = ["is_notice_alone", "limits_beside", "tells_licence_beside"]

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
#: The parts of a model that often have a licence of their own, beside that of its code.
_WEIGHTS: Final = re.compile(
    r"\b(?:weights|checkpoints?|data ?sets?|models?(?=\s*:|\s+(?:are|is)\b))\b",
    re.IGNORECASE,
)
#: Terms with a name: a word with a capital, a digit or a hyphen, before them; or what
#: says that there are some.
_NAMED_TERMS: Final = re.compile(
    r"\b(?!(?i:all|any|code|data|datasets?|its|licensed|models?|our|released|same|see"
    r"|the|their|these|this|under|weights?)\b)"
    r"(?:[A-Z]|[a-z]{1,40}[\d-])[\w.+-]{0,60}(?:\s{1,9}[\w.+-]{1,40}){0,2}"
    r"\s{1,9}(?i:agreement|eula|licen[cs]e|terms)\b"
    r"|\bsubject to\b"
)
_SENTENCE_END: Final = re.compile(r"(?<=[.;])\s|\n")
#: More sentences about them than this are not each read.
_MOST_PARTS: Final = 20
#: A heading that names no licence.
_HEADING: Final = re.compile(
    r"(?:the )?(?:copyright|copying|licen[cs]es?)(?: (?:and licen[cs]e|file"
    r"|information|notices?))?\W*",
    re.IGNORECASE,
)


#: A copyright notice, with no year after the sign too (``(c) Acme Corp 2022``).
_NOTICE: Final = re.compile(r"copyright\b|\(c\)|\u00a9", re.IGNORECASE)
#: The lines of a ``LICENSE`` of a package for R: a year, and who holds the copyright.
_YEAR_LINE: Final = re.compile(r"year\s*:[\d\s,-]*", re.IGNORECASE)
_HOLDER_LINE: Final = re.compile(r"(?:copyright holders?|organi[sz]ation)\s*:", re.I)


def is_notice_alone(text: str) -> bool:
    """Whether *text* holds copyright lines and nothing else, a heading, a rule or
    ``All rights reserved.`` on a line of its own aside."""
    lines = (line.strip(_DECORATION) for line in text.splitlines())
    kept = [
        _HOLDER_LINE.sub("Copyright 2020", line, count=1)
        for line in lines
        if line
        and not (_NOTICE.match(line) and is_plain_notice(line))
        and not any(one.fullmatch(line) for one in (_RESERVED, _HEADING, _YEAR_LINE))
    ]
    return not (kept and without_copyright_lines("\n".join(kept)).strip())


def _points_to(text: str, paths: Collection[str]) -> bool:
    """Whether *text* points to one of the files *paths*, by its path or the end of it:
    a name with a mark in it (``LICENSE.MIT``, ``../LICENSE``) anywhere, another
    (``LICENSE``) where the words beside it say that it is a file; not in a sentence
    that denies (``LICENSE.core applies to all files except``)."""
    text = "\n".join(sentences_said(text))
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
    """Whether a line or sentence of *text* has the model or the data under terms with a
    name, none of *licences* (``Weights: Llama 2 Community License Agreement``)."""
    parts = [
        part
        for part in _SENTENCE_END.split(text)
        if _WEIGHTS.search(part) and _NAMED_TERMS.search(part)
    ]
    return len(parts) > _MOST_PARTS or not all(
        names_one_of_licences(part, licences) for part in parts
    )


def limits_beside(
    text: str, licences: Sequence[str], texts: Collection[str] = ()
) -> bool:
    """Whether *text* restricts, but for words in the names of *licences* and the
    phrases of the licence *texts* (:func:`~pitloom.extract._license_limits.restricts`).
    """
    said = with_own_names(text, licences)
    as_ids = with_creative_commons_ids(said)
    if any(_NON_COMMERCIAL.search(one) for one in ids_of(licences)):
        said = _POLYFORM.sub("", as_ids)
    elif _BY_NC.search(as_ids):
        return True
    return restricts(said, texts)


def tells_licence_beside(
    text: str, licences: Sequence[str], paths: Collection[str]
) -> bool:
    """Whether *text*, in words of its own, leaves the *licences* stated beside it
    as they are, the licence files *paths* read as one of them: see the module's
    docstring. Beside the whole text of one, only words that restrict count: a notice
    of another licence is of code the package bundles."""
    beside = ask_detector(
        lambda detector: beside_whole_texts(detector, text, sorted(ids_of(licences))),
        declared=True,
    )
    if beside is not None:
        return not limits_beside(beside, licences)
    if limits_beside(text, licences) or names_another_than(text, licences):
        return False
    if _has_part_apart(text, licences):
        return False
    return (
        is_notice_alone(text)
        or _points_to(text, paths)
        or names_one_of_licences(text, licences)
    )
