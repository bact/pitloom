# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A field that two sources state differently: what
:attr:`~pitloom.core.project.ProjectMetadata.field_conflicts` holds for a
project-metadata field, and a dependency's version
(:mod:`pitloom.assemble.spdx3._dep_version_conflict`), and the
``conflict/1`` candidates written from that. A project-metadata field's typed
record is written as ``conflict/2`` instead
(:mod:`pitloom.assemble.spdx3._document_conflicts`).

A conflict is held as a typed
:class:`~pitloom.core.claim.ConflictRecord` (the candidates with the
facets of their claims, the one that stands ``selected``, the others
``passed-over``, and the rule of the slot), or, where no typed record is
built, as an :class:`UntypedConflict`: the candidates as ``conflict/1``
writes them. A record whose ``conflict/1`` is not its own claim strings (a
licence, whose entries are still today's strings) is held with the
candidates to write (:class:`TypedConflict`). :func:`ruled_conflict` says
which a conflict gets; :func:`conflict_candidates` is the one printer of
all, each candidate's ``role`` that of its own claim (:func:`candidate_role`,
:func:`entry_role`).

See also: :mod:`pitloom.extract.project._field_agreement` (when two values
agree, and the writer of ``field_conflicts``),
:mod:`pitloom.core.claim._check_conflict` (the rules of a record).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Any, NamedTuple, TypeAlias, TypedDict

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry, LegacyEntry
from pitloom.core.internal_error import InternalError
from pitloom.logging_config import loggable

__all__ = [
    "ConflictCandidate",
    "ConflictSide",
    "FieldConflict",
    "TypedConflict",
    "UntypedConflict",
    "agreed_by",
    "agreeing_of",
    "broken_rules",
    "candidate_role",
    "claim_candidate",
    "conflict_candidates",
    "entry_role",
    "held_conflict",
    "none_selected",
    "record_of",
    "ruled_conflict",
    "selected_from",
    "source_order_conflict",
    "with_conflict",
]

log = logging.getLogger(__name__)


class _ConflictCandidateRequired(TypedDict):
    value: str
    role: str


class ConflictCandidate(_ConflictCandidateRequired, total=False):
    """One source's reported value for a field under dispute, as a
    ``conflict/1`` statement writes it; with no ``source`` when none was
    recorded (a library caller's list).

    Defined here so :mod:`pitloom.extract` and :mod:`pitloom.assemble` both
    use it; :mod:`pitloom.core.project` and
    :mod:`pitloom.assemble.spdx3.provenance` re-export it.
    """

    source: str
    ref: str


@dataclass(frozen=True)
class UntypedConflict:
    """A conflict held with no typed record: its *candidates* as
    ``conflict/1`` writes them, the one that stands first."""

    candidates: tuple[ConflictCandidate, ...]


@dataclass(frozen=True)
class TypedConflict:
    """A conflict held as a typed *record* whose claims ``conflict/1`` writes
    another way: *written*, its candidates as ``conflict/1`` writes them."""

    record: cm.ConflictRecord
    written: tuple[ConflictCandidate, ...]


#: What is held for one conflict of a field.
FieldConflict: TypeAlias = "cm.ConflictRecord | TypedConflict | UntypedConflict"


class ConflictSide(NamedTuple):
    """One side of a difference: the *value* as its reader holds it,
    *entry*, the provenance entry of the source that states it, and
    *value_type*, its candidate's ``value_type`` (``specifier`` for a
    range; ``None``: none written)."""

    value: Any
    entry: str
    value_type: str | None = None


def _slot_of(field: str) -> str:
    """The slot the kept value of *field* stands in: the declared
    licence's for a licence, else the field's name. A licence claim that
    has another slot breaks a rule of the record."""
    return cm.DECLARED_LICENSE_SLOT if field == cm.LICENSE_FIELD else field


def claim_candidate(
    field: str,
    claim: cm.Claim,
    value: str,
    status: cm.CandidateStatus,
    value_type: str | None = None,
) -> cm.Candidate:
    """*claim*, whole, with *value*, as a candidate of the conflict record
    of *field*: with no slot when ``passed-over``, else in the one its
    field's kept value stands in. The record names the element, so the
    candidate's claim does not."""
    return cm.Candidate(
        claim=replace(claim, field=field, element=None, value=value),
        status=status,
        slot=None if status == cm.PASSED_OVER else _slot_of(field),
        value_type=value_type,
    )


def candidate_role(asserter: cm.Asserter | None) -> str:
    """The ``role`` of a ``conflict/1`` candidate whose claim is by
    *asserter*: the ``Role`` word the taxonomy's mapping gives the asserter
    (:func:`~pitloom.core.claim.legacy_role`; ``originator`` is
    ``declared``, ``sbom-tool`` ``detected``, ``other-party``
    ``externalReported``, ``sbom-author`` ``sbomAuthorSupplied``,
    ``ai-agent`` ``inferred``). The asserter alone decides: the claim's
    basis and method do not. A claim with no asserter is read as the
    originator's statement: ``declared``."""
    role = cm.legacy_role(asserter)
    if role is None:
        role = cm.legacy_role(cm.ORIGINATOR)
    if role is None:
        raise InternalError("the legacy role mapping has no originator row")
    return role


def entry_role(entry: object, slot_role: str | None = None) -> str:
    """The ``role`` of a ``conflict/1`` candidate whose source is the
    provenance *entry*: that of the one claim it keeps
    (:func:`candidate_role`). An entry that keeps no claim (a string not
    in the claim form) or several gives *slot_role*, the role of the slot
    its value sits in, when given, else that of a claim with no asserter
    (``declared``)."""
    claim = _one_claim_of(entry)
    if claim is not None:
        return candidate_role(claim.asserter)
    return slot_role if slot_role is not None else candidate_role(None)


def _without_value(candidate: cm.Candidate) -> cm.Claim:
    """The claim of *candidate* as the entry it was read from states it: a
    side's value stands beside its entry."""
    return replace(candidate.claim, value=None)


def _written(conflict: FieldConflict) -> Sequence[ConflictCandidate]:
    """The ``conflict/1`` candidates of one *conflict*, in its order."""
    if isinstance(conflict, UntypedConflict):
        return conflict.candidates
    if isinstance(conflict, TypedConflict):
        return conflict.written
    return [
        {
            "value": candidate.claim.value or "",
            "role": candidate_role(candidate.claim.asserter),
            "source": cm.claim_string(_without_value(candidate)),
        }
        for candidate in conflict.candidates
    ]


def conflict_candidates(conflicts: Iterable[FieldConflict]) -> list[ConflictCandidate]:
    """The candidates of the *conflicts* of one field as its ``conflict/1``
    statement lists them: in the order held, each once."""
    found: list[ConflictCandidate] = []
    for conflict in conflicts:
        for candidate in _written(conflict):
            if candidate not in found:
                found.append(candidate)
    return found


def _as_written(side: ConflictSide) -> ConflictCandidate:
    """*side* as a ``conflict/1`` candidate: its value, its entry as the
    ``source``, and the ``role`` of the one claim its entry keeps
    (:func:`entry_role`). No ``source`` for an empty entry."""
    written: ConflictCandidate = {"value": side.value, "role": entry_role(side.entry)}
    if side.entry:
        written["source"] = side.entry
    return written


def _one_claim_of(entry: object) -> cm.Claim | None:
    """The one claim *entry* keeps; ``None`` when it is no
    :class:`~pitloom.core.claim.entry.ClaimEntry` or keeps several."""
    if not isinstance(entry, ClaimEntry) or len(entry.claims) != 1:
        return None
    return entry.claims[0]


def _one_claim(side: ConflictSide) -> cm.Claim | None:
    """The claim *side* is a candidate of: the one its entry keeps, in the
    claim form or as today's string of it
    (:class:`~pitloom.core.claim.entry.LegacyEntry`). ``None`` when its
    value is no text, or its entry keeps no claim (a plain string),
    several, or one that states another value than the side's."""
    if not isinstance(side.value, str):
        return None
    if isinstance(side.entry, LegacyEntry):
        claim: cm.Claim | None = side.entry.claim
    else:
        claim = _one_claim_of(side.entry)
    if claim is not None and claim.value not in (None, side.value):
        return None
    return claim


def _ruled_record(
    field: str, rule: str, kept: ConflictSide, dropped: ConflictSide
) -> cm.ConflictRecord | None:
    """The record of *kept* (``selected``) over *dropped* (``passed-over``)
    by *rule*, in that order. ``None`` when a side is not one claim with a
    text value."""
    kept_claim, dropped_claim = _one_claim(kept), _one_claim(dropped)
    if kept_claim is None or dropped_claim is None:
        return None
    return cm.ConflictRecord(
        field=field,
        candidates=(
            claim_candidate(
                field, kept_claim, kept.value, cm.SELECTED, kept.value_type
            ),
            claim_candidate(
                field, dropped_claim, dropped.value, cm.PASSED_OVER, dropped.value_type
            ),
        ),
        rules=((_slot_of(field), rule),),
    )


def broken_rules(record: cm.ConflictRecord) -> str:
    """The code of each rule of :func:`~pitloom.core.claim.conflict_problems`
    the conflict *record* breaks, sorted, comma-separated; ``""``: none."""
    return ", ".join(sorted({found.code for found in cm.conflict_problems(record)}))


def _held(
    record: cm.ConflictRecord, written: tuple[ConflictCandidate, ...]
) -> FieldConflict:
    """*record*, alone when it prints *written*, else with it."""
    if conflict_candidates([record]) == list(written):
        return record
    return TypedConflict(record, written)


def held_conflict(
    record: cm.ConflictRecord, written: tuple[ConflictCandidate, ...]
) -> FieldConflict:
    """What is held for the conflict *record* states and ``conflict/1``
    writes as *written*: the record, with *written* where its own claims do
    not print so (:class:`TypedConflict`); *written* alone
    (:class:`UntypedConflict`), with a ``DEBUG`` line, when the record
    breaks a rule of :func:`~pitloom.core.claim.conflict_problems`."""
    if problems := broken_rules(record):
        log.debug(
            "conflict of %s held untyped: the record breaks %s",
            loggable(record.field),
            problems,
        )
        return UntypedConflict(written)
    return _held(record, written)


def ruled_conflict(
    field: str,
    rule: str,
    kept: ConflictSide,
    dropped: ConflictSide,
    *,
    kept_first: bool = True,
) -> FieldConflict:
    """The conflict of *field* between two sources, settled by the
    selection *rule*: *kept* stands, *dropped* gave way. The candidates
    are held in the order ``conflict/1`` writes them: *kept* first, or
    *dropped* first when *kept_first* is false.

    A typed record, *kept* ``selected`` in the slot of the field (its
    name; ``declared_license`` for a licence, ruled 2026-12-21, step 8 Q14)
    and *dropped* ``passed-over``, ``rule`` *rule* for the slot, when each
    side is one claim with a text value, and the
    record breaks no rule of :func:`~pitloom.core.claim.conflict_problems`;
    with the candidates ``conflict/1`` writes when a side's entry is
    today's string (:class:`TypedConflict`). Otherwise an
    :class:`UntypedConflict`.
    """
    sides = (kept, dropped) if kept_first else (dropped, kept)
    written = tuple(_as_written(side) for side in sides)
    record = _ruled_record(field, rule, kept, dropped)
    if record is None:
        return UntypedConflict(written)
    if not kept_first:
        record = replace(record, candidates=record.candidates[::-1])
    return held_conflict(record, written)


def none_selected(conflict: FieldConflict) -> FieldConflict:
    """*conflict* where neither value is, on its own, what the element
    states: every candidate is ``passed-over`` and no slot has a rule. What
    the element states can still equal one of them, from another source.
    ``conflict/1`` is written as before. An untyped *conflict* is itself."""
    record = record_of(conflict)
    if record is None:
        return conflict
    passed = tuple(
        replace(found, status=cm.PASSED_OVER, slot=None) for found in record.candidates
    )
    changed = replace(record, candidates=passed, rules=())
    return _held(changed, tuple(conflict_candidates([conflict])))


def selected_from(conflict: FieldConflict, standing: ConflictSide) -> FieldConflict:
    """*conflict* with its ``selected`` candidate made from *standing*, the
    side the element's own entry is of, which gives the same value (ruled
    2026-12-21, step 8 Q18: the record and the entry name one claim).
    ``conflict/1`` is written as before. *conflict* itself when it is
    untyped, when that candidate is of *standing*'s claim already, or when
    *standing* is not one claim the record can hold.

    The side the candidate was made from agrees with *standing*:
    :func:`agreed_by` names it."""
    record, claim = record_of(conflict), _one_claim(standing)
    if record is None or claim is None:
        return conflict
    candidates = list(record.candidates)
    for index, found in enumerate(candidates):
        if found.status != cm.SELECTED:
            continue
        own = claim_candidate(
            record.field, claim, standing.value, cm.SELECTED, found.value_type
        )
        if _without_value(own) == _without_value(found):
            return conflict
        candidates[index] = own
    changed = replace(record, candidates=tuple(candidates))
    if cm.conflict_problems(changed):
        return conflict
    return _held(changed, tuple(conflict_candidates([conflict])))


def _selected(record: cm.ConflictRecord) -> cm.Candidate | None:
    """The first candidate of *record* that is ``selected``."""
    for candidate in record.candidates:
        if candidate.status == cm.SELECTED:
            return candidate
    return None


def agreeing_of(claim: cm.Claim) -> tuple[cm.Agreeing, ...]:
    """The source of *claim* as one that agrees with another; none when it
    names no source."""
    if claim.source is None:
        return ()
    entry = cm.Agreeing(
        source=claim.source.label,
        kind=claim.source.kind,
        asserter=claim.asserter,
        basis=claim.basis,
        method=claim.method,
        technique=claim.technique,
        tool=claim.tool,
    )
    return (entry,)


def agreed_by(conflict: FieldConflict, other: FieldConflict) -> FieldConflict:
    """*conflict* with the source of the candidate *other* has ``selected``,
    which gave the same value, among those the claim of its own ``selected``
    candidate lists (``agrees``; step 8 Q18). ``conflict/1`` is written as
    before. *conflict* itself when either has no such candidate, when that
    source is none, is listed already, or is of a claim *conflict* has a
    candidate of (one that stands or was passed over does not also agree),
    or when the record would break a rule with it."""
    record, theirs = record_of(conflict), record_of(other)
    if record is None or theirs is None:
        return conflict
    stands, agreeing = _selected(record), _selected(theirs)
    if stands is None or agreeing is None or agreeing.claim.source is None:
        return conflict
    if _without_value(agreeing) in map(_without_value, record.candidates):
        return conflict
    (entry,) = agreeing_of(agreeing.claim)
    if entry in stands.claim.agrees:
        return conflict
    named = replace(stands.claim, agrees=(*stands.claim.agrees, entry))
    changed = replace(
        record,
        candidates=tuple(
            replace(found, claim=named) if found is stands else found
            for found in record.candidates
        ),
    )
    if cm.conflict_problems(changed):
        return conflict
    return _held(changed, tuple(conflict_candidates([conflict])))


def source_order_conflict(
    field: str, kept: ConflictSide, dropped: ConflictSide
) -> FieldConflict:
    """The conflict of *field* between two sources that are one statement,
    settled by the field's order of sources (``source-order``): *kept*
    stands, *dropped* gave way, *kept* first (:func:`ruled_conflict`)."""
    return ruled_conflict(field, cm.RULE_SOURCE_ORDER, kept, dropped)


def record_of(conflict: FieldConflict) -> cm.ConflictRecord | None:
    """The typed record of *conflict*, ``None`` for an untyped one."""
    if isinstance(conflict, TypedConflict):
        return conflict.record
    return None if isinstance(conflict, UntypedConflict) else conflict


def _joined(last: FieldConflict, new: FieldConflict) -> FieldConflict | None:
    """*last* and *new* as one: the candidates of *last*, then those of
    *new* it has not. ``None`` unless both hold a typed record of one field
    with the same rules and the record of both breaks no rule (a second
    candidate ``selected`` in a slot does)."""
    first, second = record_of(last), record_of(new)
    if first is None or second is None:
        return None
    if (first.field, first.rules) != (second.field, second.rules):
        return None
    candidates = list(first.candidates)
    for candidate in second.candidates:
        if candidate not in candidates:
            candidates.append(candidate)
    joined = replace(first, candidates=tuple(candidates))
    if cm.conflict_problems(joined):
        return None
    return _held(joined, tuple(conflict_candidates([last, new])))


def with_conflict(
    held: tuple[FieldConflict, ...], new: FieldConflict
) -> tuple[FieldConflict, ...]:
    """*held*, the conflicts of one field, with *new* after them. One held
    already is not held twice. A typed record whose winner and rule are
    those of the last one held adds its other candidates to that record
    (one record of every candidate of one selection); any other conflict
    is held apart, so no record is given a second winner."""
    if new in held:
        return held
    if held:
        joined = _joined(held[-1], new)
        if joined is not None:
            return (*held[:-1], joined)
    return (*held, new)
