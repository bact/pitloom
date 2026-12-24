# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two statements of one project's metadata that differ: a ``License`` field
and a classifier, an sdist's ``PKG-INFO`` and its manifest.

See also: :mod:`pitloom.extract._license_compare` (whether two differ),
:mod:`pitloom.extract._license_root` (what is concluded beside
such a conflict), :mod:`pitloom.extract.project._field_agreement` (two
sources a reader compares).
"""

from __future__ import annotations

import logging
from collections.abc import Collection, Iterable, Sequence
from typing import Any

from pitloom.core.field_conflict import (
    ConflictSide,
    FieldConflict,
    source_order_conflict,
    with_conflict,
)
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_classify import is_broken_expression
from pitloom.extract._license_compare import (
    Item,
    SourceLicences,
    both_told_apart,
    differing,
    differing_within,
    each_item,
    source_licences,
    unheld,
)
from pitloom.extract._license_reading import licence_text
from pitloom.extract._license_relation import SAME, SILENT, each_term, relate
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootRead,
    is_project_file,
    read_alone,
    subject_of,
)
from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_words import (
    names_another_licence,
    names_licence_of,
    same_name,
)
from pitloom.messages import emit
from pitloom.messages.licences import (
    FILE_DIFFERS_LINE,
    LICENSE_FILE_CONFLICT,
    PACKAGE_FILE_DIFFERS_LINE,
)
from pitloom.messages.metadata import (
    METADATA_CONFLICT,
    PACKAGE_TWO_STATEMENTS_LINE,
    TWO_STATEMENTS_LINE,
)

__all__ = [
    "is_said",
    "kept_source",
    "metadata_conflicts",
    "metadata_sources",
    "say_file_conflict",
]

log = logging.getLogger(__name__)


def metadata_sources(main: RootRead, metadata: ProjectMetadata) -> list[SourceLicences]:
    """What each file or record of the project's *metadata* states of its
    licence, in the order carried, that of *main*, its settled licence,
    first."""
    stated = [s for s in metadata.stated_licences if not is_project_file(s)]
    settled = [s for s in stated if s.source == main.source]
    groups: dict[tuple[str, str | None], list[StatedLicence]] = {}
    for one in settled + stated:
        group = groups.setdefault((one.source.label, one.source.container), [])
        if one not in group:
            group.append(one)
    return [source_licences(group, main.source) for group in groups.values()]


def _those_that_differ(sources: Iterable[SourceLicences]) -> list[StatedLicence]:
    """The statements that another of the *sources* differs from, in order,
    the first of a pair before the second; none when all agree. A source
    that names no licence (``Dual``) gives way to one that does: two such are
    compared only when no source names one, or when the words of both tell of
    a licence (``BSD`` and ``GPL``)."""
    held = list(sources)
    named = any(source.naming for source in held)
    found: list[StatedLicence] = []
    for place, source in enumerate(held):
        pairs = [differing_within(source)]
        pairs += [
            differing(source, other)
            for other in held[place + 1 :]
            if source.naming
            or other.naming
            or not named
            or both_told_apart(source, other)
        ]
        found += [one for pair in pairs if pair is not None for one in pair]
    return list(dict.fromkeys(found))


def is_said(read: RootRead, recorded: Collection[str]) -> bool:
    """Whether the licence of *read* is one of those *recorded*, the values
    of a conflict, in a more or a less precise form."""
    if read.licence.value in recorded:
        return True
    source = StatementSource(DECLARED_KEY)
    each = (read_statement(value, source) for value in recorded)
    held = [one for one in each if one is not None]
    found = [relate(read.statement, one) for one in held]
    if any(one.kind in (SAME, SILENT) and one.term is None for one in found):
        return True
    if any(same_name(read.statement, one) for one in held):
        return True
    pairs = [(one, read.statement) for one in held]
    pairs += [(other, one) for one, other in pairs]
    return any(_is_name_of(text, one) for text, one in pairs)


def _is_name_of(text: LicenseStatement, licence: LicenseStatement) -> bool:
    """Whether *text*, read as no licence (``BSD``), names the one *licence*
    (``BSD-2-Clause``), and states no more."""
    written = text.written or ""
    if text.expression is not None or licence.expression is None:
        return False
    if len(each_term(licence)) > 1 or is_broken_expression(written):
        return False
    more = names_another_licence(text, [licence])
    return not more and names_licence_of(written, licence)


def kept_source(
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


def _left_unsaid(
    main: RootRead, sources: Sequence[SourceLicences], said: Sequence[str]
) -> list[StatedLicence]:
    """What the *sources* state of a licence that no value of a conflict,
    those *said*, names. All that the source of the first, the value kept,
    states is declared or said beside it, unless it differs in itself."""
    kept = kept_source(sources, main, said[0])
    whole = kept if differing_within(kept) is None else None
    held: list[Item] = []
    for source in sources:
        for item in (*source.fields, *source.classifiers):
            read = _read_of(item.whole, main)
            if source is whole or (read is not None and read.licence.value in said):
                held.append(item)
    found: list[StatedLicence] = []
    for source in sources:
        for one in unheld(source, held):
            found.append(one)
            held += each_item(one)
    return found


def _sides(
    main: RootRead, metadata: ProjectMetadata, recorded: Sequence[str]
) -> list[RootRead]:
    """The statement kept, then those dropped, one of each value (a build
    writes the manifest's into its own headers); of *main*, the settled
    licence, or the one a reader's conflict keeps, the first *recorded*.
    Every licence a source states is named by one of them or *recorded*."""
    sources = metadata_sources(main, metadata)
    found = _those_that_differ(sources)
    reads = [read for one in found if (read := _read_of(one, main)) is not None]
    if not reads and not recorded:
        return []
    kept = main if main in reads or not reads else reads[0]
    if recorded:
        kept = next((r for r in reads if r.licence.value == recorded[0]), main)
    said = [*recorded, kept.licence.value]
    # one that agrees with the source kept is dropped only where all do
    source = kept_source(sources, main, said[0])
    own = [one.whole for one in (*source.fields, *source.classifiers)]
    apart = [
        one
        for one in found
        if one in own or differing(source, source_licences([one])) is not None
    ]
    if recorded or any(one not in own for one in apart):
        reads = [read for one in apart if (read := _read_of(one, main)) is not None]
    dropped: dict[str, RootRead] = {}
    for read in reads:
        if not is_said(read, said):
            dropped.setdefault(read.licence.value, read)
    rest = _left_unsaid(main, sources, [*said, *dropped])
    more = [r for one in rest if (r := read_alone(one, beside_stated=True))]
    return [kept, *dropped.values(), *more]


def metadata_conflicts(
    main: RootRead, metadata: ProjectMetadata, recorded: Sequence[str] = ()
) -> tuple[FieldConflict, ...]:
    """The conflict of the statements of the project's *metadata* that
    differ (:func:`_those_that_differ`), the source of *main*, its settled
    licence, first, with one ``WARNING:`` (``metadata-conflict``): one
    record, or one for each it has no claim to join; empty when all agree.
    Beside a conflict of a reader, whose values are *recorded*, the one it
    keeps against those it does not hold. For a licence of a reader only: a
    library caller's has no source."""
    if main.source is None:
        return ()
    sides = _sides(main, metadata, recorded)
    if len(sides) < 2:
        return ()
    kept, *dropped = (ConflictSide(*read.licence) for read in sides)
    emit(
        log,
        METADATA_CONFLICT,
        logging.WARNING,
        line=TWO_STATEMENTS_LINE
        if main.package is None
        else PACKAGE_TWO_STATEMENTS_LINE,
        once=f"two-licences|{metadata.name}|{kept}|{dropped}",
        **subject_of(sides[0]),
        field=DECLARED_KEY,
        kept=kept.value,
        dropped=[side.value for side in dropped],
    )
    held: tuple[FieldConflict, ...] = ()
    for side in dropped:
        held = with_conflict(held, source_order_conflict(DECLARED_KEY, kept, side))
    return held


def say_file_conflict(stated: Sequence[RootRead], file: RootRead, project: str) -> None:
    """One ``WARNING:`` (``license-conflict/license-file``) for the *file* of
    *project* that differs from *stated*, what its metadata states: the line
    names the first source of these, and what that one states."""
    first = stated[0]
    line = FILE_DIFFERS_LINE
    subject: dict[str, Any] = {"file": file.shown, "source": first.shown}
    if first.package is not None:
        line = PACKAGE_FILE_DIFFERS_LINE
        subject = {"package": first.package, "path": file.shown}
    own = [r.licence.value for r in stated if r.shown == first.shown]
    names = ", ".join(dict.fromkeys(own))
    key = "|".join((project, names, file.shown, file.licence.value))
    emit(
        log,
        LICENSE_FILE_CONFLICT,
        logging.WARNING,
        line=line,
        once=f"licence-file-differs|{key}",
        **subject,
        field=DECLARED_KEY,
        license=names,
        file_license=file.licence.value,
    )


def _read_of(licence: StatedLicence, main: RootRead) -> RootRead | None:
    """*licence* read alone, *main* as it is declared."""
    if licence.source == main.source:
        return main
    return read_alone(licence, beside_stated=True)
