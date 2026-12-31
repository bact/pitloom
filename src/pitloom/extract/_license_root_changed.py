# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file that holds the text of a licence the metadata states, with a
word of it changed, beside other texts: a near miss, as that text is alone.

LicenseID does not name such a text among those a file holds whole, and gives no
match, or that of another text, for the file.

See also: :mod:`pitloom.extract._license_root` (the caller),
:mod:`pitloom.extract._license_texts_held` (the comparison and its limits) and
:mod:`pitloom.extract._license_root_read` (one statement).
"""

from __future__ import annotations

import logging
from collections.abc import Collection, Iterable, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from pitloom.extract._license_changed_words import WordCheck
from pitloom.extract._license_relation import holds_licence, terms_of
from pitloom.extract._license_root_read import RootRead
from pitloom.extract._license_statement import (
    ID,
    MATCHED,
    NEAR_MISS,
    NOT_READ,
    READ,
    SEVERAL_TEXTS,
    LicenseStatement,
    Outcome,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_texts_held import (
    PACKAGE_CAP,
    CompareBudget,
    checked_among,
    checked_apart,
    checked_words,
    whole_texts,
)
from pitloom.extract._license_variant import listed_id
from pitloom.extract._licenseid_relay import relay_licenseid_warnings
from pitloom.messages.files import Cap, warn_over_comparison

if TYPE_CHECKING:
    from licenseid import LicenseDetector

log = logging.getLogger(__name__)

__all__ = ["with_changed_texts"]

#: How many of the licences ranked for a text a changed one is compared with, to
#: tell the closest.
RIVALS: Final = 5


def with_changed_texts(
    files: Iterable[RootRead], named: Collection[str]
) -> list[RootRead]:
    """*files*, the licence files of one package; each that holds the text of a
    licence *named* by the metadata with a word changed is a near miss of it.

    Not when the file has a second copy, unchanged, for LicenseID finds one place
    of a licence. A changed text of another licence is of code the package
    bundles. A file with more text than may be compared leaves the licence open:
    it has the cap (:attr:`~RootRead.over_cap`), which one ``WARNING:`` says."""
    package = CompareBudget(PACKAGE_CAP)
    terms = _terms(named)
    return [_with_changed_text(read, terms, package) for read in files]


def _terms(named: Iterable[str]) -> list[str]:
    """The single licences of the SPDX License List that the expressions *named*
    hold, without an exception."""
    return list(
        dict.fromkeys(
            term.text.split(" WITH ", 1)[0]
            for one in named
            for term in terms_of(LicenseStatement(one, READ, ID, expression=one))
            if term.listed
        )
    )


def _texts_of(read: RootRead) -> tuple[str, ...]:
    """The licences whose whole text the file *read* holds."""
    if read.statement.outcome == SEVERAL_TEXTS:
        return read.statement.candidates
    held = ask_detector(lambda d: whole_texts(d, read.text), declared=True)
    return tuple(held or ())


def _with_changed_text(
    read: RootRead, terms: Sequence[str], package: CompareBudget
) -> RootRead:
    """*read*, one of the files of :func:`with_changed_texts`; *terms*: the
    licences the metadata states."""
    if not terms or not _is_to_compare(read.statement, terms):
        return read
    held = _texts_of(read)
    budget = CompareBudget(part_of=package)
    for term in terms:
        same = next((one for one in held if holds_licence(term, one)), None)
        if same is not None:
            words = _changed_among(read.text, same, held, budget)
        else:
            words = _changed_apart(read, term, held, budget)
        if budget.reached is not None:
            return _not_compared(read, term, held, budget.reached)
        if words is not None:
            shown = words if words.is_changed else None
            return _as(read, NEAR_MISS, (same or term,), shown)
    return read


def _is_to_compare(found: LicenseStatement, terms: Sequence[str]) -> bool:
    """Whether *found*, what a file says, leaves to ask if it has a changed text of
    one of *terms*: not when it was not matched, is a near miss of one already, or
    declares the one stated."""
    if found.method != MATCHED or found.outcome == NOT_READ:
        return False
    if found.outcome == NEAR_MISS:
        return set(found.candidates).isdisjoint(terms)
    declared = found.expression
    return declared is None or not all(holds_licence(term, declared) for term in terms)


def _changed_among(
    text: str, licence: str, held: Collection[str], budget: CompareBudget
) -> WordCheck | None:
    """The words of *licence*, one of the whole texts *held* by *text*, if changed."""
    words = ask_detector(
        lambda detector: checked_among(detector, text, licence, held, budget),
        declared=True,
    )
    return words if words is not None and words.is_changed else None


def _changed_apart(
    read: RootRead, licence: str, held: Collection[str], budget: CompareBudget
) -> WordCheck | None:
    """The words of *licence*, which is none of the whole texts *held* by *read*'s,
    if a part of it is a changed text of *licence*: no other licence is closer to
    that part (:func:`_is_closest`). A changed text of a like one (BSD-2-Clause for
    BSD-3-Clause) is of code the package bundles.

    The words may look unchanged: LicenseID marks a change that stands where a name
    may (``the name of`` for ``Neither the name of``) when it reads the part, which
    is then a near miss."""
    found = ask_detector(
        lambda detector: checked_apart(detector, read.text, licence, held, budget),
        declared=True,
    )
    if found is None or found[0].place is None:
        return None
    words, (start, end) = found[0], found[0].place
    size = end - start
    text = found[1][start:]
    if words.size > len(text[:size].split()):
        return None  # more words differ than are there: most are of another text
    if not budget.take(RIVALS * len(text)):
        return None
    if not words.is_changed:
        source = StatementSource(read.statement.label, read.statement.path)
        alone = read_statement(text[:size], source, beside_stated=True)
        if alone is None or alone.outcome != NEAR_MISS:
            return None
    is_closest = ask_detector(
        lambda detector: _is_closest(detector, text, licence, (words.size, size)),
        declared=True,
    )
    return words if is_closest else None


def _is_closest(
    detector: LicenseDetector, text: str, licence: str, own: tuple[int, int]
) -> bool:
    """Whether no other licence is closer to what *text* starts with: *licence*, with
    its *own* count of words that differ, and the place it ends. None is, of the
    first :data:`RIVALS` that LicenseID ranks there and whose place overlaps. The
    words that only one of the two places has differ from the other licence."""
    size, end = own
    with relay_licenseid_warnings(guesses=False):
        # as far again is read: another licence may have terms there, and the texts
        # after it would be ranked before it
        rows = detector.detect(text[: 2 * end])[:RIVALS]
    for rival in dict.fromkeys(listed_id(str(row["expression"])) for row in rows):
        found = checked_words(detector, text, rival)
        if rival == listed_id(licence) or found.place is None:
            continue
        start, rival_end = found.place
        unread = len(text[:start].split()) + len(text[rival_end:end].split())
        beyond = len(text[end:rival_end].split())
        if start < end and found.size + unread < size + beyond:
            return False
    return True


def _as(
    read: RootRead, outcome: Outcome, licences: tuple[str, ...], words: WordCheck | None
) -> RootRead:
    """*read* with *outcome*, the *licences* it names and declares none of."""
    statement = replace(
        read.statement,
        outcome=outcome,
        expression=None,
        candidates=licences,
        words=words,
    )
    return replace(read, statement=statement)


def _not_compared(
    read: RootRead, licence: str, held: tuple[str, ...], cap: Cap
) -> RootRead:
    """*read*, whose text was not compared with that of *licence* for *cap*, which
    is said."""
    warn_over_comparison(log, cap, read.shown, licence, package=read.package)
    return replace(_as(read, SEVERAL_TEXTS, held, None), over_cap=cap)
