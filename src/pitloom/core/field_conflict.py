# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A field that two sources state differently: what
:attr:`~pitloom.core.project.ProjectMetadata.field_conflicts` holds for a
project-metadata field, and a dependency's version
(:mod:`pitloom.assemble.spdx3._dep_version_record`). Written as ``conflict/1``
(:mod:`pitloom.assemble.spdx3._document_conflicts`,
:mod:`pitloom.assemble.spdx3._dep_conflicts`).

A conflict is a :class:`~pitloom.core.claim.ConflictRecord`: the candidates
with the facets of their claims, the one that stands ``selected``, the others
``passed-over``, and the rule of the slot (:func:`ruled_conflict`).

See also: :mod:`pitloom.extract.project._field_agreement` (when two values
agree, and the writer of ``field_conflicts``),
:mod:`pitloom.core.claim._check_conflict` (the rules of a record).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import replace
from typing import NamedTuple, TypeAlias

from pitloom.core import claim as cm
from pitloom.core.claim.conflict import candidate_text
from pitloom.core.claim.entry import ReadEntry
from pitloom.core.invalid_claim import given_claims, invalid_entry

__all__ = [
    "ConflictSide",
    "FieldConflict",
    "agreeing_of",
    "broken_rules",
    "claim_candidate",
    "distinct_candidates",
    "ruled_conflict",
    "source_order_conflict",
    "with_conflict",
]

#: What is held for one conflict of a field.
FieldConflict: TypeAlias = "cm.ConflictRecord"


class ConflictSide(NamedTuple):
    """One side of a difference: the *value* as its reader holds it, and
    *entry*, the provenance entry of the source that states it."""

    value: str
    entry: str


def _slot_of(field: str) -> str:
    """The slot the kept value of *field* stands in: the declared
    licence's for a licence, else the field's name. A licence claim that
    has another slot breaks a rule of the record."""
    return cm.LICENSE_DECLARED_SLOT if field == cm.LICENSE_FIELD else field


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


def _claim_of(field: str, side: ConflictSide) -> cm.Claim:
    """The claim *side* of *field* is a candidate of: of an entry a reader
    made (:class:`~pitloom.core.claim.entry.ReadEntry`) the first, those
    beside it stating other values; of any other :func:`_joint_claim`.

    Raises:
        pitloom.messages.CodedValueError: The entry keeps no claim, a library
            caller's (``claim-invalid/entry``).
    """
    if isinstance(side.entry, ReadEntry):
        return side.entry.claim
    claims = given_claims(side.entry, field)
    if not claims:
        raise invalid_entry(field, "source-missing")
    return _joint_claim(claims)


def broken_rules(record: cm.ConflictRecord) -> str:
    """The code of each rule of :func:`~pitloom.core.claim.conflict_problems`
    the conflict *record* breaks, sorted, comma-separated; ``""``: none."""
    return ", ".join(sorted({found.code for found in cm.conflict_problems(record)}))


def ruled_conflict(
    field: str,
    rule: str,
    kept: ConflictSide,
    *dropped: ConflictSide,
) -> FieldConflict:
    """The conflict of *field* between its sources, settled by the selection
    *rule*: *kept* ``selected`` in the slot of the field (its name;
    ``license_declared`` for a licence, step 8 Q14), each *dropped*
    ``passed-over``, in that order (one the SBOM writes as another once),
    and *rule* for the slot.

    Raises:
        pitloom.messages.CodedValueError: The entry of a side is no claim
            (``claim-invalid/entry``).
    """
    over = (
        claim_candidate(field, _claim_of(field, one), one.value, cm.PASSED_OVER)
        for one in dropped
    )
    first = claim_candidate(field, _claim_of(field, kept), kept.value, cm.SELECTED)
    return cm.ConflictRecord(
        field=field,
        candidates=distinct_candidates((first, *over)),
        rules=((_slot_of(field), rule),),
    )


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


def _joint_claim(claims: Sequence[cm.Claim]) -> cm.Claim:
    """*claims*, each of one value, as one: the first, with the source of
    every other as one that agrees."""
    first, *rest = claims
    others = (found for one in rest for found in agreeing_of(one))
    return replace(first, agrees=(*first.agrees, *others))


def source_order_conflict(
    field: str, kept: ConflictSide, dropped: ConflictSide
) -> FieldConflict:
    """The conflict of *field* between two sources that are one statement,
    settled by the field's order of sources (``source-order``): *kept*
    stands, *dropped* gave way, *kept* first (:func:`ruled_conflict`)."""
    return ruled_conflict(field, cm.RULE_SOURCE_ORDER, kept, dropped)


def distinct_candidates(
    candidates: Iterable[cm.Candidate],
) -> tuple[cm.Candidate, ...]:
    """*candidates*, the first of those the SBOM writes alike (two values of
    one source that differ only by what the sanitiser changes)."""
    found: dict[str, cm.Candidate] = {}
    for candidate in candidates:
        found.setdefault(candidate_text(candidate), candidate)
    return tuple(found.values())


def _joined(last: FieldConflict, new: FieldConflict) -> FieldConflict | None:
    """*last* and *new* as one: the candidates of *last*, then those of
    *new* it has not. ``None`` unless both are of one field with the same
    rules and the record of both breaks no rule (a second candidate
    ``selected`` in a slot does)."""
    if (last.field, last.rules) != (new.field, new.rules):
        return None
    both = distinct_candidates((*last.candidates, *new.candidates))
    joined = replace(last, candidates=both)
    return None if cm.conflict_problems(joined) else joined


def with_conflict(
    held: tuple[FieldConflict, ...], new: FieldConflict
) -> tuple[FieldConflict, ...]:
    """*held*, the conflicts of one field, with *new* after them. One held
    already is not held twice. A record whose winner and rule are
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
