# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The words that say which versions of a GNU licence apply: no term of limit.

See also: :mod:`pitloom.extract._license_changed_words` (the rule on the words that
a text adds).
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Sequence
from typing import Final

__all__ = ["without_versions"]

#: The words of ``version 3 of the GNU General Public License only`` and of ``and no
#: later version``; numbers are such words too.
_WORDS: Final = frozenset(
    "affero and any but general gnu later lesser library license no not of only or"
    " other public that the version versions".split()
)
#: What a phrase of versions is told by: ``version``, ``gplv2``, ``lgpl``, ``v3``.
_TOLD: Final = re.compile(r"versions?|[al]?gpl(?:v[0-9]+)?|v[0-9]+")
#: What tells a phrase of versions from ``evaluation version only``, a number and a GNU
#: name aside; and the words of the notice that one follows.
_OF_VERSIONS: Final = frozenset({"any", "later", "other"})
_BEFORE: Final = frozenset({"foundation", "under"})
#: The end of a phrase that limits more than the version before these words:
#: ``version 2 only for students``, ``not by companies``.
_LIMITING: Final = frozenset({"not", "only"})
_WHOM: Final = frozenset({"by", "for", "to"})


def _is_of_version(word: str) -> bool:
    return word in _WORDS or word.isdigit() or _TOLD.fullmatch(word) is not None


def _is_phrase(part: Sequence[str], before: Sequence[str]) -> bool:
    """Whether *part* is a phrase of versions after the words *before* it: not the end
    of ``a personal license only``, whose first word is no such word."""
    if not (any(map(_TOLD.fullmatch, part)) or {"license", "only"} <= set(part)):
        return False
    if not before or before[-1] in _BEFORE:
        return True
    return any(
        word in _OF_VERSIONS or "gpl" in word or word[-1].isdigit() for word in part
    )


def without_versions(words: Sequence[str]) -> list[str]:
    """*words*, a difference of a text, without each phrase of versions: one that says
    ``version`` or has a short GNU name (``GPLv2 only``), or ``license`` with ``only``.
    A phrase of fewer words (``only``) is one beside the words that the text shares with
    the licence: at the start, with nothing or ``This program`` after it, or right after
    ``Free Software Foundation``. Its last ``only`` stays before whom it is for."""
    parts = [
        (is_one, list(g)) for is_one, g in itertools.groupby(words, _is_of_version)
    ]
    kept: list[str] = []
    for index, (is_one, part) in enumerate(parts):
        after = parts[index + 1][1][0] if index + 1 < len(parts) else "this"
        is_phrase = _is_phrase(part, kept)
        is_beside = kept[-1:] == ["foundation"] or (not index and after == "this")
        if not is_one or not (is_phrase or is_beside):
            kept += part
        elif part[-1] in _LIMITING and after in _WHOM:
            kept.append(part[-1])
    return kept
