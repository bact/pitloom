# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A conflict as the SBOM writes it (``conflict/2``), of a field of a
project's metadata or of a model's base models: its record, and the rule
that settled it on the element's own entry of the field.

The record held (:mod:`pitloom.core.field_conflict`,
:mod:`pitloom.core.base_model_conflict`) says which candidate stands and by
which rule. As written, the claim that stands names that rule itself, in the
record (:func:`as_written`) and in the package's entry (:func:`with_rule`)
alike, so a reader of either sees one claim.

See also: :mod:`pitloom.assemble.spdx3._document_conflicts` and
:mod:`pitloom.assemble.spdx3._ai_conflicts` (the Annotations),
:mod:`pitloom.assemble.spdx3._main_package_provenance` (the main package's
entries) and :mod:`pitloom.core.claim.conflict` (the statement).
"""

from __future__ import annotations

from dataclasses import replace

from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_record
from pitloom.core.claim.conflict import ordered_conflict
from pitloom.core.claim.entry import ClaimEntry, LegacyEntry
from pitloom.core.field_conflict import FieldConflict, record_of
from pitloom.core.invalid_claim import checked_claim
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.provenance import provenance_segment

__all__ = ["as_written", "with_agrees", "with_note", "with_rule", "written_record"]


def _renamed(record: cm.ConflictRecord, field: str) -> cm.ConflictRecord:
    """*record*, of a field with one slot, as one of *field*."""
    return replace(
        record,
        field=field,
        candidates=tuple(
            replace(
                found,
                claim=replace(found.claim, field=field),
                slot=None if found.slot is None else field,
            )
            for found in record.candidates
        ),
        rules=tuple((field, rule) for _, rule in record.rules),
    )


def _named(candidate: cm.Candidate, rules: dict[str, str]) -> cm.Candidate:
    """*candidate* of a record with the *rules* by slot: the claim that
    stands names the rule of its slot, unless it has a rule of its own or
    none chose it (``no-rule``)."""
    claim, slot = candidate.claim, candidate.slot
    rule = None if slot is None else rules.get(slot)
    if claim.rule is not None or rule in (None, cm.RULE_NO_RULE):
        return candidate
    return replace(candidate, claim=replace(claim, rule=rule))


def as_written(held: cm.ConflictRecord) -> cm.ConflictRecord:
    """The record *held* as the SBOM writes it: its candidates in the one
    order of :func:`~pitloom.core.claim.conflict.ordered_conflict`, whatever
    order they were met in, each that stands with its rule."""
    rules = dict(held.rules)
    found = tuple(_named(one, rules) for one in held.candidates)
    return ordered_conflict(replace(held, candidates=found))


def written_record(conflict: FieldConflict, field: str) -> cm.ConflictRecord | None:
    """The record of *conflict* to write, of the field the SBOM names
    *field* (``author`` for the reader's ``authors``), :func:`as_written`.
    ``None`` when *conflict* holds no typed record, or one that breaks a
    rule of :func:`~pitloom.core.claim.conflict_problems` (a caller's own)."""
    held = record_of(conflict)
    if held is None:
        return None
    if held.field != field:
        held = _renamed(held, field)
    record = as_written(kept_record(held))
    return None if cm.conflict_problems(record) else record


def _locations(source: cm.SourceRef) -> set[str | None]:
    """Each key of its file that *source* was read from."""
    held = source.location
    return set(held) if isinstance(held, tuple) else {held}


def _same_source(entry: cm.Claim, stands: cm.Claim) -> bool:
    """Whether *entry*, a claim of the element's entry, is read from where
    *stands*, the claim of a candidate, was: one source, and the
    candidate's location among the entry's (an ``author`` entry is of
    several options, a record of one)."""
    first, second = entry.source, stands.source
    if first is None or second is None:
        return False
    if replace(first, location=None) != replace(second, location=None):
        return False
    return _locations(second) <= _locations(first)


def with_rule(entry: str, record: cm.ConflictRecord) -> str:
    """*entry*, the element's own of the field of *record*, its claim that
    stands in the record naming the rule it stands by. *entry* as it is
    when it is not of that claim, or names a rule already."""
    for found in record.candidates:
        stands = found.claim
        if found.slot is None or stands.rule is None:
            continue
        if isinstance(entry, ClaimEntry):
            entry = claims_entry(
                held=(
                    replace(claim, rule=stands.rule)
                    if claim.rule is None and _same_source(claim, stands)
                    else claim
                    for claim in entry.claims
                )
            )
        elif isinstance(entry, LegacyEntry) and _same_source(entry.claim, stands):
            # A licence, whose entry is still today's string: one claim.
            return provenance_segment(entry, "Rule", stands.rule)
    return entry


def with_agrees(entry: str, claim: cm.Claim) -> str:
    """*entry*, the element's own, with those that agree with *claim*, the
    claim of the one value left of a conflict, on the first of its claims
    read from where *claim* was; as it is when it holds no such claim."""
    if not isinstance(entry, ClaimEntry):
        return entry
    claims = list(entry.claims)
    for at, held in enumerate(claims):
        if _same_source(held, claim):
            claims[at] = replace(held, agrees=claim.agrees)
            return claims_entry(held=claims)
    return entry


def with_note(entry: str, claim: cm.Claim, note: str) -> str:
    """*entry*, the element's own (``""``: none), with *note* after the
    ``Note`` of the first of its claims read from where *claim* was, else
    of *claim*, put after them. An entry of a library caller that is no claim
    becomes the caller's, with its words as the ``Note``."""
    if isinstance(entry, ClaimEntry):
        claims = list(entry.claims)
    else:
        words = entry.strip()
        claims = [caller_claim(claim.field, words)] if words else []
    for at, held in enumerate(claims):
        if _same_source(held, claim):
            claims[at] = _noted(held, note)
            return claims_entry(held=claims)
    return claims_entry(_noted(checked_claim(claim), note), held=claims)


def _noted(claim: cm.Claim, note: str) -> cm.Claim:
    """*claim* with *note* after the ``Note`` it has."""
    return replace(claim, note=", ".join(filter(None, (claim.note, note))))
