# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the source of a project's settled licence says of it: one licence, or
several each on its own. A list of another source stands only when no
statement names a licence (:func:`other_list`).

A licence field that names a licence speaks. When
the classifiers beside it name more, a field of free text (``License``) gives each,
none concluded; an SPDX license expression (PEP 639) stands alone, and the
classifiers left out are named in its provenance. With no such field, the
classifiers speak. What names no licence gives way.

See also: :mod:`pitloom.extract._license_root` (what is made of them) and
:mod:`pitloom.extract._license_root_conflict` (sources that differ).
"""

from __future__ import annotations

import logging
from collections.abc import Container, Sequence
from dataclasses import replace
from typing import Any, Final, NamedTuple

from pitloom.core.claim import SourceRef
from pitloom.core.claim.entry import edited_entry
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import provenance_segment
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_compare import (
    Item,
    SourceLicences,
    adds_variant,
    certainly_unnamed,
    differing_within,
    same_place,
    source_licences,
    unnamed_by_broken,
    unnamed_of,
)
from pitloom.extract._license_reading import is_classifier_list, licence_text
from pitloom.extract._license_relation import statement_family
from pitloom.extract._license_root_read import (
    RootLicence,
    RootRead,
    read_alone,
    subject_of,
)
from pitloom.extract._license_words import joins_licences
from pitloom.messages import emit
from pitloom.messages.licence_conflicts import (
    CONFLICT_DIFFERS_LINE,
    CONFLICT_LINE,
    LICENSE_CONFLICT,
    PACKAGE_CONFLICT_DIFFERS_LINE,
    PACKAGE_CONFLICT_LINE,
)
from pitloom.messages.licences import (
    AMBIGUOUS_FIELD_LINE,
    AMBIGUOUS_LINE,
    AMBIGUOUS_PASSED_LINE,
    LICENSE_AMBIGUOUS,
)

__all__ = [
    "Standing",
    "noted",
    "other_list",
    "own_standing",
    "say_passed_lists",
    "without_replaced",
]

log: Final = logging.getLogger(__name__)


class Standing(NamedTuple):
    """The statements that stand for the licence of a project's metadata:
    *one*, or *listed*, several each on its own; *left_out*, the names of the
    classifiers that *one*, an SPDX license expression, replaces though it
    does not name their licence; *vague*, the classifiers that name none
    beside a field that does."""

    one: RootRead | None = None
    listed: tuple[RootRead, ...] = ()
    left_out: tuple[str, ...] = ()
    vague: tuple[RootRead, ...] = ()


def _read(item: Item, main: RootRead) -> RootRead:
    """*item* read alone, *main* when it is the settled licence. A classifier
    of the settled list has the entry of the list."""
    settled = item.whole.source == main.source
    if settled and item.licence == item.whole:
        return main
    # an item was read once already, so it says something
    read = read_alone(item.licence, beside_stated=True) or main
    if not settled:
        return read
    return replace(read, licence=RootLicence(read.licence.value, main.licence.entry))


def _names_of(items: Sequence[Item]) -> tuple[str, ...]:
    """The licence names of the classifiers *items*, as written."""
    return tuple(dict.fromkeys((one.read.written or "").strip() for one in items))


def _troves(items: Sequence[Item]) -> tuple[str, ...]:
    """The classifiers *items* whole, for a message, in one order."""
    return tuple(sorted({" ".join(one.licence.text).strip() for one in items}))


def noted(licence: RootLicence, left_out: Sequence[str]) -> RootLicence:
    """*licence* with the names of the classifiers *left_out* for it in its
    entry (``Note``), after the note its claim has."""
    note = f"classifiers left out: {', '.join(left_out)}"
    entry = edited_entry(
        licence.entry,
        lambda claim: replace(claim, note=", ".join(filter(None, (claim.note, note)))),
        lambda text: provenance_segment(text, "Note", note),
    )
    return licence._replace(entry=entry)


def _say_left_out(
    read: RootRead, left_out: Sequence[Item], project: str, *, differ: bool
) -> None:
    """One ``WARNING:`` (``license-conflict``) that the classifiers *left_out*
    of *project* gave way to the expression *read*, which does not name their
    licence, certainly when they *differ*; the line says no more than that."""
    if read.package is None:
        line = CONFLICT_DIFFERS_LINE if differ else CONFLICT_LINE
    else:
        line = PACKAGE_CONFLICT_DIFFERS_LINE if differ else PACKAGE_CONFLICT_LINE
    values: dict[str, Any] = {}
    if differ:
        values = {"expression": read.licence.value, "classifiers": _troves(left_out)}
    emit(
        log,
        LICENSE_CONFLICT,
        logging.WARNING,
        line=line,
        once=f"license-conflict|{project}|{read.licence.value}|{_names_of(left_out)}",
        **values,
        **subject_of(read),
    )


def _beside_field(
    fields: Sequence[Item], listed: Sequence[Item], main: RootRead, project: str
) -> Standing:
    """What *fields*, the licence fields of *project* that name one, declare
    beside the classifiers *listed*: that licence, then each classifier that
    names another or says more, when the field is no expression field."""
    # a licence before its family; an expression decides for a free text
    field = min(
        fields,
        key=lambda one: (
            statement_family(one.read) is not None,
            one.is_broken,
            not one.is_expression,
        ),
    )
    read = _read(field, main)
    replaces = field.is_expression
    if field.is_broken:
        more = unnamed_by_broken(listed, field)
    else:
        more = unnamed_of(listed, [field], certain=replaces)
    # an expression replaces what it cannot be told to name, and says so
    if not more and field.read.expression is not None:
        more, replaces = unnamed_of(listed, [field], certain=True), True
    if not more:
        return Standing(read)
    if replaces:
        _say_left_out(read, more, project, differ=certainly_unnamed(more, field))
        return Standing(read, left_out=_names_of(more))
    apart = more if field.is_broken else unnamed_of(listed, [field], certain=True)
    kept = [o for o in listed if o in apart or adds_variant(o.read, [field.read])]
    names = _troves(listed)
    emit(
        log,
        LICENSE_AMBIGUOUS,
        logging.WARNING,
        line=AMBIGUOUS_FIELD_LINE,
        once="license-classifiers:" + "\x00".join((read.licence.value, *names)),
        classifiers=names,
        expression=read.licence.value,
    )
    return Standing(None, (read, *(_read(one, main) for one in kept)))


def _listed(source: SourceLicences, main: RootRead) -> tuple[RootRead, ...]:
    """The licences of the classifiers of *source*, which has no field that
    names one: each on its own, said once per list, a ``WARNING:``
    (``license-ambiguous``), but for names of one licence, which are that
    licence, and for a field that says how all of them combine (``BSD or
    Apache License``)."""
    items = source.classifiers
    reads = tuple(_read(one, main) for one in items)
    said = [r.statement for r in reads]
    joining = (one for one in source.fields if joins_licences(one.read, said))
    if (whole := next(joining, None)) is not None:
        return (_read(whole, main),)
    one_licence = {r.statement.expression for r in reads}
    if len(reads) == 1 or (len(one_licence) == 1 and None not in one_licence):
        return reads[:1]
    names = _troves(items)
    emit(
        log,
        LICENSE_AMBIGUOUS,
        logging.WARNING,
        line=AMBIGUOUS_LINE,
        once="license-classifiers:" + "\x00".join(names),
        classifiers=names,
    )
    return reads


def _of_one_source(
    source: SourceLicences, main: RootRead, project: str
) -> Standing | None:
    """What one *source* of *project* says of its licence alone, when it has
    several classifiers, or one that an expression replaces; ``None`` when
    the statement read from it is all it says, or its field conflicts with
    its classifiers."""
    naming = [one for one in source.fields if one.names]
    several = len(source.classifiers) > 1
    if not source.classifiers or not (naming or several):
        return None
    # a list that a reader took before a field (beside a placeholder) stands
    whole = [one.whole.source for one in source.classifiers]
    listed = several and main.source in whole
    if differing_within(source) and not listed:
        return None
    if not naming or listed:
        reads = _listed(source, main)
        return Standing(*reads) if len(reads) == 1 else Standing(None, reads)
    named = [one for one in source.classifiers if one.names]
    vague = tuple(_read(o, main) for o in source.classifiers if not o.names)
    return _beside_field(naming, named, main, project)._replace(vague=vague)


def _statements_at(
    source: SourceRef | None, metadata: ProjectMetadata
) -> list[StatedLicence]:
    """What the *metadata* carries of the file or record of *source*."""
    if source is None:
        return []
    return [s for s in metadata.stated_licences if same_place(s.source, source)]


def own_standing(main: RootRead, metadata: ProjectMetadata) -> Standing | None:
    """What the source of *main*, the settled licence of the project's
    *metadata*, says of it alone (:func:`_of_one_source`)."""
    own = source_licences(_statements_at(main.source, metadata), main.source)
    return _of_one_source(own, main, metadata.name)


def other_list(main: RootRead, metadata: ProjectMetadata) -> Standing | None:
    """The classifiers that stand for *main*, the settled licence of the
    project's *metadata*, which names none (``Dual``): those of the first
    source that lists several."""
    lists = (s.source for s in metadata.stated_licences if is_classifier_list(s))
    held = _statements_at(next(lists, None), metadata)
    return _of_one_source(source_licences(held), main, metadata.name)


def without_replaced(main: RootRead, metadata: ProjectMetadata) -> ProjectMetadata:
    """*metadata* without the classifiers that an SPDX license expression of
    the source of *main*, its settled licence, replaces (PEP 639), but for a
    variant that it leaves open."""
    own = _statements_at(main.source, metadata)
    kept = source_licences(own, main.source).counting
    texts = [text for one in kept for text in one.licence.text]
    stated = (
        s._replace(text=tuple(t for t in s.text if t in texts))
        if s in own and not isinstance(s.text, str)
        else s
        for s in metadata.stated_licences
    )
    return replace(metadata, stated_licences=tuple(s for s in stated if s.text))


def say_passed_lists(
    main: RootRead | None,
    metadata: ProjectMetadata,
    declared: Sequence[RootRead],
    recorded: Container[str],
) -> list[StatedLicence]:
    """One ``INFO:`` (``license-ambiguous``) for each list of classifiers of
    the project's *metadata* that is neither *declared* nor in a conflict
    (*recorded*), and names a licence that no statement in either does. The one
    beside a licence field of *main*, the settled licence, was compared with
    it; ``None`` when it was not. Returns those lists; no line when no
    licence is *declared*, which none gave way to."""
    passed: list[StatedLicence] = []
    sources = {one.source for one in declared}
    own = _statements_at(None if main is None else main.source, metadata)
    if any(isinstance(one.text, str) and one.source in sources for one in own):
        sources |= {one.source for one in own}
    for carried in metadata.stated_licences:
        known = (licence_text(carried) or "") in recorded
        if known or carried.source in sources or not is_classifier_list(carried):
            continue
        rest = source_licences(
            one
            for one in metadata.stated_licences
            if one.source in sources or (licence_text(one) or "") in recorded
        )
        items = source_licences([carried]).classifiers
        if unnamed_of(items, [*rest.fields, *rest.classifiers], certain=True):
            passed.append(carried)
            if not declared:
                continue  # a library caller took the licence out
            emit(
                log,
                LICENSE_AMBIGUOUS,
                logging.INFO,
                line=AMBIGUOUS_PASSED_LINE,
                once="\x00".join(("license-passed", metadata.name, *_troves(items))),
                classifiers=_troves(items),
                expression=", ".join(one.licence.value for one in declared),
            )
    return passed
