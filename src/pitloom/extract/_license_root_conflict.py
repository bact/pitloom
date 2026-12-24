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
from dataclasses import replace
from itertools import combinations, product

from pitloom.core.field_conflict import (
    ConflictSide,
    FieldConflict,
    source_order_conflict,
)
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_classify import is_broken_expression, is_weak_licence
from pitloom.extract._license_reading import is_classifier_list, statement_of
from pitloom.extract._license_relation import (
    DIFFERS,
    SAME,
    SILENT,
    UNKNOWN,
    names_no_licence,
    relate,
    statement_family,
)
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootRead,
    as_classified,
    is_project_file,
    read_alone,
    subject_of,
)
from pitloom.extract._license_statement import NO_MATCH, NOTICE, LicenseStatement
from pitloom.extract._license_words import (
    has_unknown_operand,
    names_another_licence,
    tells_another_licence,
)
from pitloom.messages import emit
from pitloom.messages.metadata import (
    METADATA_CONFLICT,
    PACKAGE_TWO_STATEMENTS_LINE,
    TWO_STATEMENTS_LINE,
)

__all__ = ["differ", "is_of_the_list", "metadata_conflict", "statements_differ"]

log = logging.getLogger(__name__)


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
    from the manifest's text or ``file`` table is that text, folded. Two lists
    of classifiers differ unless they name the same licences; one and a licence,
    when the licence is none of them."""
    if isinstance(first.text, str) and isinstance(second.text, str):
        if first.text.split() == second.text.split():
            return False
    lists = [is_classifier_list(licence) for licence in (first, second)]
    if all(lists):
        read = [_each(licence) for licence in (first, second)]
        names = [{s.expression or s.written for s in side} for side in read]
        return names[0] != names[1]
    if any(lists):
        return _two_licences(first, second)
    one = statement_of(first, beside_stated=True)
    other = statement_of(second, beside_stated=True)
    if one is None or other is None:
        return False
    return differ(_told(first, one, other), _told(second, other, one))


def _each(licence: StatedLicence) -> list[LicenseStatement]:
    """What *licence* states: each classifier of several is one statement."""
    texts: list[str | tuple[str, ...]] = [licence.text]
    if not isinstance(licence.text, str):
        texts = [(text,) for text in licence.text]
    read = (statement_of(licence._replace(text=t), beside_stated=True) for t in texts)
    return [s for s in read if s is not None]


def _naming(statements: list[LicenseStatement]) -> list[LicenseStatement]:
    """Those of *statements* that name a licence; all when none does."""
    return [s for s in statements if not names_no_licence(s)] or statements


def is_of_the_list(first: StatedLicence, second: StatedLicence) -> bool:
    """Whether one is a list of classifiers and the other a licence that is
    one of them, or of a family among them, the list does not say which
    apply; or both are lists that name the same licences."""
    lists = [is_classifier_list(licence) for licence in (first, second)]
    if all(lists) or not any(lists):
        return all(lists) and not statements_differ(first, second)
    return any(
        relate(one, other).kind in (SAME, SILENT)
        for one, other in product(_each(first), _each(second))
    )


def _told(
    licence: StatedLicence, one: LicenseStatement, other: LicenseStatement
) -> LicenseStatement:
    """*one*, of *licence*, as it reads beside *other*."""
    return one if isinstance(licence.text, str) else as_classified(one, other)


def _two_licences(first: StatedLicence, second: StatedLicence) -> bool:
    """Whether *first* and *second* differ, whichever of several classifiers
    is taken: the list does not say which apply. One that names no licence
    (``Other/Proprietary License``) agrees with nothing. Two sources that
    name none are no difference here: neither is a licence to keep."""
    ones, others = _naming(_each(first)), _naming(_each(second))
    for side, facing in ((ones, others), (others, ones)):
        if len(side) == 1 and names_no_licence(side[0]):
            named = [s for s in facing if not names_no_licence(s)]
            return names_another_licence(side[0], named)
        if (
            len(side) == 1 < len(facing)
            and side[0].expression is None
            and is_broken_expression(side[0].written or "")
        ):
            return has_unknown_operand(side[0]) or tells_another_licence(
                side[0], facing
            )
    if any(is_weak_licence(s.written or "") for s in ones + others):
        return False
    pairs = list(product(ones, others))
    return bool(pairs) and all(
        differ(_told(first, one, other), _told(second, other, one))
        for one, other in pairs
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
    first = [main.source, None if beside is None else beside.source]
    stated.sort(key=lambda s: first.index(s.source) if s.source in first else 2)
    pair = next((p for p in combinations(stated, 2) if _two_licences(*p)), ())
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
