# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether two statements of one project's or package's licence state two
licences: a ``License`` field, a classifier or a list of them, an sdist's
``PKG-INFO`` and its manifest.

See also: :mod:`pitloom.extract._license_relation` (how two expressions
relate) and :mod:`pitloom.extract._license_root_conflict` (what is said of two
that differ).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import replace
from itertools import product
from typing import Final

from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_classify import is_broken_expression, is_weak_licence
from pitloom.extract._license_reading import is_classifier_list, statement_of
from pitloom.extract._license_relation import (
    DIFFERS,
    RIGHT,
    SAME,
    SILENT,
    UNKNOWN,
    each_term,
    names_no_licence,
    relate,
    statement_family,
)
from pitloom.extract._license_statement import (
    NO_MATCH,
    NOTICE,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_words import (
    has_unknown_operand,
    names_another_licence,
    tells_another_licence,
)

__all__ = [
    "as_classified",
    "differ",
    "differing",
    "each_statement",
    "named_by",
    "one_names_none",
    "statements_differ",
    "two_licences",
    "unnamed_of",
    "voices",
    "widest_list",
]

_LGPL_21: Final = "LGPL-2.1"


def as_classified(
    classifier: LicenseStatement, other: LicenseStatement
) -> LicenseStatement:
    """What *classifier* says beside *other*. The trove list has no LGPL
    2.1: a project of that version can only name version 2."""
    expression = classifier.expression
    if expression is None or _LGPL_21 not in (other.expression or ""):
        return classifier
    told = expression.replace("LGPL-2.0", _LGPL_21)
    return read_statement(told, StatementSource("license")) or classifier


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
    of classifiers differ when each names a licence the other does not; a list
    and a licence, by :func:`two_licences`."""
    if isinstance(first.text, str) and isinstance(second.text, str):
        if first.text.split() == second.text.split():
            return False
    lists = [is_classifier_list(licence) for licence in (first, second)]
    if all(lists):
        ones, others = named_by(first), named_by(second)
        return not (ones <= others or others <= ones)
    if any(lists):
        return two_licences(first, second)
    one = statement_of(first, beside_stated=True)
    other = statement_of(second, beside_stated=True)
    if one is None or other is None:
        return False
    return differ(_told(first, one, other), _told(second, other, one))


def each_statement(licence: StatedLicence) -> list[LicenseStatement]:
    """What *licence* states: each classifier of several is one statement."""
    texts: list[str | tuple[str, ...]] = [licence.text]
    if not isinstance(licence.text, str):
        texts = [(text,) for text in licence.text]
    read = (statement_of(licence._replace(text=t), beside_stated=True) for t in texts)
    return [s for s in read if s is not None]


def named_by(licence: StatedLicence) -> frozenset[str]:
    """The licences the classifiers of *licence* name, a name that is no
    SPDX licence as written."""
    return frozenset(
        s.expression or (s.written or "").casefold() for s in each_statement(licence)
    )


def widest_list(stated: Iterable[StatedLicence]) -> StatedLicence | None:
    """The first of the lists of classifiers in *stated* that names most
    licences; ``None`` when there is none."""
    lists = [one for one in stated if is_classifier_list(one)]
    return max(lists, key=lambda one: len(named_by(one)), default=None)


def unnamed_of(listed: StatedLicence, statement: LicenseStatement) -> list[str]:
    """The names in *listed*, a list of classifiers, that *statement*, the
    licence declared, does not hold."""
    terms = each_term(statement)
    return [
        (one.written or "").strip()
        for one in each_statement(listed)
        if not any(
            relate(term, as_classified(one, term)).kind in (SAME, SILENT)
            for term in terms
        )
    ]


def _names_licence(read: LicenseStatement) -> bool:
    """Whether *read* names a licence, a family or a broken expression."""
    return not names_no_licence(read) or is_broken_expression(read.written or "")


def one_names_none(first: StatedLicence, second: StatedLicence) -> bool:
    """Whether just one of *first* and *second* names a licence."""
    read = [statement_of(one, beside_stated=True) for one in (first, second)]
    return [r is not None and _names_licence(r) for r in read].count(True) == 1


def _variant_of(
    listed: StatedLicence, fields: Sequence[LicenseStatement]
) -> StatedLicence | None:
    """The classifiers of the list *listed* that say more of a licence one of
    *fields* states, a variant it leaves open; ``None`` when none does."""
    terms = [term for one in fields for term in each_term(one)]
    kept = []
    for text in listed.text:
        for one in each_statement(listed._replace(text=(text,))):
            found = (relate(term, as_classified(one, term)) for term in terms)
            if any((r.kind, r.specific) == (SILENT, RIGHT) for r in found):
                kept.append(text)
    return listed._replace(text=tuple(kept)) if kept else None


def voices(stated: Sequence[StatedLicence]) -> list[StatedLicence]:
    """Those of *stated*, the licence field and the classifiers of one
    source, that speak for it: no placeholder, and of a list of classifiers
    beside a field that names a licence, only those that add to it."""
    said = [
        one
        for one in stated
        if not (isinstance(one.text, str) and is_weak_licence(one.text.strip()))
    ]
    read = (
        statement_of(o, beside_stated=True) for o in said if isinstance(o.text, str)
    )
    fields = [one for one in read if one is not None and _names_licence(one)]
    if not fields:
        return said
    told = (_variant_of(o, fields) if is_classifier_list(o) else o for o in said)
    return [one for one in told if one is not None]


def differing(
    ours: Sequence[StatedLicence], theirs: Sequence[StatedLicence]
) -> tuple[StatedLicence, StatedLicence] | None:
    """The first of *ours* and of *theirs*, what two sources state, that
    differ; ``None`` when the two agree."""
    pairs = product(voices(ours), voices(theirs))
    return next((pair for pair in pairs if statements_differ(*pair)), None)


def _naming(statements: list[LicenseStatement]) -> list[LicenseStatement]:
    """Those of *statements* that name a licence; all when none does."""
    return [s for s in statements if not names_no_licence(s)] or statements


def _told(
    licence: StatedLicence, one: LicenseStatement, other: LicenseStatement
) -> LicenseStatement:
    """*one*, of *licence*, as it reads beside *other*."""
    return one if isinstance(licence.text, str) else as_classified(one, other)


def two_licences(first: StatedLicence, second: StatedLicence) -> bool:
    """Whether *first* and *second* differ. A list of classifiers does not say
    which apply: it differs from an expression when each names a licence the
    other does not. One that names no licence
    (``Other/Proprietary License``) agrees with nothing. Two sources that
    name none are no difference here: neither is a licence to keep."""
    ones, others = _naming(each_statement(first)), _naming(each_statement(second))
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
    listed = is_classifier_list(first) or is_classifier_list(second)
    if listed:
        ones = [term for one in ones for term in each_term(one)]
        others = [term for one in others for term in each_term(one)]
    apart = [
        [differ(_told(first, o, other), _told(second, other, o)) for other in others]
        for o in ones
    ]
    if not (ones and others):
        return False
    if not listed:
        return all(map(all, apart))
    return any(map(all, apart)) and any(map(all, zip(*apart, strict=True)))
