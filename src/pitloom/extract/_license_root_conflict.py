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
from collections.abc import Iterable
from dataclasses import replace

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
    differing,
    differing_within,
    source_licences,
)
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootLicence,
    RootRead,
    is_project_file,
    read_alone,
    subject_of,
)
from pitloom.extract._license_statement import StatementSource, read_statement
from pitloom.extract.project._licence_sides import licence_side
from pitloom.messages import emit
from pitloom.messages.metadata import (
    METADATA_CONFLICT,
    PACKAGE_TWO_STATEMENTS_LINE,
    TWO_STATEMENTS_LINE,
)

__all__ = ["each_alone", "metadata_conflict", "metadata_sources", "recorded_sides"]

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
    """The first statement that another differs from, source by source, then
    each that does: one of its own source, and the first of each later one;
    none when all agree. Two sources that name no licence (``BSD``,
    ``Dual``) give way to one that does, and are not compared."""
    held = list(sources)
    named = any(source.naming for source in held)
    for place, source in enumerate(held):
        pairs = [differing_within(source)]
        pairs += [
            differing(source, other)
            for other in held[place + 1 :]
            if source.naming or other.naming or not named
        ]
        found = [pair for pair in pairs if pair is not None]
        if found:
            return [found[0][0], *(pair[1] for pair in found)]
    return []


def metadata_conflict(main: RootRead, metadata: ProjectMetadata) -> list[RootRead]:
    """The statements of the project's *metadata* that differ
    (:func:`_those_that_differ`), the source of *main*, its settled
    licence, first, with one ``WARNING:``
    (``metadata-conflict``); none when all agree. For a licence of a
    reader only: a library caller's has no source."""
    if main.source is None:
        return []
    found = _those_that_differ(metadata_sources(main, metadata))
    if len(found) > 1 and found[1].source == main.source:
        # a field too long to be declared: the settled classifier is kept
        found[:2] = found[1], found[0]
    reads = [read for one in found if (read := _read_of(one, main)) is not None]
    if len(reads) < 2:
        return []
    kept, *dropped = (read.licence for read in reads)
    emit(
        log,
        METADATA_CONFLICT,
        logging.WARNING,
        line=TWO_STATEMENTS_LINE
        if main.package is None
        else PACKAGE_TWO_STATEMENTS_LINE,
        once=f"two-licences|{metadata.name}|{kept}|{dropped}",
        **subject_of(reads[0]),
        field=DECLARED_KEY,
        kept=kept.value,
        dropped=[side.value for side in dropped],
    )
    return reads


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


def _held_side(
    side: ConflictCandidate, conflict: FieldConflict, metadata: ProjectMetadata
) -> RootRead | None:
    """*side* of *conflict*, which a reader or a library caller recorded: the
    statement of *metadata* it is, else what it says itself."""
    value, entry = str(side["value"]), side.get("source", "")
    for carried in metadata.stated_licences:
        own = None if is_project_file(carried) else licence_side(carried)
        if own is not None and (own.value, own.entry) == (value, entry):
            return read_alone(carried, beside_stated=True)
    statement = read_statement(value, StatementSource(DECLARED_KEY))
    if statement is None:
        return None
    record, source = record_of(conflict), None
    for one in () if record is None else record.candidates:
        if one.claim.value == value:
            source = one.claim.source
            entry = claims_entry(replace(one.claim, value=None))
    return RootRead(statement, RootLicence(value, entry), entry, value, source)


def recorded_sides(metadata: ProjectMetadata) -> list[RootRead]:
    """The statements of the conflicts of licence that *metadata* holds
    already, the one kept first, each once."""
    found: list[RootRead] = []
    said: list[ConflictCandidate] = []
    for conflict in metadata.field_conflicts.get(DECLARED_KEY, ()):
        for side in conflict_candidates([conflict]):
            read = None if side in said else _held_side(side, conflict, metadata)
            said.append(side)
            if read is not None:
                found.append(read)
    return found
