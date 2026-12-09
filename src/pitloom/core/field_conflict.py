# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project-metadata field that two sources state differently: what
:attr:`~pitloom.core.project.ProjectMetadata.field_conflicts` holds for it,
and the ``conflict/1`` candidates written from that.

A conflict is held as a typed
:class:`~pitloom.core.claim.ConflictRecord` (the candidates with the
facets of their claims, the one that stands ``selected``, the others
``passed-over``, and the rule of the slot), or, where no typed record is
built, as an :class:`UntypedConflict`: the candidates as ``conflict/1``
writes them. :func:`source_order_conflict` says which a conflict gets;
:func:`conflict_candidates` is the one printer of both.

See also: :mod:`pitloom.extract.project._field_agreement` (when two values
agree, and the writer of ``field_conflicts``),
:mod:`pitloom.core.claim._check_conflict` (the rules of a record).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Any, Final, NamedTuple, TypeAlias, TypedDict

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry

__all__ = [
    "ConflictCandidate",
    "ConflictSide",
    "FieldConflict",
    "UntypedConflict",
    "claim_candidate",
    "conflict_candidates",
    "source_order_conflict",
    "with_conflict",
]

#: The ``role`` ``conflict/1`` writes for every project-metadata candidate.
_ROLE: Final = "declared"


class _ConflictCandidateRequired(TypedDict):
    value: str
    role: str
    source: str


class ConflictCandidate(_ConflictCandidateRequired, total=False):
    """One source's reported value for a field under dispute, as a
    ``conflict/1`` statement writes it.

    Defined here so :mod:`pitloom.extract` and :mod:`pitloom.assemble` both
    use it; :mod:`pitloom.core.project` and
    :mod:`pitloom.assemble.spdx3.provenance` re-export it.
    """

    ref: str


@dataclass(frozen=True)
class UntypedConflict:
    """A conflict held with no typed record: its *candidates* as
    ``conflict/1`` writes them, the one that stands first."""

    candidates: tuple[ConflictCandidate, ...]


#: What is held for one conflict of a field.
FieldConflict: TypeAlias = "cm.ConflictRecord | UntypedConflict"


class ConflictSide(NamedTuple):
    """One side of a difference: the *value* as its reader holds it and
    *entry*, the provenance entry of the source that states it."""

    value: Any
    entry: str


def claim_candidate(
    claim: cm.Claim, value: str, status: cm.CandidateStatus, slot: str | None
) -> cm.Candidate:
    """*claim*, with *value*, as a candidate of a conflict record: the
    facets of a claim that a candidate has a place for. Every candidate of
    a project-metadata conflict is made here."""
    return cm.Candidate(
        value=value,
        status=status,
        slot=slot,
        asserter=claim.asserter,
        basis=claim.basis,
        method=claim.method,
        technique=claim.technique,
        tool=claim.tool,
        source=claim.source,
        note=claim.note,
    )


def _source_text(field: str, candidate: cm.Candidate) -> str:
    """The claim string of the claim *candidate* is, with no value: the
    ``source`` of a ``conflict/1`` candidate."""
    return cm.claim_string(
        cm.Claim(
            field=field,
            source=candidate.source,
            asserter=candidate.asserter,
            method=candidate.method,
            technique=candidate.technique,
            tool=candidate.tool,
            basis=candidate.basis,
            note=candidate.note,
        )
    )


def _written(conflict: FieldConflict) -> Sequence[ConflictCandidate]:
    """The ``conflict/1`` candidates of one *conflict*, in its order."""
    if isinstance(conflict, UntypedConflict):
        return conflict.candidates
    return [
        {
            "value": candidate.value,
            "role": _ROLE,
            "source": _source_text(conflict.field, candidate),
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
    return {"value": side.value, "role": _ROLE, "source": side.entry}


def _one_claim(side: ConflictSide) -> cm.Claim | None:
    """The claim *side* is a candidate of: the one its entry keeps.
    ``None`` when its value is no text, or its entry keeps no claim (a
    string not in the claim form) or several."""
    if not isinstance(side.value, str) or not isinstance(side.entry, ClaimEntry):
        return None
    if len(side.entry.claims) != 1:
        return None
    return side.entry.claims[0]


def _source_order_record(
    field: str, kept: ConflictSide, dropped: ConflictSide
) -> cm.ConflictRecord | None:
    kept_claim, dropped_claim = _one_claim(kept), _one_claim(dropped)
    if kept_claim is None or dropped_claim is None:
        return None
    return cm.ConflictRecord(
        field=field,
        candidates=(
            claim_candidate(kept_claim, kept.value, cm.SELECTED, field),
            claim_candidate(dropped_claim, dropped.value, cm.PASSED_OVER, None),
        ),
        rules=((field, cm.RULE_SOURCE_ORDER),),
    )


def source_order_conflict(
    field: str, kept: ConflictSide, dropped: ConflictSide
) -> FieldConflict:
    """The conflict of *field* between two sources that are one statement,
    settled by the field's order of sources (``source-order``): *kept*
    stands, *dropped* gave way.

    A typed record, *kept* ``selected`` in the slot *field* and *dropped*
    ``passed-over``, when each side is one claim with a text value, the
    record breaks no rule of
    :func:`~pitloom.core.claim.conflict_problems` and its ``conflict/1``
    candidates are the two sides as written (a claim facet a candidate has
    no place for would be lost). Otherwise, and for a licence (its two
    slots have no status for one licence that stands over another by an
    order, and its entries are not claims), an :class:`UntypedConflict`.
    """
    untyped = UntypedConflict((_as_written(kept), _as_written(dropped)))
    if field == cm.LICENSE_FIELD:
        return untyped
    record = _source_order_record(field, kept, dropped)
    if record is None or cm.conflict_problems(record):
        return untyped
    if conflict_candidates([record]) != list(untyped.candidates):
        return untyped
    return record


def _standing(record: cm.ConflictRecord) -> tuple[cm.Candidate, ...]:
    """The candidates of *record* that fill a slot."""
    found: list[cm.Candidate] = []
    for candidate in record.candidates:
        if candidate.status != cm.PASSED_OVER:
            found.append(candidate)
    return tuple(found)


def _joined(last: FieldConflict, new: FieldConflict) -> cm.ConflictRecord | None:
    """*last* and *new* as one record: the candidates of *last*, then those
    of *new* it has not. ``None`` unless both are typed records of one
    field with the same candidates standing by the same rules, and the
    record of both breaks no rule."""
    if isinstance(last, UntypedConflict) or isinstance(new, UntypedConflict):
        return None
    if (last.field, _standing(last), last.rules) != (
        new.field,
        _standing(new),
        new.rules,
    ):
        return None
    candidates = list(last.candidates)
    for candidate in new.candidates:
        if candidate not in candidates:
            candidates.append(candidate)
    joined = replace(last, candidates=tuple(candidates))
    if cm.conflict_problems(joined):
        return None
    return joined


def with_conflict(
    held: tuple[FieldConflict, ...], new: FieldConflict
) -> tuple[FieldConflict, ...]:
    """*held*, the conflicts of one field, with *new* after them. One held
    already is not held twice. A typed record whose standing candidate and
    rule are those of the last one held adds its other candidates to that
    record (one record of every candidate of one selection); any other
    conflict is held apart, so no record is given a second winner."""
    if new in held:
        return held
    if held:
        joined = _joined(held[-1], new)
        if joined is not None:
            return (*held[:-1], joined)
    return (*held, new)
