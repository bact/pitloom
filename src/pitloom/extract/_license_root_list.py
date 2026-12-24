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
    SourceLicences,
    adds_variant,
    differing_within,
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
    not; *left_out*, the names of the classifiers that *one*, an SPDX
    license expression, replaces though it does not name their licence."""

    one: RootRead | None = None
    listed: tuple[RootRead, ...] = ()
    others: tuple[RootRead, ...] = ()
    left_out: tuple[str, ...] = ()


def _read(item: Item, main: RootRead) -> RootRead | None:
    """*item* read alone, *main* when it is the settled licence. A classifier
    of the settled list has the entry of the list."""
    if item.whole.source != main.source:
        return read_alone(item.licence, beside_stated=True)
    if item.licence == item.whole:
        return main
    read = read_alone(item.licence, beside_stated=True)
    if read is None:
        return None
    return replace(read, licence=RootLicence(read.licence.value, main.licence.entry))


def _kept_source(
    sources: Sequence[SourceLicences], main: RootRead, kept: str
) -> SourceLicences:
    """The one of *sources* whose statement a conflict *kept*, by its value;
    the first, that of *main*, when none is told."""
    if kept == main.licence.value:
        return sources[0]
    for source in sources:
        for item in (*source.fields, *source.classifiers):
            if (licence_text(item.whole) or "").strip() == kept:
                return source
    return sources[0]


def _names_of(items: Sequence[Item]) -> tuple[str, ...]:
    """The licence names of the classifiers *items*, as written."""
    return tuple(dict.fromkeys((one.read.written or "").strip() for one in items))


def _troves(items: Sequence[Item]) -> tuple[str, ...]:
    """The classifiers *items* whole, for a message, in one order."""
    return tuple(sorted({" ".join(one.licence.text).strip() for one in items}))


def noted(licence: RootLicence, left_out: Sequence[str]) -> RootLicence:
    """*licence* with the names of the classifiers *left_out* for it in its
    entry (``Note``)."""
    note, entry = f"classifiers left out: {', '.join(left_out)}", licence.entry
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
        key=lambda one: (statement_family(one.read) is not None, not one.is_expression),
    )
    read = _read(field, main)
    if read is None:
        return Standing()
    more = unnamed_of(listed, [field])
    joins = field.is_broken and joins_licences(field.read, [o.read for o in listed])
    if not more or joins:
        return Standing(read)
    if field.is_expression:
        _say_left_out(read, more, project)
        return Standing(read, left_out=_names_of(more))
    apart = unnamed_of(listed, [field], certain=True)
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
    return Standing(
        None, (read, *(r for one in kept if (r := _read(one, main)) is not None))
    )


def _widest(sources: Sequence[SourceLicences]) -> list[Item]:
    """The classifiers of the one of *sources* that names every licence the
    others do, one that another source says more of (its variant) as that
    source has it."""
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
    found = list(widest.classifiers)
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
    reads = tuple(r for one in items if (r := _read(one, main)) is not None)
    fields = [one for source in sources for one in source.fields]
    said = [r.statement for r in reads]
    joining = (one for one in fields if joins_licences(one.read, said))
    if (whole := next(joining, None)) is not None:
        found = _read(whole, main)
        return () if found is None else (found,)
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
    fields = [one for source in scope for one in source.fields if one.names]
    listed = [one for source in scope for one in source.classifiers]
    left_out: tuple[str, ...] = ()
    if inner is not None and kept == main.licence.value:
        reads: tuple[RootRead, ...] = (main,)
    elif inner is not None:
        # one source that differs in itself: its field, and not the other side
        field = next(one for one in scope[0].fields if one.whole == inner[0])
        reads = tuple(filter(None, (_read(field, main),)))
    elif fields:
        naming = [one for one in listed if one.names]
        held = _beside_field(fields, naming, main, metadata.name)
        left_out = held.left_out
        reads = held.listed if held.one is None else (held.one,)
    elif any(one.names for one in listed):
        reads = _listed(scope, main)
    elif any(source.fields for source in scope):
        lead = next(one for source in scope for one in source.fields)
        reads = tuple(filter(None, (_read(lead, main),)))
    else:
        reads = _listed(scope, main) if listed else (main,)
    chosen = {(r.source, r.text) for r in reads}
    # a list of a conflict is named whole by its record
    rest = (
        _read(one, main)
        for one in items
        if kept is None or len(one.whole.text) == 1 or not one.classified
    )
    others = tuple(
        r for r in rest if r is not None and (r.source, r.text) not in chosen
    )
    if len(reads) == 1:
        return Standing(reads[0], (), others, left_out)
    return Standing(None, reads, others)
