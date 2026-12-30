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
from collections.abc import Callable
from typing import Final, TypeVar, cast

from licenseid import LicenseDetector

from pitloom.core.internal_error import reraise_internal
from pitloom.extract._license_changed_words import WordCheck, word_check
from pitloom.extract._licenseid_relay import relay_licenseid_warnings

__all__ = ["KEPT_ANSWERS", "checked_words", "whole_texts"]

#: How many answers are kept, the one used longest ago dropped first: more
#: than the licence files read of any one package.
KEPT_ANSWERS: Final = 256

_Answer = TypeVar("_Answer")
_Key = tuple[str, bytes, str, int, int, int]
_kept: OrderedDict[_Key, object] = OrderedDict()
#: What :data:`_kept` gives for a question it has no answer to.
_NOT_KEPT: Final = object()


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


def _keep(key: _Key, answer: object) -> None:
    """Keep *answer* as the one used last."""
    _kept[key] = answer
    while len(_kept) > KEPT_ANSWERS:
        _kept.popitem(last=False)


def _asked_once(
    detector: LicenseDetector, text: str, question: str, ask: Callable[[], _Answer]
) -> _Answer:
    """The answer of *ask* to *question* on *text*, kept. Raises what it
    raises; a failure is not kept."""
    key = _key(detector, text, question)
    if key is not None:
        # Taken out in one step: another thread may drop it at any time.
        kept = _kept.pop(key, _NOT_KEPT)
        if kept is not _NOT_KEPT:
            _keep(key, kept)
            return cast(_Answer, kept)
    with relay_licenseid_warnings(guesses=False):
        answer = ask()
    if key is not None:
        _keep(key, answer)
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
