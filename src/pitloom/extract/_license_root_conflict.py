# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two statements of one project's metadata that differ: a ``License`` field
and a classifier, an sdist's ``PKG-INFO`` and its manifest.

See also: :mod:`pitloom.extract._license_root` (what is concluded beside
such a conflict), :mod:`pitloom.extract.project._field_agreement` (two
sources a reader compares).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from dataclasses import replace
from itertools import combinations, product
from typing import Final

from pitloom.core.field_conflict import (
    ConflictSide,
    FieldConflict,
    source_order_conflict,
)
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_classify import is_broken_expression, is_weak_licence
from pitloom.extract._license_compare import (
    as_classified,
    differing_within,
    each_statement,
    same_place,
    source_licences,
    unnamed_of,
)
from pitloom.extract._license_reading import is_classifier_list, statement_of
from pitloom.extract._license_relation import (
    DIFFERS,
    SAME,
    SILENT,
    UNKNOWN,
    each_term,
    names_no_licence,
    relate,
    statement_family,
)
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootRead,
    is_project_file,
    read_alone,
    subject_of,
)
from pitloom.extract._license_statement import NO_MATCH, NOTICE, LicenseStatement
from pitloom.extract._license_words import (
    names_another_licence,
    names_licence_of,
    tells_a_licence,
    tells_another_licence,
)
from pitloom.messages import emit
from pitloom.messages.metadata import (
    METADATA_CONFLICT,
    PACKAGE_TWO_STATEMENTS_LINE,
    TWO_STATEMENTS_LINE,
)

__all__ = ["differ", "metadata_conflict", "statements_differ"]

log = logging.getLogger(__name__)

#: An expression that offers a choice of licences.
_CHOICE: Final = re.compile(r"\bOR\b")


def _as_noticed(statement: LicenseStatement) -> LicenseStatement:
    """*statement*, a notice of one licence as that licence."""
    if statement.outcome != NOTICE or len(statement.candidates) != 1:
        return statement
    return replace(statement, expression=statement.candidates[0])


def differ(first: LicenseStatement, second: LicenseStatement) -> bool:
    """Whether two statements of one project's metadata state two licences.
    One that names no licence states none; one may say less or more of the
    variant or name a family that LicenseID does not tell the other is
    outside; a notice says which licence it is of; a text that could not be
    read, or that names no one licence, tells nothing."""
    first_none, second_none = names_no_licence(first), names_no_licence(second)
    if first_none != second_none:
        silent, other = (first, second) if first_none else (second, first)
        return names_another_licence(silent, [other])
    if first_none:
        return first.written != second.written
    first, second = _as_noticed(first), _as_noticed(second)
    if any(s.expression is None and s.outcome != NO_MATCH for s in (first, second)):
        return False
    if any(is_broken_expression(s.written or "") for s in (first, second)):
        return first.written != second.written
    families = [statement_family(s) for s in (first, second)].count(None)
    found = relate(first, second)
    return found.kind == DIFFERS or (found.kind == UNKNOWN and families != 1)


def statements_differ(first: StatedLicence, second: StatedLicence) -> bool:
    """:func:`differ` for two licences as carried. The header a build wrote
    from the manifest's text or ``file`` table is that text, folded."""
    if is_classifier_list(first) or is_classifier_list(second):
        return _list_differs(first, second)
    if isinstance(first.text, str) and isinstance(second.text, str):
        if first.text.split() == second.text.split():
            return False
    one = statement_of(first, beside_stated=True)
    other = statement_of(second, beside_stated=True)
    if one is None or other is None:
        return False
    return differ(_told(first, one, other), _told(second, other, one))


def _list_differs(first: StatedLicence, second: StatedLicence) -> bool:
    """:func:`statements_differ` when either is a list of classifiers. One
    licence agrees with a list that names it; of two that each name several,
    only the same ones do, joined by no ``OR``."""
    ones, others = each_statement(first), each_statement(second)
    for side, facing in ((ones, others), (others, ones)):
        if len(side) == 1 and names_no_licence(side[0]):
            word = side[0].written or ""
            unnamed = (not names_licence_of(word, one) for one in facing)
            return tells_a_licence(side[0]) and any(unnamed)
    terms = [[t for s in side for t in each_term(s)] for side in (ones, others)]
    if min(map(len, terms)) > 1:
        named = [{t.expression or t.written for t in side} for side in terms]
        choice = any(_CHOICE.search(s.expression or "") for s in ones + others)
        return choice or named[0] != named[1]
    # a family that a list names (``BSD License``) tells of no one licence
    alone = ones if len(ones) == 1 else others
    if statement_family(alone[0]) is not None:
        return _two_licences(first, second)
    return all(
        relate(_told(first, one, other), _told(second, other, one)).kind
        not in (SAME, SILENT)
        for one, other in product(ones, others)
        if one.expression is not None and other.expression is not None
    )


def _told(
    licence: StatedLicence, one: LicenseStatement, other: LicenseStatement
) -> LicenseStatement:
    """*one*, of *licence*, as it reads beside *other*."""
    return one if isinstance(licence.text, str) else as_classified(one, other)


def _two_licences(first: StatedLicence, second: StatedLicence) -> bool:
    """Whether *first* and *second* differ, whichever of several classifiers
    is taken: that all of them apply is assumed. Two that name no licence
    are no difference here: neither is a licence to keep."""
    ones, others = each_statement(first), each_statement(second)
    for side, facing in ((ones, others), (others, ones)):
        if len(side) == 1 and names_no_licence(side[0]):
            named = [s for s in facing if not names_no_licence(s)]
            return names_another_licence(side[0], named)
        if (
            len(side) == 1 < len(facing)
            and side[0].expression is None
            and is_broken_expression(side[0].written or "")
        ):
            return tells_another_licence(side[0], facing)
    if any(is_weak_licence(s.written or "") for s in ones + others):
        return False
    pairs = list(product(ones, others))
    return bool(pairs) and all(
        differ(_told(first, one, other), _told(second, other, one))
        for one, other in pairs
    )


def _are_apart(
    first: StatedLicence, second: StatedLicence, own: Sequence[StatedLicence]
) -> bool:
    """:func:`_two_licences`, but for a list of classifiers of the source of
    the settled licence, which states *own*: beside a field of that source
    the licences each names are compared; and when no field of it names a
    licence, so that the list stands, a statement of another source differs
    also when it names one that the list does not."""
    lists = [s for s in (first, second) if s in own and is_classifier_list(s)]
    if not lists:
        return _two_licences(first, second)
    if first in own and second in own:
        return differing_within(source_licences([first, second])) is not None
    held = source_licences(own)
    listed = [one for one in held.classifiers if one.names]
    if listed and not any(one.names for one in held.fields):
        other = source_licences([second if first in own else first])
        named = [one for one in (*other.fields, *other.classifiers) if one.names]
        if unnamed_of(named, listed, certain=True):
            return True
    return _two_licences(first, second)


def metadata_conflict(
    main: RootRead, beside: RootRead | None, metadata: ProjectMetadata
) -> FieldConflict | None:
    """The conflict of the first two statements of the project's *metadata*
    that differ, *main*, its settled licence, before the others and *beside*,
    the one declared in its place, next, with one
    ``WARNING:`` (``metadata-conflict``); ``None`` when there is none. For a
    licence of a reader only: a library caller's has no source."""
    if main.source is None:
        return None
    stated = [s for s in metadata.stated_licences if not is_project_file(s)]
    own = [s for s in stated if same_place(s.source, main.source)]
    lists = [s.source for s in own if is_classifier_list(s)]
    first = [main.source, *lists, None if beside is None else beside.source]
    stated.sort(
        key=lambda s: first.index(s.source) if s.source in first else len(first)
    )
    pairs = combinations(stated, 2)
    pair = next((p for p in pairs if _are_apart(*p, own)), ())
    sides = [s for s in (_side(one, main) for one in pair) if s is not None]
    if not sides:
        return None
    kept, dropped = sides
    emit(
        log,
        METADATA_CONFLICT,
        logging.WARNING,
        line=TWO_STATEMENTS_LINE
        if main.package is None
        else PACKAGE_TWO_STATEMENTS_LINE,
        once=f"two-licences|{metadata.name}|{kept}|{dropped}",
        **subject_of(main),
        field=DECLARED_KEY,
        kept=kept.value,
        dropped=dropped.value,
    )
    return source_order_conflict(DECLARED_KEY, kept, dropped)


def _side(licence: StatedLicence, main: RootRead) -> ConflictSide | None:
    """*licence* as one side of the record, *main* as it is declared."""
    if licence.source == main.source:
        return ConflictSide(*main.licence)
    read = read_alone(licence, beside_stated=True)
    return None if read is None else ConflictSide(*read.licence)
