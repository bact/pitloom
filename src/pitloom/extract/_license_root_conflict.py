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
from collections.abc import Iterable, Sequence
from dataclasses import replace
from itertools import combinations, product
from typing import Final, cast

from pitloom.core.claim import SourceRef
from pitloom.core.field_conflict import (
    ConflictSide,
    FieldConflict,
    source_order_conflict,
)
from pitloom.core.license_text_ref import same_words
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_apart import Others, without_expression
from pitloom.extract._license_classify import is_broken_expression
from pitloom.extract._license_compare import (
    as_classified,
    differing_within,
    each_statement,
    same_place,
    source_licences,
    told_beside,
)
from pitloom.extract._license_declared import tells_another_licence
from pitloom.extract._license_each import EachLicence
from pitloom.extract._license_many import FEW
from pitloom.extract._license_reading import (
    is_classifier_list,
    licence_text,
    statement_of,
)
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
from pitloom.extract._license_value_beside import names_another_licence
from pitloom.extract._license_words import names_licence_of, tells_a_licence
from pitloom.messages import emit
from pitloom.messages.metadata import (
    METADATA_CONFLICT,
    PACKAGE_TWO_STATEMENTS_LINE,
    TWO_STATEMENTS_LINE,
)

__all__ = ["differ", "metadata_conflict", "statements_differ"]

log = logging.getLogger(__name__)

#: Up to this many pairs of two lists are each compared.
FEW_PAIRS: Final = FEW * FEW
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
    only the same ones do, joined by no ``OR``. One that states none is no
    difference."""
    ones, others = each_statement(first), each_statement(second)
    if not (ones and others):
        return False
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
    if len(ones) * len(others) > FEW_PAIRS:
        return _all_differ(first, second)
    pairs = list(product(ones, others))
    return bool(pairs) and all(
        differ(_told(first, one, other), _told(second, other, one))
        for one, other in pairs
    )


def _all_differ(first: StatedLicence, second: StatedLicence) -> bool:
    """Whether each statement of *first* differs from each of *second*, with
    no comparison of every pair. What a classifier says depends on whether the
    other names LGPL 2.1 (:func:`as_classified`), and on no more of it."""
    ones, others = map(_by_lgpl, (each_statement(first), each_statement(second)))
    return all(
        _each_apart(
            [_told(first, one, facing[0]) for one in side],
            [_told(second, one, side[0]) for one in facing],
        )
        for side, facing in product(ones, others)
        if side and facing
    )


def _by_lgpl(side: list[LicenseStatement]) -> list[list[LicenseStatement]]:
    """Those of *side* that do not name LGPL 2.1, and those that do."""
    return [
        [one for one in side if bool(told_beside([one])) is n] for n in (True, False)
    ]


def _each_apart(
    ones: Sequence[LicenseStatement], others: Sequence[LicenseStatement]
) -> bool:
    """Whether each of *ones* and each of *others* :func:`differ`."""
    silent, named = _silent_and_named(ones)
    unnamed, facing = _silent_and_named(others)
    if not {one.written for one in silent}.isdisjoint(one.written for one in unnamed):
        return False
    return (
        _all_name_another(silent, facing)
        and _all_name_another(unnamed, named)
        and _licences_apart(named, facing)
    )


def _silent_and_named(
    side: Iterable[LicenseStatement],
) -> tuple[list[LicenseStatement], list[LicenseStatement]]:
    """Those of *side* that name no licence, and those that do."""
    found: tuple[list[LicenseStatement], list[LicenseStatement]] = ([], [])
    for one in side:
        found[not names_no_licence(one)].append(_as_noticed(one))
    return found


def _all_name_another(
    silent: Sequence[LicenseStatement], named: Sequence[LicenseStatement]
) -> bool:
    """Whether each of *silent* names a licence that is not that of any one
    of *named*."""
    if not (silent and named):
        return True
    return all(map(EachLicence(named).is_none_of, silent))


def _licences_apart(
    ones: Sequence[LicenseStatement], others: Sequence[LicenseStatement]
) -> bool:
    """:func:`_each_apart` of statements that each name a licence, or are of
    a text that tells none."""
    if not (ones and others):
        return True
    if any(s.expression is None and s.outcome != NO_MATCH for s in (*ones, *others)):
        return False
    broken = {one.written for one in ones if _is_broken(one)}
    if not broken.isdisjoint(one.written for one in others):
        return False
    told, facing = ([s for s in side if not _is_broken(s)] for side in (ones, others))
    apart = Others(facing)
    return (
        not any(apart.agree(one) for one in told if one.expression is not None)
        and all(differ(one, s) for one in without_expression(told) for s in facing)
        and all(differ(one, s) for one in without_expression(facing) for s in told)
    )


def _is_broken(statement: LicenseStatement) -> bool:
    return is_broken_expression(statement.written or "")


def _are_apart(first: StatedLicence, second: StatedLicence, settled: SourceRef) -> bool:
    """:func:`_two_licences`, but for a field and a list of classifiers of the
    source of the *settled* licence, which are compared by the licences each
    names."""
    own = all(same_place(s.source, settled) for s in (first, second))
    if own and any(is_classifier_list(one) for one in (first, second)):
        return differing_within(source_licences([first, second]))
    return _two_licences(first, second)


def _is_said_again(
    licence: StatedLicence, settled: SourceRef, stated: Sequence[StatedLicence]
) -> bool:
    """Whether the source of the *settled* licence has the text of *licence*, of another
    source (the ``pyproject.toml`` of an sdist), too: that says nothing more."""
    return not same_place(licence.source, settled) and any(
        one.text == licence.text and same_place(one.source, settled) for one in stated
    )


def _differ_beside(main: RootRead, first: StatedLicence, second: StatedLicence) -> bool:
    """:func:`_are_apart`, but for the text of a licence file that *main* is: that is no
    value, whatever it says, and differs where it names another licence."""
    source = cast(SourceRef, main.source)
    if not (main.statement.is_file_text and names_no_licence(main.statement)):
        return _are_apart(first, second, source)
    words = same_words(main.text)
    others = [
        one for one in (first, second) if same_words(licence_text(one) or "") != words
    ]
    if len(others) == 2:
        return _are_apart(first, second, source)
    named = (s for one in others for s in each_statement(one))
    return names_another_licence(
        main.statement, [s for s in named if not names_no_licence(s)]
    )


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
    stated = [s for s in stated if not _is_said_again(s, main.source, stated)]
    first = [main.source, None if beside is None else beside.source]
    stated.sort(key=lambda s: first.index(s.source) if s.source in first else 2)
    pairs = combinations(stated, 2)
    pair = next((p for p in pairs if _differ_beside(main, *p)), ())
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
        return ConflictSide(main.licence.value, main.licence.entry)
    read = read_alone(licence, beside_stated=True)
    return (
        None if read is None else ConflictSide(read.licence.value, read.licence.entry)
    )
