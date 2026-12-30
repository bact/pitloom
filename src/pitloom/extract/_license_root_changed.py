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
from collections.abc import Collection, Iterable
from dataclasses import replace

from pitloom.extract._license_changed_words import WordCheck
from pitloom.extract._license_relation import holds_licence, terms_of, texts_name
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
from pitloom.messages.files import Cap, warn_over_comparison

log = logging.getLogger(__name__)

__all__ = ["with_changed_texts"]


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
    read: RootRead, terms: Collection[str], package: CompareBudget
) -> RootRead:
    """*read*, one of the files of :func:`with_changed_texts`; *terms*: the
    licences the metadata states."""
    found = read.statement
    if found.method != MATCHED or found.outcome == NOT_READ:
        return read
    if found.outcome == NEAR_MISS and set(found.candidates) & set(terms):
        return read
    declared = found.expression
    if declared is not None:
        if all(holds_licence(term, declared) for term in terms):
            return read
        if not any(texts_name(term, declared) for term in terms):
            return read  # another licence than any stated: a conflict
    held = _texts_of(read)
    budget = CompareBudget(part_of=package)
    for term in terms:
        same = next((one for one in held if holds_licence(term, one)), None)
        words = _compared(read.text, same or term, held, budget)
        if words is None:
            continue
        near: tuple[str, ...] = (same or term,) if words.is_changed else ()
        if same is None and not near:
            near = _near_alone(read, term, words, budget)
        if budget.reached is not None:
            return _not_compared(read, term, held, budget.reached)
        if near:
            changed = words if words.is_changed else None
            return _as(read, NEAR_MISS, near, changed)
    return read


def _compared(
    text: str, licence: str, held: Collection[str], budget: CompareBudget
) -> WordCheck | None:
    """The words of *licence* in *text*, which holds the whole texts *held*."""
    compare = checked_among if licence in held else checked_apart
    return ask_detector(
        lambda detector: compare(detector, text, licence, held, budget), declared=True
    )


def _near_alone(
    read: RootRead, licence: str, words: WordCheck, budget: CompareBudget
) -> tuple[str, ...]:
    """The licence that the part of *read*'s text at the place of *licence*, whose
    *words* were compared, is a near miss of when read alone; ``()`` when it is
    none. LicenseID marks a change that stands where a name may (``the name of`` for
    ``Neither the name of``), and does not name the text among those it holds whole."""
    if words.problem is not None or not budget.take(len(read.text)):
        return ()
    whole = ask_detector(
        lambda detector: checked_words(detector, read.text, licence), declared=True
    )
    if whole is None or whole.place is None:
        return ()
    start, end = whole.place
    source = StatementSource(read.statement.label, read.statement.path)
    alone = read_statement(read.text[start:end], source, beside_stated=True)
    if alone is None or alone.outcome != NEAR_MISS:
        return ()
    return alone.candidates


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
