# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Typed claims written as provenance entries.

:func:`claim_entry` checks a claim and gives its claim string, marked
(:class:`~pitloom.core.claim.ClaimText`), which the encoders write in a
``fields`` statement and on the provenance comment line; :func:`record_claim`
writes it under the claim's field; :func:`claims_entry` writes one or more
claims of one field and keeps them (a location of several keys, a field two
files state), and :func:`stand_in_mark` the mark of a stand-in value (no
claim). :func:`place_entry` and :func:`place_record` name a file read inside
an archive or a repository.

See also: :mod:`pitloom.core.claim` (the claim model) and
:mod:`pitloom.core.evidence` (:func:`record_fact`, whose ``entry`` takes a
:func:`claim_entry` result).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable

from pitloom.core import claim as cm
from pitloom.core.claim import entry as ce
from pitloom.core.claim.technique_names import TECHNIQUE_MERKLE_ROOT
from pitloom.core.claim.text_edit import contained_claim_text
from pitloom.core.internal_error import InternalError

__all__ = [
    "claim_entry",
    "composed_entry",
    "claims_entry",
    "needs_source",
    "place_entry",
    "place_record",
    "record_claim",
    "stand_in_mark",
]


def needs_source(claim: cm.Claim) -> bool:
    """Whether an entry of *claim* must name its source. Two need none: a
    Merkle root of an element's own files, and a licence concluded from the
    element's statements (it names the ``Rule`` that decided)."""
    concluded = claim.method == cm.SYNTHESIZED and claim.rule is not None
    return not (concluded or claim.technique == TECHNIQUE_MERKLE_ROOT)


def _checked(claim: cm.Claim) -> cm.Claim:
    """*claim*, once it breaks no rule and has a source where it needs one
    (:func:`needs_source`).

    Raises:
        pitloom.core.internal_error.InternalError: It does not (every
            facet checked is a constant of the writer).
    """
    problems = cm.claim_problems(claim)
    if problems:
        codes = ", ".join(p.code for p in problems)
        raise InternalError(f"a claim written as an entry breaks: {codes}")
    if claim.source is None and needs_source(claim):
        raise InternalError("a claim entry needs a claim with a source")
    return claim


def claim_entry(claim: cm.Claim) -> cm.ClaimText:
    """*claim* as its provenance entry: its claim string,
    marked (:func:`pitloom.core.claim.claim_text`).

    Raises:
        pitloom.core.internal_error.InternalError: The claim breaks a rule
            of :func:`pitloom.core.claim.claim_problems`, or has no source
            (every facet checked is a constant of the writer).
    """
    return cm.claim_text(_checked(claim))


def composed_entry(claim: cm.Claim) -> cm.ClaimText:
    """*claim*, the value a run-record default composed, as
    :func:`claim_entry` gives it, but with no source: a default names none.

    Raises:
        pitloom.core.internal_error.InternalError: The claim breaks a rule
            of :func:`pitloom.core.claim.claim_problems`, or has a source.
    """
    if cm.claim_problems(claim) or claim.source is not None:
        raise InternalError("a composed entry needs a sound claim with no source")
    return cm.claim_text(claim)


def claims_entry(*claims: cm.Claim, held: Iterable[cm.Claim] = ()) -> ce.ClaimEntry:
    """*claims*, one or more of one field (two files that each state a
    part of it, or the parts of a table), as one provenance entry
    that keeps them (:class:`pitloom.core.claim.ClaimEntry`):
    its JSON record is each claim's, a list for several. *held*: the claims
    the field's entry has already, before them and as they are: one a library
    caller wrote by hand may break a rule, which is no fault of Pitloom's.

    Raises:
        pitloom.core.internal_error.InternalError: There is none, or one of
            *claims* breaks a rule of
            :func:`pitloom.core.claim.claim_problems` or has no source.
    """
    found = (*held, *(_checked(claim) for claim in claims))
    if not found:
        raise InternalError("a claims entry needs a claim")
    return ce.ClaimEntry.of(found)


def record_claim(provenance: dict[str, str], claim: cm.Claim) -> None:
    """Write *claim* in *provenance* under its field, as
    :func:`claim_entry` gives it, replacing what was there. A fact ranked
    against an entry already held goes through
    :func:`pitloom.core.evidence.record_fact` with ``entry=claim_entry(...)``
    instead.

    Raises:
        pitloom.core.internal_error.InternalError: As :func:`claim_entry`.
    """
    provenance[claim.field] = claim_entry(claim)


def stand_in_mark(stand_in: cm.StandIn) -> ce.StandInText:
    """The mark of *stand_in*, no claim, held under its field: written in
    the ``stand_in`` map of a ``fields/1`` statement
    (:class:`pitloom.core.claim.StandInText`)."""
    return ce.stand_in_text(stand_in)


def place_entry(entry: str, old: str, target: cm.SourceRef) -> str:
    """*entry* of a file read under the label *old*, naming the file as
    *target* does (its label and ``Listed``, and its ``Container`` when it
    has one): each claim of *old* an entry keeps
    (:class:`pitloom.core.claim.ClaimEntry`), or the claim string's own
    source (:func:`pitloom.core.claim.relabel_claim_text`). Text inside a
    value that looks like the label is never touched, nor is the mark of a
    stand-in."""
    if isinstance(entry, ce.ClaimEntry):
        return type(entry).of(tuple(_placed(c, old, target) for c in entry.claims))
    if not isinstance(entry, cm.ClaimText):
        return entry
    moved = cm.relabel_claim_text(entry, old, target.label, target.listed)
    if target.container is None:
        return moved
    return contained_claim_text(moved, target.label, target.container)


def place_record(
    record: cm.ConflictRecord, old: str, target: cm.SourceRef
) -> cm.ConflictRecord:
    """*record*, a conflict of a file read under the label *old*, each
    candidate naming the file as :func:`place_entry` names it."""
    placed = tuple(
        dataclasses.replace(one, claim=_placed(one.claim, old, target))
        for one in record.candidates
    )
    return dataclasses.replace(record, candidates=placed)


def _placed(claim: cm.Claim, old: str, target: cm.SourceRef) -> cm.Claim:
    """*claim*, its source named by *target*'s label (and container, when
    it has one) when its label is *old*; else *claim* itself."""
    source = claim.source
    if source is None or source.label != old:
        return claim
    container = source.container
    if target.container is not None:
        container = target.container
    moved = dataclasses.replace(
        source, label=target.label, container=container, listed=target.listed
    )
    return dataclasses.replace(claim, source=moved)
