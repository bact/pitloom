# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What each source of a package states of its licence, for the conflict
record. It is read after the licences declared and concluded are chosen, and
changes neither.

See also: :mod:`pitloom.extract._license_root` (which statements stand) and
:mod:`pitloom.extract._license_root_record` (the record made of these).
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import replace

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry, LegacyEntry
from pitloom.core.field_conflict import (
    ConflictCandidate,
    FieldConflict,
    conflict_candidates,
    record_of,
)
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_compare import same_place
from pitloom.extract._license_reading import licence_text
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootLicence,
    RootRead,
    is_project_file,
    read_alone,
    settled_licence,
)
from pitloom.extract._license_root_record import Group, Statements
from pitloom.extract._license_statement import StatementSource, read_statement

__all__ = ["disputed_texts", "with_metadata"]


def disputed_texts(
    conflicts: Iterable[FieldConflict], differing: Collection[str] = ()
) -> tuple[str, ...]:
    """The texts whose credentials are masked wherever the SBOM states them,
    each once: both sides of the *conflicts* its readers found, and the
    licences declared or concluded that are *differing*, when they are
    several. A credential in any other text is masked in the conflict record
    alone: that record changes no licence."""
    sides = [str(side["value"]) for side in conflict_candidates(conflicts)]
    several = differing if len(set(differing)) > 1 else ()
    return tuple(dict.fromkeys([*sides, *several]))


def _each_alone(carried: StatedLicence, heard: Iterable[RootRead]) -> list[RootRead]:
    """*carried*, a statement of the metadata, read alone; of a list of
    classifiers, each. One *heard* already is not read again: a missing
    database is said for each way it is asked."""
    for one in heard:
        if (one.source, one.text) == (carried.source, carried.text):
            return [one]
    if isinstance(carried.text, str):
        alone = [carried]
    else:
        alone = [carried._replace(text=(one,)) for one in carried.text]
    reads = (read_alone(one, beside_stated=True) for one in alone)
    return [one for one in reads if one is not None]


def _source_of(side: ConflictCandidate, conflict: FieldConflict) -> cm.Claim | None:
    """The claim of *side* in the record *conflict* holds, if it holds one."""
    record, value = record_of(conflict), side["value"]
    held = () if record is None else record.candidates
    return next((one.claim for one in held if one.claim.value == value), None)


def _is_side(
    carried: StatedLicence, side: ConflictCandidate, claim: cm.Claim | None
) -> bool:
    """Whether *carried* is the statement *side*, of *claim*, is of. A side of
    a list of classifiers has the names of all."""
    whole = isinstance(carried.text, str) or licence_text(carried) == side["value"]
    return whole and claim is not None and carried.source == claim.source


def _side_alone(side: ConflictCandidate, claim: cm.Claim | None) -> list[RootRead]:
    """What *side*, which no statement carried is, says itself."""
    value, entry = str(side["value"]), side.get("source", "")
    source = None if claim is None else claim.source
    statement = read_statement(value, StatementSource(DECLARED_KEY))
    if statement is None:
        return []
    if claim is not None:
        entry = ClaimEntry.of((claim,))
    return [RootRead(statement, RootLicence(value, entry), entry, value, source)]


def _sides_of(
    conflicts: Iterable[FieldConflict],
) -> list[tuple[ConflictCandidate, cm.Claim | None]]:
    """The sides of the *conflicts*, each once, the one kept first."""
    found: list[tuple[ConflictCandidate, cm.Claim | None]] = []
    for conflict in conflicts:
        for side in conflict_candidates([conflict]):
            if side not in [one for one, _ in found]:
                found.append((side, _source_of(side, conflict)))
    return found


def _is_changed(name: str, carried: StatedLicence, entry: str | None) -> bool:
    """Whether *name*, the licence of a project's metadata, is not the one
    its reader took from *carried*, the statement *entry* is of: a library
    caller set another since."""
    text = (licence_text(carried) or "").strip()
    if text == name.strip():
        return False
    if not isinstance(entry, LegacyEntry) or entry.claim.method != cm.MATCHED:
        return True
    read = read_statement(text, StatementSource("license"))
    told = () if read is None else (read.expression, *read.candidates, *read.open_ids)
    return name not in told


def _callers_own(
    reads: Sequence[RootRead], metadata: ProjectMetadata
) -> list[RootRead]:
    """*reads*, the settled licence of *metadata* as the library caller's when
    one set it after the reader (:func:`_is_changed`): no source states it."""
    name, carried = metadata.license_name, settled_licence(metadata)
    entry = metadata.provenance.get(DECLARED_KEY)
    if name is None or carried is None or not _is_changed(name, carried, entry):
        return list(reads)
    own = claims_entry(caller_claim(DECLARED_KEY))
    return [
        replace(one, licence=RootLicence(one.licence.value, own), source=None)
        if one.source == carried.source and one.licence.value == name
        else one
        for one in reads
    ]


def _groups(
    metadata: ProjectMetadata,
    heard: Sequence[RootRead],
    dropped: Sequence[tuple[ConflictCandidate, cm.Claim | None]],
    is_left_out: Callable[[RootRead], bool],
    passed: Collection[StatedLicence],
) -> list[Group]:
    """What each source of the *metadata* states, in order, as it reads beside
    those *heard*; then the sides *dropped* that no source carries. A list
    *passed* over gave way, as a side does."""
    found: list[Group] = []
    sides = list(dropped)
    for carried in metadata.stated_licences:
        if is_project_file(carried):
            continue
        mine = [one for one in sides if _is_side(carried, *one)]
        sides = [one for one in sides if one not in mine]
        reads = [one.beside(heard) for one in _each_alone(carried, heard)]
        apart = [one for one in reads if not mine and is_left_out(one)]
        gave_way = bool(mine) or carried in passed
        found.append(Group([r for r in reads if r not in apart], gave_way))
        found.append(Group(apart, True))
    return [*found, *(Group(_side_alone(*one), True) for one in sides)]


def with_metadata(
    found: Statements,
    metadata: ProjectMetadata,
    heard: Sequence[RootRead],
    conflicts: Collection[FieldConflict],
    left_out: Collection[str],
    passed: Collection[StatedLicence] = (),
) -> Statements:
    """*found*, the statements that stand, with all that the sources of the
    *metadata* state: what gave way in the *conflicts* its reader found, the
    classifiers *left_out* for an expression, the lists *passed* over, and
    every other statement. One
    that the reader *heard* is as it was read then."""
    kept = None if found.kept is None else _callers_own([found.kept], metadata)[0]
    source = None if kept is None else kept.source

    def is_left_out(read: RootRead) -> bool:
        name = (read.statement.written or "").strip()
        if not read.classified or name not in left_out:
            return False
        if source is None or read.source is None:
            return False
        return same_place(source, read.source)

    own = _callers_own(heard, metadata)
    sides = _sides_of(conflicts)
    dropped = sides[1:]
    if kept is not None and source is None:
        # a library caller's: no order of sources chose it
        if not sides or kept.licence.value != str(sides[0][0]["value"]):
            kept, dropped = None, sides
    return found._replace(
        declared=_callers_own(found.declared, metadata),
        kept=kept,
        metadata=_groups(metadata, own, dropped, is_left_out, passed),
        conflict=bool(conflicts or left_out),
    )
