# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a text adds in a part that a licence may leave out, as its ``how to apply``:
which differences are in it, and which of their words only repeat the licence.

See also: :mod:`pitloom.extract._license_changed_words` (the verdict on one
difference).
"""

from __future__ import annotations

import bisect
import re
from collections.abc import Sequence
from typing import Final

from licenseid.comparetypes import TextRun

__all__ = ["with_appendix", "without_harmless", "without_links"]

_WORD: Final = re.compile(r"[^\W_]+")
#: So many words in a row, found twice, are one passage given twice.
_PASSAGE: Final = 12
#: What may be a link: characters in a row, without the brackets, quotes or marks of
#: Markdown about it.
_TOKEN: Final = re.compile(r"[^\s<>()\[\]{}\"'`*\u2018\u2019\u201c\u201d]+")
#: A link: with a scheme, an e-mail address (``git@host:...`` too), or with none
#: (``www.acme.example``, ``acme.example/use``; not ``and/or``, nor ``2.0/only``).
_LINK: Final = re.compile(
    r"(?:https?|ftp)://|mailto:|www\.|[\w.+-]+@[\w-]|(?:[\w-]+\.)+[a-z]{2,}[:/][^\s]",
    re.IGNORECASE,
)
#: What the notice of a GNU licence goes on with after its copyright lines.
_NOTICE: Final = re.compile(r"\bis free software[:;,]?\s+you can redistribute\b")
#: A letter or digit: a line with none is empty but for the signs of a comment.
_HAS_WORD: Final = re.compile(r"[^\W_]")
_COPYRIGHT: Final = re.compile(r"\bcopyright\b|\(c\)|\xa9", re.IGNORECASE)
#: How many characters before it are read for them, and for the line above them.
_BESIDE: Final = 2_000
#: How many lines may stand after each copyright line.
_BETWEEN: Final = 3
#: The phrases by which that line says more than what the program does (``a tool for
#: use in web servers``).
_LIMITS_USE: Final = re.compile(
    r"\bnon[- ]?commercial(?:ly)?\b|\bno commercial\b|\bonly for\b|\bnot for\b"
    r"|\b(?:purposes?|use) only\b(?! (?:the|what)\b)"
    r"|\b(?:can|may|must|shall) ?not (?:be )?(?:cop(?:ied|y)|sell|share|sold|used?)\b"
    r"|\bforbidden\b|\bprohibited\b|\bnever (?:to )?be\b",
    re.IGNORECASE,
)
#: With those of :data:`_LIMITS_USE`, the phrases that tell a limit wherever they stand.
_LIMITS_ANYWHERE: Final = re.compile(
    r"\b(?:academic|educational|evaluation|internal|personal|private|research|study)"
    r"(?: \w+)? (?:use|uses|purposes?)\b|\bonly (?:\w+ ){1,3}(?:can|may)\b"
)


def _is_limit_of_no_place(run: TextRun) -> bool:
    """Whether *run* is a limit added to an HTML text, for which LicenseID tells no
    place and calls all that is added "after"."""
    if run["kind"] != "added" or run["place"] != "after" or run["start"] is not None:
        return False
    said = run["file_words"] or ""
    return bool(_LIMITS_USE.search(said) or _LIMITS_ANYWHERE.search(said))


def with_appendix(runs: Sequence[TextRun], end: int | None) -> list[TextRun]:
    """*runs*, with what is added after the terms but before *end*, where the licence
    found in the text ends, as part of its optional ``how to apply``; and a limit
    added to an HTML text (:func:`_is_limit_of_no_place`)."""

    def is_within(run: TextRun) -> bool:
        if _is_limit_of_no_place(run):
            return True
        if run["place"] != "after" or end is None or run["end"] is None:
            return False
        return run["end"] < end

    return [{**run, "place": "optional"} if is_within(run) else run for run in runs]


def _program_lines(text: str) -> list[tuple[int, int]]:
    """Where *text* says what the program does, above the copyright lines of a GNU
    notice, as the template asks (``<one line to give the program's name and a brief
    idea of what it does.>``), and says no more."""
    lines = []
    for notice in _NOTICE.finditer(text):
        first = text.rfind("\n", 0, notice.start()) + 1
        above = text[max(0, first - _BESIDE) : first].splitlines(keepends=True)
        top = _first_copyright_line(above)
        if top is None:
            continue
        end = first - sum(map(len, above[top:]))
        start = end
        while top and _HAS_WORD.search(above[top - 1]):
            top -= 1
            start -= len(above[top])
        said = " ".join(text[start:end].split())
        if not _LIMITS_USE.search(said):
            lines.append((start, end))
    return lines


def _first_copyright_line(above: Sequence[str]) -> int | None:
    """The place of the first line of the copyright notices that end *above*, the lines
    over a notice of a licence: with no more than :data:`_BETWEEN` lines after each
    (``This file is part of Foo.``, the rest of a list of holders), and an empty line
    only between two notices or after the last."""
    top: int | None = None
    between = 0
    for place in range(len(above) - 1, -1, -1):
        if _COPYRIGHT.search(above[place]):
            top, between = place, 0
        elif _HAS_WORD.search(above[place]):
            between += 1
        elif between and top is not None:
            break
        if between > _BETWEEN:
            break
    if top is None:
        return None
    while top and not _HAS_WORD.search(above[top - 1]):
        top -= 1
    return top


def without_harmless(runs: Sequence[TextRun], text: str) -> list[TextRun]:
    """*runs*, the differences of *text*, those of an optional part without the words of
    a link, of the line that says what the program does (:func:`_program_lines`), and of
    a passage that the text has elsewhere too, where words of the licence are: its
    notice, or the whole of it, given once for each holder."""
    words = list(_WORD.finditer(text))
    said = [word[0].casefold() for word in words]
    owner = _owners([word.start() for word in words], runs)
    places: dict[tuple[str, ...], list[int]] = {}
    for place in range(len(said) - _PASSAGE + 1):
        places.setdefault(tuple(said[place : place + _PASSAGE]), []).append(place)
    repeated = [False] * len(said)
    for found in places.values():
        # one with half its words added at each place is of another text given twice
        shared = [owner[p : p + _PASSAGE].count(None) for p in found]
        if len(found) < 2 or max(shared) * 2 <= _PASSAGE:
            continue
        for word in range(_PASSAGE):
            # one added at each place is a limit that is given twice
            if any(owner[place + word] is None for place in found):
                for place in found:
                    repeated[place + word] = True
    starts = [word.start() for word in words]
    links = [t.span() for t in _TOKEN.finditer(text) if _LINK.match(t[0])]
    for line in _program_lines(text) + links:
        for place in range(*(bisect.bisect_left(starts, at) for at in line)):
            repeated[place] = True
    kept: dict[int, list[int]] = {}
    for place, number in enumerate(owner):
        if number is not None and not repeated[place]:
            kept.setdefault(number, []).append(place)
    cut = {n for n, again in zip(owner, repeated, strict=True) if again}
    return [
        _cut_to(run, [words[place] for place in kept.get(number, ())])
        if number in cut and run["place"] == "optional"
        else run
        for number, run in enumerate(runs)
    ]


def without_links(text: str) -> str:
    """*text* with a space for each character of its links."""
    return _TOKEN.sub(
        lambda token: " " * len(token[0]) if _LINK.match(token[0]) else token[0], text
    )


def _cut_to(run: TextRun, words: Sequence[re.Match[str]]) -> TextRun:
    """*run* with *words* of it only, from the first of them to the last."""
    said = " ".join(word[0].casefold() for word in words)
    if not words:
        return {**run, "file_words": said}
    return {
        **run,
        "file_words": said,
        "start": words[0].start(),
        "end": words[-1].end(),
    }


def _owners(starts: Sequence[int], runs: Sequence[TextRun]) -> list[int | None]:
    """The number of the one of *runs* that each word, by where it *starts*, is in."""
    owner: list[int | None] = [None] * len(starts)
    at = {start: place for place, start in enumerate(starts)}
    for number, run in enumerate(runs):
        start, end = run["start"], run["end"]
        if start is None or end is None:  # an HTML text: no places are known
            continue
        for found in range(start, end):
            if (place := at.get(found)) is not None:
                owner[place] = number
    return owner
