# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What LicenseID says of a text beyond its matches, asked for once: the
licence texts it holds whole (:func:`whole_texts`), and whether its words are
those of a licence (:func:`checked_words`).

:meth:`licenseid.LicenseDetector.texts` and ``compare`` go through a text again
on each call, unlike ``detect``, which keeps its answers
(:func:`~pitloom.extract._license_text_match._get_detector`): an archive may
link to one text many times. An answer is kept by the text's digest and the
state of the database file, so a database updated in a long-lived process is
asked again.

See also: :mod:`pitloom.extract._license_changed_words` (the words).
"""

from __future__ import annotations

import hashlib
import os
from collections import OrderedDict
from collections.abc import Callable, Iterable
from typing import Final, TypeVar, cast

from licenseid import LicenseDetector

from pitloom.core.internal_error import reraise_internal
from pitloom.extract._license_changed_words import WordCheck, word_check
from pitloom.extract._license_variant import listed_id
from pitloom.extract._licenseid_relay import relay_licenseid_warnings

__all__ = [
    "COPIES_CUT",
    "KEPT_ANSWERS",
    "checked_among",
    "checked_apart",
    "checked_words",
    "whole_texts",
]

#: How many answers are kept, the one used longest ago dropped first: more
#: than the licence files read of any one package.
KEPT_ANSWERS: Final = 256
#: How many copies of the other texts of a file are cut out of it: each costs a
#: comparison of every text.
COPIES_CUT: Final = 4

_Answer = TypeVar("_Answer")
_Key = tuple[str, bytes, str, int, int, int]
_kept: OrderedDict[_Key, object] = OrderedDict()


def _key(detector: LicenseDetector, text: str, question: str) -> _Key | None:
    """What the answer to *question* on *text* depends on; ``None``, so it is
    not kept, when *detector* has no database file to name."""
    path = getattr(getattr(detector, "db", None), "db_path", None)
    if not isinstance(path, (str, os.PathLike)):
        return None
    try:
        found = os.stat(path)
    except (OSError, ValueError) as exc:
        reraise_internal(exc)
        return None
    digest = hashlib.sha256(text.encode("utf-8", "surrogatepass")).digest()
    return question, digest, str(path), found.st_ino, found.st_size, found.st_mtime_ns


def _asked_once(
    detector: LicenseDetector, text: str, question: str, ask: Callable[[], _Answer]
) -> _Answer:
    """The answer of *ask* to *question* on *text*, kept. Raises what it
    raises; a failure is not kept."""
    key = _key(detector, text, question)
    if key is not None and key in _kept:
        _kept.move_to_end(key)
        return cast(_Answer, _kept[key])
    with relay_licenseid_warnings(guesses=False):
        answer = ask()
    if key is not None:
        _kept[key] = answer
        while len(_kept) > KEPT_ANSWERS:
            _kept.popitem(last=False)
    return answer


def whole_texts(detector: LicenseDetector, text: str) -> list[str] | None:
    """The SPDX License List texts *text* holds whole, in file order, or
    ``None`` when *detector* finds none. Raises what LicenseID raises."""

    def ask() -> tuple[str, ...] | None:
        held: object = detector.texts(text)
        return tuple(held) if isinstance(held, list) else None

    answer = _asked_once(detector, text, "texts", ask)
    return None if answer is None else list(answer)


def checked_words(detector: LicenseDetector, text: str, licence: str) -> WordCheck:
    """Whether the words of *text* are those of *licence*
    (:func:`~pitloom.extract._license_changed_words.word_check`). Raises what
    LicenseID raises."""
    return _asked_once(
        detector, text, f"words {licence}", lambda: word_check(detector, text, licence)
    )


def _without(text: str, places: Iterable[tuple[int, int]]) -> str:
    """*text* without its *places*, given in any order; they may overlap."""
    rest, end = [], 0
    for place in sorted(places):
        rest.append(text[end : place[0]])
        end = max(end, place[1])
    return "\n\n".join((*rest, text[end:]))


def checked_among(
    detector: LicenseDetector, text: str, licence: str, others: Iterable[str]
) -> WordCheck:
    """:func:`checked_words` of *licence* in a *text* that also holds the texts of
    *others*. LicenseID finds one place of a licence, and it may run into the text
    beside it, or be a like text (``BSD-3-Clause`` for ``BSD-2-Clause``): words
    that look changed are compared again without *others* (:func:`checked_apart`).
    In a text laid out anew (HTML) no place is known, and the first answer stays.
    Raises what LicenseID raises."""
    licence = listed_id(licence)
    found = checked_words(detector, text, licence)
    if not found.is_changed:
        return found
    again = checked_apart(detector, text, licence, others)
    return found if again.problem is not None else again


def checked_apart(
    detector: LicenseDetector, text: str, licence: str, others: Iterable[str]
) -> WordCheck:
    """:func:`checked_words` of *licence* in *text* without the places of *others*,
    whose texts it holds, then, while words look changed, without the next copies
    of those, :data:`COPIES_CUT` at most; its problem is ``not located`` when what
    looks like it is the text of one of them (``X11`` in that of ``MIT``). Raises
    what LicenseID raises."""
    licence = listed_id(licence)
    left = [o for o in dict.fromkeys(map(listed_id, others)) if o != licence]
    found = None
    for copy in range(COPIES_CUT):
        places = {}
        for other in left:
            check = checked_words(detector, text, other)
            # *text* holds each once; a next copy only if its words are the same,
            # else its place may be that of *licence*
            if check.place is not None and not (copy and check.is_changed):
                places[other] = check.place
        if not places:
            break
        text, left = _without(text, places.values()), list(places)
        found = checked_words(detector, text, licence)
        if not found.is_changed:
            break
    return checked_words(detector, text, licence) if found is None else found
