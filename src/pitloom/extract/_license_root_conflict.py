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
from dataclasses import replace

from pitloom.core.claim import SourceRef
from pitloom.core.field_conflict import (
    ConflictCandidate,
    FieldConflict,
    conflict_candidates,
    record_of,
)
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_compare import (
    SourceLicences,
    both_told_apart,
    differing,
    differing_within,
    source_licences,
)
from pitloom.extract._license_reading import licence_text
from pitloom.extract._license_relation import SAME, SILENT, relate
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootLicence,
    RootRead,
    is_project_file,
    read_alone,
    subject_of,
)
from pitloom.extract._license_statement import StatementSource, read_statement
from pitloom.messages import emit
from pitloom.messages.metadata import (
    METADATA_CONFLICT,
    PACKAGE_TWO_STATEMENTS_LINE,
    TWO_STATEMENTS_LINE,
)

__all__ = [
    "each_alone",
    "is_said",
    "metadata_conflict",
    "metadata_sources",
    "recorded_sides",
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
    held = (read_statement(value, source) for value in recorded)
    found = (relate(read.statement, one) for one in held if one is not None)
    return any(one.kind in (SAME, SILENT) and one.term is None for one in found)


def _sides(
    main: RootRead, metadata: ProjectMetadata, recorded: Sequence[str]
) -> list[RootRead]:
    """The statement kept, then those dropped, one of each value (a build
    writes the manifest's into its own headers); of *main*, the settled
    licence, or the one a reader's conflict keeps, the first *recorded*."""
    found = _those_that_differ(metadata_sources(main, metadata))
    reads = [read for one in found if (read := _read_of(one, main)) is not None]
    if not reads:
        return []
    kept = main if main in reads else reads[0]
    if recorded:
        kept = next((r for r in reads if r.licence.value == recorded[0]), main)
    said = [kept.licence.value, *recorded]
    dropped: dict[str, RootRead] = {}
    for read in reads:
        if not is_said(read, said):
            dropped.setdefault(read.licence.value, read)
    return [kept, *dropped.values()]


def metadata_conflict(
    main: RootRead, metadata: ProjectMetadata, recorded: Sequence[str] = ()
) -> list[RootRead]:
    """The statements of the project's *metadata* that differ
    (:func:`_those_that_differ`), the source of *main*, its settled
    licence, first, with one ``WARNING:`` (``metadata-conflict``); none when
    all agree. Beside a conflict of a reader, whose values are *recorded*,
    the one it keeps, then those it does not hold. For a licence of a
    reader only: a library caller's has no source."""
    if main.source is None:
        return []
    sides = _sides(main, metadata, recorded)
    if len(sides) < 2:
        return []
    kept, *dropped = (read.licence for read in sides)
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
    return sides


def _read_of(licence: StatedLicence, main: RootRead) -> RootRead | None:
    """*licence* read alone, *main* as it is declared."""
    if licence.source == main.source:
        return main
    return read_alone(licence, beside_stated=True)


def each_alone(read: RootRead, metadata: ProjectMetadata) -> list[RootRead]:
    """*read*, a statement of the project's *metadata*; the classifiers of a
    list each read alone."""
    stated = (s for s in metadata.stated_licences if s.source == read.source)
    carried = next(stated, None)
    if carried is None or isinstance(carried.text, str) or len(carried.text) < 2:
        return [read]
    names = (carried._replace(text=(one,)) for one in carried.text)
    reads = (read_alone(one, beside_stated=True) for one in names)
    return [one for one in reads if one is not None]


def _is_side(
    carried: StatedLicence, side: ConflictCandidate, source: SourceRef | None
) -> bool:
    """Whether *carried* is the statement *side* of a conflict is of, whose
    claim names *source* (``None``: no claim is held). A side of a list of
    classifiers has the names of all."""
    whole = isinstance(carried.text, str) or licence_text(carried) == side["value"]
    return whole and carried.source == source


def _held_side(
    side: ConflictCandidate, conflict: FieldConflict, metadata: ProjectMetadata
) -> list[RootRead]:
    """*side* of *conflict*, which a reader or a library caller recorded: the
    statement of *metadata* it is, else what it says itself."""
    value, entry = str(side["value"]), side.get("source", "")
    record, source = record_of(conflict), None
    for one in () if record is None else record.candidates:
        if one.claim.value == value:
            source = one.claim.source
            entry = claims_entry(replace(one.claim, value=None))
    for carried in metadata.stated_licences:
        if _is_side(carried, side, source):
            alone = read_alone(carried, beside_stated=True)
            return [one for one in (alone,) if one is not None]
    statement = read_statement(value, StatementSource(DECLARED_KEY))
    licence = RootLicence(value, entry)
    return [
        RootRead(one, licence, entry, value, source)
        for one in (statement,)
        if one is not None
    ]


def recorded_sides(metadata: ProjectMetadata) -> list[RootRead]:
    """The statements of the conflicts of licence that *metadata* holds
    already, the one kept first, each once."""
    found: list[RootRead] = []
    said: list[ConflictCandidate] = []
    for conflict in metadata.field_conflicts.get(DECLARED_KEY, ()):
        for side in conflict_candidates([conflict]):
            found += [] if side in said else _held_side(side, conflict, metadata)
            said.append(side)
    return found
