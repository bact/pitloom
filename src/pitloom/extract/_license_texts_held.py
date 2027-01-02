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
from collections.abc import Callable, Collection, Iterable, Sequence
from typing import Final, NamedTuple, TypeVar, cast

from licenseid import Detection, LicenseDetector

from pitloom.core.internal_error import reraise_internal
from pitloom.extract._license_changed_words import WordCheck, word_check
from pitloom.extract._license_commons_clause import (
    matches_but_clause,
    names_commons_clause,
)
from pitloom.extract._license_html_text import parseable, plain_text
from pitloom.extract._license_variant import listed_id, variant_twins
from pitloom.extract._licenseid_relay import relay_licenseid_warnings
from pitloom.messages.files import Cap

__all__ = [
    "COPIES_CUT",
    "FILE_CAP",
    "KEPT_ANSWERS",
    "PACKAGE_CAP",
    "TOO_MUCH_TEXT",
    "CompareBudget",
    "beside_whole_texts",
    "checked_among",
    "checked_apart",
    "checked_words",
    "is_limited_outside",
    "matches_of",
    "whole_texts",
]

#: How many answers are kept, the one used longest ago dropped first: more
#: than the licence files read of any one package.
KEPT_ANSWERS: Final = 256
#: How many copies of the other texts of a file are cut out of it: each costs a
#: comparison of every text.
COPIES_CUT: Final = 4
#: How many times the next copies are looked for outside the text of a licence.
OUTSIDE_COPIES: Final = 2
#: The most characters compared to tell the texts of one file apart, those of the
#: text for each licence and round: about three seconds.
FILE_CAP: Final = Cap(4_000_000, "character", "per-file-license-comparison")
#: The same for all the files of a package.
PACKAGE_CAP: Final = Cap(5_000_000, "character", "per-package-license-comparison")
#: The problem of a check that did not take place, beside LicenseID's own.
TOO_MUCH_TEXT: Final = "too much text"


# pylint: disable-next=too-few-public-methods
class CompareBudget:
    """How many characters may still be compared: those of *cap*, and no more than
    those left in the budget it is *part_of*, a package's for a file's. An answer
    kept counts as one that is not, so that the outcome is the same.
    :attr:`reached` is the cap that one more comparison was over."""

    def __init__(
        self, cap: Cap = FILE_CAP, part_of: CompareBudget | None = None
    ) -> None:
        self.cap = cap
        self.reached: Cap | None = None
        self._left = cap.limit
        self._whole = part_of

    def take(self, characters: int) -> bool:
        """Whether *characters* more may be compared; they are taken if so."""
        if characters > self._left:
            self.reached = self.cap
            return False
        if self._whole is not None and not self._whole.take(characters):
            self.reached = self._whole.reached
            return False
        self._left -= characters
        return True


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


def matches_of(detector: LicenseDetector, text: str) -> Sequence[Detection]:
    """LicenseID's matches for *text*, asked with no hint: the text of a licence in
    the metadata is read for each question on it. None for a text with the Commons
    Clause (:func:`~pitloom.extract._license_commons_clause.matches_but_clause`).
    Raises what LicenseID raises."""
    return _asked_once(
        detector, text, "matches", lambda: matches_but_clause(detector, text)
    )


def whole_texts(detector: LicenseDetector, text: str) -> list[str] | None:
    """The SPDX License List texts *text* holds whole, in file order, or
    ``None`` when *detector* finds none, or the text has the Commons Clause, which makes
    each text another licence. Raises what LicenseID raises."""
    if names_commons_clause(text):
        return None

    def ask() -> tuple[str, ...] | None:
        held: object = detector.texts(parseable(text))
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


#: Fewer characters than the text of a licence has.
_SHORTER: Final = 300


def beside_whole_texts(
    detector: LicenseDetector, text: str, licences: Iterable[str]
) -> str | None:
    """*text* without the texts of *licences* that it holds whole; ``None`` when it
    holds none of them, or LicenseID tells no place. Raises what LicenseID raises."""
    if len(text) < _SHORTER:
        return None
    held = {listed_id(one) for one in whole_texts(detector, text) or ()}
    held |= {twin for one in held for twin in variant_twins(one)}
    found = [checked_words(detector, text, one) for one in licences if one in held]
    places = [one.place for one in found if one.place and not one.is_changed]
    return _without(text, places) if places else None


class _SpentError(Exception):
    """A budget does not reach for one more comparison."""


class _Asked(NamedTuple):
    """A *detector* asked within a *budget*."""

    detector: LicenseDetector
    budget: CompareBudget

    def words(self, text: str, licence: str) -> WordCheck:
        """:func:`checked_words`; raises :class:`_SpentError` past the budget."""
        if not self.budget.take(len(text)):
            raise _SpentError
        return checked_words(self.detector, text, licence)


class _Parted(NamedTuple):
    """A text without the licence texts it holds, and those that are unchanged."""

    rest: str
    texts: tuple[str, ...]


def _outside(
    asked: _Asked, text: str, licences: Collection[str], *, is_first: bool
) -> _Parted | None:
    """*text* without the texts of *licences* and the others it holds whole; ``None``
    when none has a place, of those that stay too. A text with words added stays, as
    they may limit, but one of *licences* when *is_first*: LicenseID has read it as that
    licence."""
    others = [
        one
        for one in whole_texts(asked.detector, text) or ()
        if not {one, *variant_twins(one)} & set(licences)
    ]
    found = [(one, asked.words(text, one)) for one in (*licences, *others)]
    whole = [check.place for _, check in found if check.place and not check.is_changed]
    places = [
        check.place
        for one, check in found
        if check.place and (check.adds_none or (is_first and one in licences))
    ]
    if not any(check.place for _, check in found):
        return None
    texts = tuple(text[start:end] for start, end in whole)
    return _Parted(_without(text, places), texts)


def is_limited_outside(
    detector: LicenseDetector,
    text: str,
    licences: Iterable[str],
    limits: Callable[[str, Collection[str]], bool],
) -> bool:
    """Whether *limits* is true of what *text*, read as *licences*, holds beside their
    texts, the other texts it holds whole and the next copies of those,
    :data:`OUTSIDE_COPIES` at most, given with those texts; true too when the
    :data:`FILE_CAP` is reached first. False when LicenseID tells no place, of the text
    or of the words of a page. Raises what LicenseID raises."""
    if not limits(text, ()):
        return False
    asked = _Asked(detector, CompareBudget())
    listed = sorted({listed_id(one) for one in licences})
    # of several, one may look changed by the words between them
    is_one = len(listed) == 1
    try:
        parted = _outside(asked, text, listed, is_first=is_one)
        if parted is None:
            parted = _outside(asked, plain_text(text), listed, is_first=is_one)
        if parted is None:
            return False
        rest, texts = parted
        for _ in range(OUTSIDE_COPIES):
            if not limits(rest, texts):
                return False
            parted = _outside(asked, rest, listed, is_first=False)
            if parted is None:
                break
            rest, texts = parted.rest, (*texts, *parted.texts)
    except _SpentError:
        return True
    return limits(rest, texts)


def checked_among(
    detector: LicenseDetector,
    text: str,
    licence: str,
    others: Iterable[str],
    budget: CompareBudget | None = None,
) -> WordCheck:
    """:func:`checked_words` of *licence* in a *text* that holds its text whole, and
    those of *others*. LicenseID finds one place of a licence, and it may run into
    the text beside it, or be a like text (``BSD-3-Clause`` for ``BSD-2-Clause``):
    words that look changed are compared again without *others*
    (:func:`_without_others`), and the first answer stays when the licence is then
    not found. Its problem is :data:`TOO_MUCH_TEXT` when *budget* does not reach.
    Raises what LicenseID raises."""
    asked = _Asked(detector, budget or CompareBudget())
    licence = listed_id(licence)
    try:
        found = asked.words(text, licence)
        if not found.is_changed:
            return found
        again, _ = _without_others(asked, text, licence, _listed(others, licence))
    except _SpentError:
        return WordCheck(problem=TOO_MUCH_TEXT)
    return found if again.problem is not None else again


def checked_apart(
    detector: LicenseDetector,
    text: str,
    licence: str,
    others: Iterable[str],
    budget: CompareBudget | None = None,
) -> tuple[WordCheck, str]:
    """:func:`checked_words` of *licence* in a *text* that holds the texts of *others*
    whole and not its own, with the text that its place is one of: *text* without
    *others* (:func:`_without_others`), else *text*, for one of those may have been
    found in its place (:func:`_beside_whole`). The place may be that of a like
    licence, whole or changed: the caller asks. It is ``None`` when the licence is
    not located or LicenseID tells no place (HTML). The problem is
    :data:`TOO_MUCH_TEXT` when *budget* does not reach. Raises what LicenseID
    raises."""
    asked = _Asked(detector, budget or CompareBudget())
    licence = listed_id(licence)
    left = _listed(others, licence)
    try:
        found, rest = _without_others(asked, text, licence, left)
        if found.problem is not None and left:
            beside = _beside_whole(asked, text, licence, left)
            found, rest = (found, rest) if beside is None else (beside, text)
    except _SpentError:
        return WordCheck(problem=TOO_MUCH_TEXT), ""
    return found, rest


def _listed(licences: Iterable[str], but: str) -> list[str]:
    """The List ids of *licences*, once each, without the one of *but*, of either
    variant: ``-only`` and ``-or-later`` have one text."""
    own = {but, *variant_twins(but)}
    return [one for one in dict.fromkeys(map(listed_id, licences)) if one not in own]


def _without_others(
    asked: _Asked, text: str, licence: str, others: Sequence[str]
) -> tuple[WordCheck, str]:
    """The words of *licence* in *text* without the places of *others*, then, while
    they look changed, without the next copies of those, :data:`COPIES_CUT` at most;
    and the text left."""
    found = None
    for copy in range(COPIES_CUT):
        places = {}
        for other in others:
            check = asked.words(text, other)
            # each is held once; a next copy only if its words are the same, else
            # its place may be that of *licence*
            if check.place is not None and not (copy and check.is_changed):
                places[other] = check.place
        if not places:
            break
        text, others = _without(text, places.values()), list(places)
        found = asked.words(text, licence)
        if not found.is_changed:
            break
    return found or asked.words(text, licence), text


def _beside_whole(
    asked: _Asked, text: str, licence: str, others: Sequence[str]
) -> WordCheck | None:
    """The words of *licence* in *text*, unless what is at its place is the text of
    one of *others* (``X11`` for ``MIT``), or runs into it: each is whole beside."""
    found = asked.words(text, licence)
    if found.place is None:
        return None
    rest = _without(text, [found.place])
    beside = [asked.words(rest, other) for other in others]
    if any(one.problem is not None or one.is_changed for one in beside):
        return None
    return found
