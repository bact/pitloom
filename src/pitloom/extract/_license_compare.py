# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether one source of a licence states two: a manifest, an sdist's
``PKG-INFO``, an installed copy, each with its licence fields and its
``License ::`` classifiers, compared by the set of licences they name.

See also: :mod:`pitloom.extract._license_relation` (how two expressions
relate), :mod:`pitloom.extract._license_root_conflict` (what is said of two
that differ) and :mod:`pitloom.extract._license_root_list` (what is declared
of those that agree).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import replace
from itertools import combinations, islice, product
from typing import Final, NamedTuple

from pitloom.core.claim import SourceRef
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_classify import is_broken_expression, is_weak_licence
from pitloom.extract._license_declared import tells_another_licence
from pitloom.extract._license_reading import is_expression_field, statement_of
from pitloom.extract._license_relation import (
    DIFFERS,
    RIGHT,
    SAME,
    SILENT,
    UNKNOWN,
    VARIANT,
    each_term,
    names_no_licence,
    relate,
    statement_family,
    states_proprietary,
)
from pitloom.extract._license_statement import (
    NO_MATCH,
    NOTICE,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_value_beside import names_another_licence
from pitloom.extract._license_words import names_licence_of, operands_of, plain_words

__all__ = [
    "Item",
    "SourceLicences",
    "adds_variant",
    "as_classified",
    "certainly_unnamed",
    "differing_within",
    "each_statement",
    "same_place",
    "told_beside",
    "source_licences",
    "unnamed_by_broken",
    "unnamed_of",
]

_LGPL_21: Final = "LGPL-2.1"

#: Two statements that differ.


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


def told_beside(others: Iterable[LicenseStatement]) -> list[LicenseStatement]:
    """Those of *others* that a classifier beside all of them reads by
    (:func:`as_classified`): two, as from the second on it reads the same."""
    return list(islice((o for o in others if _LGPL_21 in (o.expression or "")), 2))


class Item(NamedTuple):
    """One statement of a source: a licence field, or one classifier (of
    *whole*, the classifiers of the source, as carried)."""

    licence: StatedLicence
    read: LicenseStatement
    whole: StatedLicence

    @property
    def classified(self) -> bool:
        """Whether it is a classifier."""
        return not isinstance(self.licence.text, str)

    @property
    def names(self) -> bool:
        """Whether it names a licence, a family of licences, or is a broken
        expression or a bare ``Proprietary``."""
        read = self.read
        if read.expression is None and read.outcome != NO_MATCH:
            return False
        return not names_no_licence(read)

    @property
    def is_expression(self) -> bool:
        """Whether it is an SPDX license expression in a field for one."""
        return self.read.expression is not None and is_expression_field(self.licence)

    @property
    def is_broken(self) -> bool:
        """Whether it is an expression LicenseID cannot read."""
        written = self.read.written or ""
        return self.read.expression is None and is_broken_expression(written)

    @property
    def words(self) -> tuple[str, ...]:
        """Its text as compared: a header a build wrote from a manifest's
        text or ``file`` table is that text, folded."""
        text = self.licence.text
        return tuple((text if isinstance(text, str) else " ".join(text)).split())


class SourceLicences(NamedTuple):
    """What one source states: its *fields* and *classifiers*, each read
    alone, no placeholder among them."""

    fields: tuple[Item, ...] = ()
    classifiers: tuple[Item, ...] = ()

    @property
    def counting(self) -> tuple[Item, ...]:
        """The classifiers that count: beside a field that holds an SPDX
        license expression only one that states a variant it leaves open
        (PEP 639 has the expression replace the classifiers)."""
        reads = [one.read for one in self.fields if one.is_expression]
        if not reads:
            return self.classifiers
        return tuple(o for o in self.classifiers if adds_variant(o.read, reads))


def _as_noticed(statement: LicenseStatement) -> LicenseStatement:
    """*statement*, a notice of one licence as that licence."""
    if statement.outcome != NOTICE or len(statement.candidates) != 1:
        return statement
    return replace(statement, expression=statement.candidates[0])


def _item(
    licence: StatedLicence, whole: StatedLicence, settled: SourceRef | None = None
) -> Item | None:
    read = statement_of(licence, beside_stated=licence.source != settled)
    if read is None or is_weak_licence((read.written or "").strip()):
        return None
    return Item(licence, _as_noticed(read), whole)


def source_licences(
    stated: Iterable[StatedLicence], settled: SourceRef | None = None
) -> SourceLicences:
    """*stated*, the licence fields and the classifiers of one source. The
    one from *settled* is the licence the reader chose, already read once: a
    missing database is said of it in the same words, and so not again."""
    fields: list[Item | None] = []
    classifiers: list[Item | None] = []
    for one in stated:
        if isinstance(one.text, str):
            fields.append(_item(one, one, settled))
        else:
            each = (one._replace(text=(text,)) for text in one.text)
            classifiers += [_item(alone, one) for alone in each]
    return SourceLicences(tuple(filter(None, fields)), tuple(filter(None, classifiers)))


def same_place(first: SourceRef, second: SourceRef) -> bool:
    """Whether two are keys of one record, or of one file and, in a
    ``pyproject.toml``, of ``[tool.poetry]`` both or neither."""
    places = [
        (one.label, one.container, str(one.location).startswith("tool.poetry."))
        for one in (first, second)
    ]
    return places[0] == places[1]


def each_statement(licence: StatedLicence) -> list[LicenseStatement]:
    """What *licence* states: each classifier of several is one statement."""
    held = source_licences([licence])
    return [one.read for one in (*held.fields, *held.classifiers)]


def _beside(
    one: Item, part: LicenseStatement, other: LicenseStatement
) -> LicenseStatement:
    """*part*, a term of *one*, as it reads beside *other*."""
    return as_classified(part, other) if one.classified else part


class _Term(NamedTuple):
    """One licence that a statement names, *part* of what *item* says."""

    item: Item
    part: LicenseStatement
    is_family: bool

    @property
    def is_told(self) -> bool:
        """Whether it names a licence, a family or ``Proprietary``: of any
        other text nothing can be told."""
        part = self.part
        return part.expression is not None or self.is_family or states_proprietary(part)

    @property
    def exact(self) -> tuple[str, frozenset[str]] | None:
        """What two terms of one licence share; ``None`` for no licence."""
        if self.part.expression is None:
            return None
        return self.part.expression, frozenset(self.part.open_ids)


def _terms_of(items: Iterable[Item]) -> list[_Term]:
    """The licences *items* name, each once."""
    held: dict[tuple[object, ...], _Term] = {}
    for one in items:
        for part in each_term(one.read):
            term = _Term(one, part, statement_family(part) is not None)
            named = part.expression or one.words
            held.setdefault((term.exact, named, one.classified), term)
    return list(held.values())


def _is_held(one: _Term, others: Iterable[_Term], *, certain: bool) -> bool:
    """Whether one of *others* names the licence *one* does, but for a
    variant or a family's member that only one of the two states; none when
    another of them states another variant of it. Unless *certain*, a licence
    LicenseID cannot tell of is taken to be of a family."""
    kinds = []
    told = [other for other in others if one.is_told and other.is_told]
    for other in told:
        found = relate(
            _beside(other.item, other.part, one.part),
            _beside(one.item, one.part, other.part),
        )
        if found.kind == SAME:
            return True
        if found.kind == DIFFERS and found.levels == (VARIANT,):
            kinds.append(DIFFERS)
        elif found.kind == SILENT or (
            found.kind == UNKNOWN and one.is_family != other.is_family and not certain
        ):
            kinds.append(SILENT)
    return SILENT in kinds and DIFFERS not in kinds


def unnamed_of(
    items: Iterable[Item],
    others: Iterable[Item],
    *,
    certain: bool = False,
) -> list[Item]:
    """Those of *items* that name a licence none of *others* does, or, when
    *certain*, of which that cannot be told."""
    held = _terms_of(others)
    exact = {term.exact for term in held} - {None}
    return [
        one
        for one in items
        if not all(
            term.exact in exact or _is_held(term, held, certain=certain)
            for term in _terms_of([one])
        )
    ]


#: An exception at the end of a licence: ``WITH``, or in a deprecated id.
_EXCEPTION_RE: Final = re.compile(r" WITH .*$|-with-.*-exception$")


def _names_none_of(term: _Term, others: Iterable[_Term]) -> bool:
    """Whether the licence of *term* is certainly none of *others*, its own
    exception left out: LicenseID tells that each is another."""
    plain = _EXCEPTION_RE.sub("", term.part.expression or "")
    part = read_statement(plain, StatementSource("license")) or term.part
    return all(
        relate(part, _beside(other.item, other.part, part)).kind == DIFFERS
        for other in others
    )


def certainly_unnamed(items: Iterable[Item], field: Item) -> bool:
    """Whether *field*, an SPDX license expression, certainly names the
    licence of none of *items*, classifiers. Not when it names one with an
    exception (``GPL-2.0-or-later WITH Classpath-exception-2.0``), nor when it
    cannot be told (``LicenseRef-Acme`` beside ``BSD License``)."""
    others = _terms_of(items)
    return all(_names_none_of(term, others) for term in _terms_of([field]))


def _operands(broken: Item) -> list[Item | None]:
    """What *broken*, an expression LicenseID cannot read, joins, each read
    alone: ``None`` for a placeholder (``UNKNOWN``)."""
    texts = operands_of(broken.read.written or "")
    each = (broken.licence._replace(text=text) for text in texts)
    return [_item(one, one) for one in each]


def _is_told(item: Item) -> bool:
    """Whether *item* names a licence or a family that is read."""
    return any(term.is_told for term in _terms_of([item]))


def unnamed_by_broken(items: Iterable[Item], broken: Item) -> list[Item]:
    """Those of *items* that name a licence *broken*, an expression LicenseID
    cannot read, does not: none of its operands is read as that licence, nor
    do the words of one that is not read name it."""
    operands = [one for one in _operands(broken) if one is not None]
    read = [one for one in operands if _is_told(one)]
    words = [one.read.written or "" for one in operands if one not in read]
    return [
        one
        for one in unnamed_of(items, read)
        if not any(names_licence_of(text, one.read) for text in words)
    ]


def adds_variant(one: LicenseStatement, statements: Iterable[LicenseStatement]) -> bool:
    """Whether the classifier *one* says more of a licence one of
    *statements* names: a variant it leaves open, a member of a family."""
    terms = (term for held in statements for term in each_term(held))
    found = (relate(term, as_classified(one, term)) for term in terms)
    return any((r.kind, r.specific) == (SILENT, RIGHT) for r in found)


def _operand_apart(operand: Item | None, others: Sequence[Item]) -> bool:
    """Whether *operand*, one licence of a broken expression, is one that
    none of *others* names, or a placeholder. The words of a name that is not
    read are compared, on either side."""
    if operand is None:
        return True
    text, told = operand.read.written or "", _is_told(operand)
    if told and not unnamed_of([operand], others):
        return False
    reads = [one.read for one in others if not (told and _is_told(one))]
    named = any(names_licence_of(text, read) for read in reads)
    return not named or (not told and tells_another_licence(operand.read, reads))


def _broken_apart(broken: Item, others: Sequence[Item]) -> bool:
    """Whether *broken*, an expression LicenseID cannot read, names a licence
    that none of *others* does, or one that is missing or not known. Two
    that cannot be read are compared by their words, in any case and with no
    bracket round the whole."""
    if any(one.is_broken for one in others):
        return all(
            plain_words(broken.words) != plain_words(one.words) for one in others
        )
    return any(_operand_apart(one, others) for one in _operands(broken))


def _fields_differ(first: Item, second: Item) -> bool:
    """Whether two licence fields that name licences name two: another
    licence, more of them, or the same joined another way."""
    if first.words == second.words:
        return False
    if first.is_broken or second.is_broken:
        broken, other = (first, second) if first.is_broken else (second, first)
        return _broken_apart(broken, [other])
    found = relate(first.read, second.read)
    if found.kind in (SAME, SILENT):
        return found.term is not None
    if statement_family(first.read) is None and statement_family(second.read) is None:
        return True
    return bool(unnamed_of([first], [second])) and bool(unnamed_of([second], [first]))


def _sets_differ(ours: Sequence[Item], theirs: Sequence[Item]) -> bool:
    """Whether each of *ours* and *theirs* names a licence the others do
    not."""
    broken = [(a, b) for a, b in product(ours, theirs) if a.is_broken or b.is_broken]
    if broken:
        return any(
            _broken_apart(one, theirs) if one.is_broken else _broken_apart(other, ours)
            for one, other in broken
        )
    return bool(unnamed_of(ours, theirs)) and bool(unnamed_of(theirs, ours))


def _tells_apart(silent: Item, others: Iterable[Item]) -> bool:
    """Whether the words of *silent*, which names no licence, tell of one
    (``GPL``) that *others* do not name."""
    held = [p for o in others for p in (_operands(o) if o.is_broken else [o])]
    return names_another_licence(silent.read, [one.read for one in held if one])


def _two_fields_differ(first: Item, second: Item) -> bool:
    """Whether two licence fields of a source differ. A value that names no
    licence (``Dual``) gives way to one that does; two such differ by their
    text."""
    if first.names and second.names:
        return _fields_differ(first, second)
    if first.names or second.names:
        silent, other = (second, first) if first.names else (first, second)
        return _tells_apart(silent, [other])
    return first.words != second.words


def differing_within(source: SourceLicences) -> bool:
    """Whether two statements of *source* differ: two fields, or the fields
    and the classifiers, each naming a licence that the other does not. An
    SPDX license expression stands against any classifier
    (:attr:`SourceLicences.counting`)."""
    if any(_two_fields_differ(*pair) for pair in combinations(source.fields, 2)):
        return True
    listed = [one for one in source.counting if one.names]
    naming = [one for one in source.fields if one.names]
    if not listed:
        return False
    if naming:
        return _sets_differ(naming, listed)
    return any(_tells_apart(one, listed) for one in source.fields)
