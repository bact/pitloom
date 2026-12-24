# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether the sources of one project's or package's licence state two
licences: a manifest, an sdist's ``PKG-INFO``, an installed copy, each with
its licence fields and its ``License ::`` classifiers.

A source is compared whole, by the set of licences it names, so the answer is
the same whichever comes first and wherever the field is.

See also: :mod:`pitloom.extract._license_relation` (how two expressions
relate), :mod:`pitloom.extract._license_root_conflict` (what is said of two
that differ) and :mod:`pitloom.extract._license_root_list` (what is declared
of those that agree).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import replace
from itertools import accumulate, combinations, product
from typing import Final, NamedTuple

from pitloom.core.claim import SourceRef
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_classify import is_broken_expression, is_weak_licence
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
from pitloom.extract._license_words import (
    names_another_licence,
    names_licence_of,
    operands_of,
    same_name,
    tells_another_licence,
)

__all__ = [
    "Item",
    "Pair",
    "SourceLicences",
    "adds_variant",
    "as_classified",
    "differing",
    "differing_within",
    "each_item",
    "each_statement",
    "source_licences",
    "unheld",
    "unnamed_by_broken",
    "unnamed_of",
]

_LGPL_21: Final = "LGPL-2.1"

#: Two statements that differ.
Pair = tuple[StatedLicence, StatedLicence]
_WORD_OR_BRACKET: Final = re.compile(r"[()]|[^\s()]+")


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
    def naming(self) -> list[Item]:
        """What speaks for the source: the fields that name a licence, with
        the classifiers that do."""
        return [one for one in (*self.fields, *self.classifiers) if one.names]

    def beside(self, *others: SourceLicences) -> SourceLicences:
        """It as it counts beside *others*: a classifier beside an SPDX
        license expression of any of them only for a variant that expression
        leaves open (PEP 639 has the expression replace the classifiers)."""
        fields = [f for one in (self, *others) for f in one.fields]
        reads = [one.read for one in fields if one.is_expression]
        if not reads:
            return self
        kept = (o for o in self.classifiers if adds_variant(o.read, reads))
        return SourceLicences(self.fields, tuple(kept))

    @property
    def lead(self) -> Item | None:
        """The statement that stands for the source: the first that names a
        licence, else its first field, else its first classifier."""
        held = [*self.naming, *self.fields, *self.classifiers]
        return held[0] if held else None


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


def each_item(licence: StatedLicence) -> list[Item]:
    """What *licence* states: each classifier of several is one statement."""
    held = source_licences([licence])
    return [*held.fields, *held.classifiers]


def each_statement(licence: StatedLicence) -> list[LicenseStatement]:
    """:func:`each_item`, as read."""
    return [one.read for one in each_item(licence)]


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
    items: Iterable[Item], others: Iterable[Item], *, certain: bool = False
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


def _operands(broken: Item) -> list[Item | None]:
    """What *broken*, an expression LicenseID cannot read, joins, each read
    alone: ``None`` where a licence is missing or a placeholder."""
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
    none of *others* names, or is missing. The words of a name that is not
    read are compared, on either side."""
    if operand is None:
        return True
    text, told = operand.read.written or "", _is_told(operand)
    if told and not unnamed_of([operand], others):
        return False
    reads = [one.read for one in others if not (told and _is_told(one))]
    named = any(names_licence_of(text, read) for read in reads)
    return not named or (not told and tells_another_licence(operand.read, reads))


def _plain_words(one: Item) -> list[str]:
    """The words and brackets of *one* in lower case, with no bracket round
    the whole."""
    words = _WORD_OR_BRACKET.findall(" ".join(one.words).casefold())
    while words[:1] == ["("] and words[-1] == ")":
        depths = accumulate({"(": 1, ")": -1}.get(word, 0) for word in words[:-1])
        if 0 in depths:
            break
        words = words[1:-1]
    return words


def _broken_apart(broken: Item, others: Sequence[Item]) -> bool:
    """Whether *broken*, an expression LicenseID cannot read, names a licence
    that none of *others* does, or one that is missing or not known. Two
    that cannot be read are compared by their words, in any case and with no
    bracket round the whole."""
    if any(one.is_broken for one in others):
        return all(_plain_words(broken) != _plain_words(one) for one in others)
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


def _sets_differ(ours: Sequence[Item], theirs: Sequence[Item]) -> Pair | None:
    """The first of *ours* and of *theirs* that names a licence the others
    do not; ``None`` when either names all that the other does."""
    broken = [(a, b) for a, b in product(ours, theirs) if a.is_broken or b.is_broken]
    for one, other in broken:
        alone, facing = (one, theirs) if one.is_broken else (other, ours)
        if _broken_apart(alone, facing):
            return one.whole, other.whole
    if broken:
        return None
    first = unnamed_of(ours, theirs)
    second = unnamed_of(theirs, ours)
    return (first[0].whole, second[0].whole) if first and second else None


def _one_name(first: Item, second: Item) -> bool:
    """Whether two that name no licence are the same words, or one name."""
    texts = (" ".join(one.words) for one in (first, second))
    return first.words == second.words or same_name(*texts)


def _is_covered(one: Item, held: Sequence[Item]) -> bool:
    """Whether each licence *one* names is named by one of *held*, single
    licences and texts, in a more or a less precise form."""
    if any(_one_name(one, other) for other in held):
        return True
    if not one.names:
        reads = [other.read for other in held]
        return not names_another_licence(one.read, reads)
    if one.is_broken:
        return not any(_operand_apart(part, held) for part in _operands(one))
    texts = [o.read.written or "" for o in held if not _is_told(o)]
    apart = (one._replace(read=part) for part in each_term(one.read))
    return all(
        not unnamed_of([part], held)
        or any(names_licence_of(text, part.read) for text in texts)
        for part in apart
    )


def unheld(source: SourceLicences, held: Sequence[Item]) -> list[StatedLicence]:
    """The statements of *source* that name a licence none of *held* does:
    each field, and those of its classifiers as one."""
    single = [p for o in held for p in (_operands(o) if o.is_broken else [o])]
    parts = [one for one in single if one is not None]
    fields = [o.whole for o in source.fields if not _is_covered(o, parts)]
    rest = [o for o in source.classifiers if not _is_covered(o, parts)]
    if not rest:
        return fields
    names = tuple(text for one in rest for text in one.licence.text)
    return [*fields, rest[0].whole._replace(text=names)]


def _nameless_apart(silent: SourceLicences, other: SourceLicences) -> Item | None:
    """The field of *silent*, which names no licence, whose words tell of one
    (``GPL``) that *other* does not name."""
    held = [p for o in other.naming for p in (_operands(o) if o.is_broken else [o])]
    reads = [one.read for one in held if one is not None]
    told = (one for one in silent.fields if names_another_licence(one.read, reads))
    return next(told, None)


def differing(ours: SourceLicences, theirs: SourceLicences) -> Pair | None:
    """A statement of *ours* and one of *theirs*, two sources, that differ;
    ``None`` when the two agree. They differ when two of their fields do, or
    when each names a licence that the other does not. A value that names no
    licence (``Dual``) gives way to one that does; two such fields, or the
    classifiers of two sources with no other, differ by their text. An SPDX
    license expression stands against any classifier
    (:meth:`SourceLicences.beside`)."""
    ours, theirs = ours.beside(theirs), theirs.beside(ours)
    if ours.naming and theirs.naming:
        fields = (
            (one, other)
            for one, other in product(ours.naming, theirs.naming)
            if not (one.classified or other.classified)
        )
        for one, other in fields:
            if _fields_differ(one, other):
                return one.whole, other.whole
        return _sets_differ(ours.naming, theirs.naming)
    return _nameless_differ(ours, theirs)


def _nameless_differ(ours: SourceLicences, theirs: SourceLicences) -> Pair | None:
    """:func:`differing` for two sources of which one names no licence."""
    first, second = ours.lead, theirs.lead
    if first is None or second is None:
        return None
    if ours.naming or theirs.naming:
        told = _nameless_apart(*((theirs, ours) if ours.naming else (ours, theirs)))
        if told is None:
            return None
        return (first.whole, told.whole) if ours.naming else (told.whole, second.whole)
    apart = first.classified == second.classified and not _one_name(first, second)
    return (first.whole, second.whole) if apart else None


def both_told_apart(ours: SourceLicences, theirs: SourceLicences) -> bool:
    """Whether the words of two sources that name no SPDX licence each tell
    of one that the other's do not (``BSD`` and ``GPL``)."""
    first, second = ours.lead, theirs.lead
    if first is None or second is None:
        return False
    return names_another_licence(first.read, [second.read]) and names_another_licence(
        second.read, [first.read]
    )


def differing_within(source: SourceLicences) -> Pair | None:
    """Two statements of *source* that differ, the first of a field; ``None``
    when they agree: two fields, else a field and the classifiers."""
    for one, other in combinations(source.fields, 2):
        found = differing(SourceLicences((one,)), SourceLicences((other,)))
        if found is not None:
            return found
    if not source.fields:
        return None
    fields = source._replace(classifiers=())
    listed = SourceLicences((), source.classifiers)
    return differing(fields, listed) if listed.naming else None
