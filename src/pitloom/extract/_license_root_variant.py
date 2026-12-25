# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The variant another statement of a package's metadata gives a licence
that leaves it open: the ``GPLv3+`` classifier beside ``GPL-3.0``. A variant
that is stated is never guessed. And the line on a licence text that leaves
it open (:func:`say_open_variants`).

See also: :mod:`pitloom.extract._license_root` (the caller) and
:mod:`pitloom.extract._license_conclude` (the variant of one none states).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import replace

from pitloom.core.project import ProjectMetadata
from pitloom.extract._license_compare import as_classified, each_statement, same_place
from pitloom.extract._license_conclude import ONLY, Convention, with_variant
from pitloom.extract._license_reading import is_classifier_list
from pitloom.extract._license_relation import RIGHT, VARIANT, each_term, relate
from pitloom.extract._license_root_read import (
    RootRead,
    other_metadata,
    settled_licence,
)
from pitloom.extract._license_statement import LicenseStatement
from pitloom.extract._license_variant import variant_candidates, variant_twins
from pitloom.extract._licenseid_relay import say_open_variant

__all__ = ["say_open_variants", "variant_beside"]

#: One id of a licence expression.
_ID = re.compile(r"[A-Za-z0-9.+-]+")


def _is_open(expression: str | None) -> bool:
    """Whether *expression* holds an id that leaves its variant open."""
    return expression is not None and with_variant(expression, ONLY) != expression


def _adds_variant(open_one: LicenseStatement, other: LicenseStatement) -> bool:
    """Whether *other* says what *open_one* does and its variant."""
    if other.expression is None:
        return False
    found = relate(open_one, other)
    # a term of an expression says nothing of the others
    return (found.levels, found.specific, found.term) == ((VARIANT,), RIGHT, None)


def _beside(main: RootRead, metadata: ProjectMetadata) -> Iterator[LicenseStatement]:
    """Each other statement of the source of *main*, each classifier of a
    list one, as it reads beside *main*. A list of a source that gives way
    to another (:func:`~pitloom.extract._license_root_read.settled_licence`) says
    nothing of it."""
    first = settled_licence(metadata)
    for carried in metadata.stated_licences:
        if main.source is None or carried.source == main.source:
            continue
        if not same_place(carried.source, main.source):
            continue
        if is_classifier_list(carried) and (
            first is None or not same_place(first.source, main.source)
        ):
            continue
        for one in each_statement(carried):
            if isinstance(carried.text, str):
                yield one
            else:
                told = as_classified(one, main.statement)
                yield replace(one, expression=told.expression)


def _with_term(expression: str, term: str, told: str) -> str:
    """*expression* with its *term* written as *told*."""
    word = rf"(?<![A-Za-z0-9.+-]){re.escape(term)}(?![A-Za-z0-9.+-])"
    return re.sub(word, told, expression)


def variant_beside(
    main: RootRead, metadata: ProjectMetadata
) -> LicenseStatement | None:
    """What the other statements of the project's *metadata* make of *main*,
    its settled licence, when it leaves a variant open: they are one
    statement with it, so not declared apart. The first variant stated of
    each licence: two that differ are a conflict, beside which nothing is
    concluded."""
    expression = main.statement.expression
    if main.source is None or expression is None or not _is_open(expression):
        return None
    for other in other_metadata(main, metadata):
        if _adds_variant(main.statement, other.statement):
            return other.statement
    result = None
    others = [one for other in _beside(main, metadata) for one in each_term(other)]
    for term in each_term(main.statement):
        told = (one for one in others if _adds_variant(term, one))
        if _is_open(term.expression) and (one := next(told, None)) is not None:
            text = str(one.expression)
            expression = _with_term(expression, str(term.expression), text)
            result = replace(one, expression=expression)
    return result


def _open_in(
    names: tuple[str, ...], ids: set[str], convention: Convention
) -> Iterator[tuple[str, str | None]]:
    """Each licence the first of *names* with an open variant leaves open: its
    bare id and the variant used, one of *ids*, those concluded. Where no name
    has a bare id (the texts of the GFDL families), the name concluded, else
    the first, without its suffix."""
    for name in names:
        for bare, variants in variant_candidates(name).items():
            chosen = f"{bare}-{convention}"
            held = [one for one in variants if one in ids and bare not in ids]
            yield bare, chosen if chosen in held else next(iter(held), None)
        if variant_candidates(name):
            return
    guessed = [name for name in names if variant_twins(name)]
    used = next((name for name in guessed if name in ids), None)
    for name in guessed[:1] if used is None else [used]:
        yield variant_twins(name)[0].removesuffix("-only"), used


def say_open_variants(
    statements: Iterable[LicenseStatement],
    concluded: str | None,
    convention: Convention,
) -> None:
    """One ``INFO:`` for each licence that a text of *statements* names
    without its variant, with the variant the licence *concluded* holds, of
    two (``GPL-2.0-only OR GPL-2.0-or-later``) that of the *convention*; none
    is named when nothing, another licence or the bare id is concluded. A
    stated value (``GPL-2.0``), which is no text, is not said."""
    ids = set(_ID.findall(concluded or ""))
    for statement in statements:
        if statement.written is not None or statement.variant_stated is not False:
            continue
        named = (statement.expression,) if statement.expression else ()
        for bare, used in _open_in(named or statement.candidates, ids, convention):
            say_open_variant(bare, used)
