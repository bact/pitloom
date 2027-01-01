# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether the words of a licence text may be shown in a message.

See also: :mod:`pitloom.extract._license_changed_words` (which shows them).
"""

from __future__ import annotations

import collections
import itertools
import re
from collections.abc import Iterator
from typing import Final

from pitloom.core.unkept_params import mask_spaced_beside
from pitloom.log_masking import masked_text

__all__ = ["holds_secret"]

#: What starts a line of a comment.
_COMMENT_SIGNS: Final = " \t#/*;%!>|-'\".\\"
#: The marks before the first letter or digit of a line.
_MARKS: Final = re.compile(r"\A[\W_]+")
_HAS_LETTER: Final = re.compile(r"[^\W_]")
#: What ends a line of a comment, a table or a list of strings, or goes on with
#: it on the next.
_LINE_ENDS: Final = ("*/", "-->", "*)", "\\n", '" +')
_LINE_END_MARKS: Final = " \t|*#\\\"'`,;"
#: The longest tag that ends a line: ``<br />``.
_LONGEST_TAG: Final = 6
#: How many such signs may follow each other: ``<br>*/``.
_MOST_ENDS: Final = 3
#: How many characters a text may have for its words to be shown: more than the
#: longest GNU licence with a ``#`` before each line. A longer one costs time to search.
_LONGEST_SHOWN: Final = 50_000


def _without_mark(line: str) -> str:
    """*line* without the marks before its first letter or digit."""
    return _MARKS.sub("", line, count=1)


def _without_words_of_marks(line: str) -> str:
    """*line* without the words at its start that hold no letter or digit
    (a roff comment sign); a mark of the text (the ``=`` before a value) stays."""
    words = line.split()
    kept = itertools.dropwhile(lambda word: not _HAS_LETTER.search(word), words)
    return " ".join(kept)


def _without_end(line: str) -> str:
    """*line* without the signs and short tags that end it, and without a last
    word that holds no letter or digit."""
    for _ in range(_MOST_ENDS):
        line = line.rstrip(_LINE_END_MARKS)
        for sign in _LINE_ENDS:
            line = line.removesuffix(sign)
        tag = line.rfind("<") if line.endswith(">") else -1
        if tag >= 0 and len(line) - tag <= _LONGEST_TAG:
            line = line[:tag]
    line = line.rstrip(_LINE_END_MARKS)
    rest, *last = line.rsplit(None, 1) or [""]
    return rest if last and not _HAS_LETTER.search(last[0]) else line


def _without_end_marks(line: str) -> str:
    """:func:`_without_end` of *line*, without any mark after its last letter or
    digit."""
    line = _without_end(line)
    return _without_mark(line[::-1])[::-1]


def _without_shared_word(lines: list[str]) -> list[str]:
    """*lines* without the word that most of them start with (``REM``,
    ``dnl``); as they are when there is none."""
    first = collections.Counter(line.split(None, 1)[0] for line in lines)
    word, count = first.most_common(1)[0] if first else ("", 0)
    if count * 2 <= len(lines):
        return lines
    return [
        line[len(word) :] if line.split(None, 1)[0] == word else line for line in lines
    ]


def _forms(text: str) -> Iterator[str]:
    """*text* as it is, then on one line in each way that its lines may be
    joined: without what starts each (the signs of a comment, any marks, a word
    that most lines share), with what ends it or without, with a space between
    two or none."""
    yield text
    lines = [line for given in text.splitlines() if (line := given.strip())]
    yield from _joined(lines)
    for without in (_without_end, _without_end_marks):
        yield from _joined([line for end in lines if (line := without(end))])


def _joined(lines: list[str]) -> Iterator[str]:
    """*lines* on one line, in each way of :func:`_forms`."""
    unshared = _without_shared_word(lines)
    ways = (
        [line.lstrip(_COMMENT_SIGNS) for line in lines],
        [_without_mark(line) for line in unshared],
        [_without_words_of_marks(line) for line in unshared],
    )
    for way, by in itertools.product(ways, (" ", "")):
        yield " ".join(by.join(way).split())


def holds_secret(text: str) -> bool:
    """Whether what looks like a credential is masked anywhere in *text*, in one
    of its :func:`_forms`, or the text is too long to tell. The two halves of
    one may stand in two differences, or its name outside them, so none of the
    words can be shown. No guarantee: one parted in an odd way (inside a line, in
    two odd places) is not found."""
    if len(text) > _LONGEST_SHOWN:
        return True
    # with a line break: a text of one line is masked as a log line, which leaves
    # a URL with a space before its password
    forms = dict.fromkeys(f"{form}\n" for form in _forms(text))
    return any(mask_spaced_beside(masked_text(form)) != form for form in forms)
