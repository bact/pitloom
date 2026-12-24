# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which statements of a project's metadata stand for its licence, once they
are compared: one licence, or several each on its own.

A licence field that names a licence speaks, whichever source holds it. When
the classifiers name more, a field of free text (``License``) gives each,
none concluded; an SPDX license expression (PEP 639) stands alone, and the
classifiers left out are named in its provenance. With no such field, the
classifiers speak. What names no licence gives way.

See also: :mod:`pitloom.extract._license_root` (what is made of them) and
:mod:`pitloom.extract._license_root_conflict` (sources that differ).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import replace
from typing import Final, NamedTuple

from pitloom.core.claim.entry import ClaimEntry, LegacyEntry
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import provenance_segment
from pitloom.extract._license_compare import (
    Item,
    Pair,
    SourceLicences,
    adds_variant,
    differing_within,
    unnamed_by_broken,
    unnamed_of,
)
from pitloom.extract._license_reading import licence_text
from pitloom.extract._license_relation import statement_family
from pitloom.extract._license_root_conflict import metadata_sources
from pitloom.extract._license_root_read import (
    RootLicence,
    RootRead,
    read_alone,
    subject_of,
)
from pitloom.extract._license_words import joins_licences
from pitloom.messages import emit
from pitloom.messages.licences import (
    AMBIGUOUS_FIELD_LINE,
    AMBIGUOUS_LINE,
    LICENSE_AMBIGUOUS,
    LICENSE_CONFLICT,
    PACKAGE_CONFLICT_LINE,
)
from pitloom.messages.licences import CONFLICT_LINE as LICENSE_CONFLICT_LINE

__all__ = ["Standing", "noted", "standing_licences"]

log: Final = logging.getLogger(__name__)


class Standing(NamedTuple):
    """The statements that stand for the licence of a project's metadata:
    *one*, or *listed*, several each on its own; *others*, those that do
    not; *left_out*, the classifiers that *one*, an SPDX license expression,
    replaces though it does not name their licence."""

    one: RootRead | None = None
    listed: tuple[RootRead, ...] = ()
    others: tuple[RootRead, ...] = ()
    left_out: tuple[RootRead, ...] = ()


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


def _kept_source(
    sources: Sequence[SourceLicences], main: RootRead, kept: str
) -> SourceLicences:
    """The one of *sources* whose statement a conflict *kept*, by its value;
    the first, that of *main*, when none is told."""
    if kept == main.licence.value:
        return sources[0]
    texts = (
        (source, (licence_text(item.whole) or "").strip())
        for source in sources
        for item in (*source.fields, *source.classifiers)
    )
    return next((source for source, text in texts if text == kept), sources[0])


def _names_of(items: Sequence[Item]) -> tuple[str, ...]:
    """The licence names of the classifiers *items*, as written."""
    return tuple(dict.fromkeys((one.read.written or "").strip() for one in items))


def _troves(items: Sequence[Item]) -> tuple[str, ...]:
    """The classifiers *items* whole, for a message, in one order."""
    return tuple(sorted({" ".join(one.licence.text).strip() for one in items}))


def noted(licence: RootLicence, left_out: Sequence[RootRead]) -> RootLicence:
    """*licence* with the names of the classifiers *left_out* for it in its
    entry (``Note``)."""
    names = dict.fromkeys((one.statement.written or "").strip() for one in left_out)
    note, entry = f"classifiers left out: {', '.join(names)}", licence.entry
    if isinstance(entry, ClaimEntry):
        noted_claims = (replace(claim, note=note) for claim in entry.claims)
        return RootLicence(licence.value, claims_entry(*noted_claims))
    text = provenance_segment(entry, "Note", note)
    if isinstance(entry, LegacyEntry):
        text = LegacyEntry.of(text, replace(entry.claim, note=note))
    return RootLicence(licence.value, text)


def _say_left_out(read: RootRead, left_out: Sequence[Item], project: str) -> None:
    """One ``WARNING:`` (``license-conflict``) that the classifiers *left_out*
    of *project* gave way to the expression *read*."""
    emit(
        log,
        LICENSE_CONFLICT,
        logging.WARNING,
        line=LICENSE_CONFLICT_LINE if read.package is None else PACKAGE_CONFLICT_LINE,
        once=f"license-conflict|{project}|{read.licence.value}|{_names_of(left_out)}",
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
        _say_left_out(read, more, project)
        return Standing(read, left_out=tuple(_read(one, main) for one in more))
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


def _widest(sources: Sequence[SourceLicences]) -> list[Item]:
    """The classifiers of the one of *sources* that names every licence the
    others do, one that another source says more of (its variant) as that
    source has it. A name of no licence (``Other/Proprietary License``) gives
    way to a licence, unless every source lists it."""
    sources = [source for source in sources if source.classifiers]
    every = [one for source in sources for one in source.classifiers]
    named = [one for one in every if one.names]
    widest = min(
        sources,
        key=lambda s: (
            len(unnamed_of(named, s.classifiers)),
            -len(s.naming),
            -len(s.classifiers),
        ),
    )
    texts = [{o.licence.text for o in source.classifiers} for source in sources]
    shared = set.intersection(*texts) if named else {o.licence.text for o in every}
    found = [o for o in widest.classifiers if o.names or o.licence.text in shared]
    for source in sources:
        for one in source.classifiers:
            if one.names and one.licence.text not in [o.licence.text for o in found]:
                found = [
                    one if adds_variant(one.read, [held.read]) else held
                    for held in found
                ]
    return found


def _listed(sources: Sequence[SourceLicences], main: RootRead) -> tuple[RootRead, ...]:
    """The licences of the classifiers of *sources*, which have no field that
    names one: each on its own, said once per list, a ``WARNING:``
    (``license-ambiguous``), but for names of one licence, which are that
    licence, and for a field that says how all of them combine (``BSD or
    Apache License``)."""
    items = _widest(sources)
    reads = tuple(_read(one, main) for one in items)
    fields = [one for source in sources for one in source.fields]
    said = [r.statement for r in reads]
    joining = (one for one in fields if joins_licences(one.read, said))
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


def _standing_in(
    scope: Sequence[SourceLicences],
    main: RootRead,
    metadata: ProjectMetadata,
    inner: Pair | None,
) -> Standing:
    """The statements of *scope*, sources that agree, that stand for the
    licence; of one source that differs in itself, *inner*, its field."""
    fields = [one for source in scope for one in source.fields]
    listed = [one for source in scope for one in source.classifiers]
    if inner is not None:
        field = next(one for one in fields if one.whole == inner[0])
        return Standing(_read(field, main))
    named = [one for one in listed if one.names]
    naming = [one for one in fields if one.names]
    if naming:
        return _beside_field(naming, named, main, metadata.name)
    if named or not fields:
        return Standing(None, _listed(scope, main))
    return Standing(_read(fields[0], main))


def standing_licences(
    main: RootRead, metadata: ProjectMetadata, kept: str | None
) -> Standing:
    """The statements that stand for the licence of the project's
    *metadata* (*main*, its settled one): of the source a conflict *kept*,
    the value of its first side; of all when they agree (``None``)."""
    if main.source is None:
        return Standing(main)
    sources = metadata_sources(main, metadata)
    items = [one for s in sources for one in (*s.fields, *s.classifiers)]
    if not items:
        return Standing(main)
    scope = sources if kept is None else [_kept_source(sources, main, kept)]
    inner = None if kept is None else differing_within(scope[0])
    if inner is not None and kept == main.licence.value:
        held = Standing(main)
    else:
        held = _standing_in(scope, main, metadata, inner)
    reads = held.listed if held.one is None else (held.one,)
    chosen = {(r.source, r.text) for r in reads}
    # a list of a conflict is named whole by its record
    rest = (
        _read(one, main)
        for one in items
        if kept is None or len(one.whole.text) == 1 or not one.classified
    )
    others = tuple(r for r in rest if (r.source, r.text) not in chosen)
    if len(reads) == 1:
        return Standing(reads[0], (), others, held.left_out)
    return Standing(None, reads, others)
