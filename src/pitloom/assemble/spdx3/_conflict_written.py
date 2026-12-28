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
from itertools import chain

from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_record
from pitloom.core.claim.conflict import ordered_conflict
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.field_conflict import FieldConflict, record_of
from pitloom.core.invalid_claim import caller_entry
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry

__all__ = [
    "StandingRules",
    "as_written",
    "with_agrees",
    "with_note",
    "with_rule",
    "written_record",
]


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


#: A source with none of its locations, and one of them.
_Place = tuple[cm.SourceRef, str | None]


def _places(source: cm.SourceRef) -> list[_Place]:
    """*source* by each of its locations."""
    file = replace(source, location=None)
    return [(file, one) for one in _locations(source)]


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


# pylint: disable-next=too-few-public-methods
class StandingRules:
    """The rule that each claim that stands in *record*, the conflict record
    of one field, stands by, for the entries of its elements."""

    def __init__(self, record: cm.ConflictRecord) -> None:
        self._stands: dict[_Place, list[tuple[int, cm.Claim]]] = {}
        met: set[cm.SourceRef] = set()
        for place, found in enumerate(record.candidates):
            stands = found.claim
            if found.slot is None or stands.rule is None or stands.source is None:
                continue
            # the first of one source is the one that names its rule
            if stands.source in met:
                continue
            met.add(stands.source)
            key = min(_places(stands.source), key=str)
            self._stands.setdefault(key, []).append((place, stands))

    def _rule_of(self, claim: cm.Claim) -> str | None:
        """The rule of the first that *claim* is read from where it was."""
        if claim.source is None:
            return None
        near = (self._stands.get(key, ()) for key in _places(claim.source))
        found = (one for one in chain(*near) if _same_source(claim, one[1]))
        first = min(found, key=lambda one: one[0], default=None)
        return None if first is None else first[1].rule

    def named_in(self, entry: str) -> str:
        """*entry*, the element's own, its claims that stand in the record
        naming the rule they stand by; as it is when it is not of claims.
        One that names a rule already keeps it."""
        if not self._stands or not isinstance(entry, ClaimEntry):
            return entry
        return claims_entry(
            held=(
                claim
                if claim.rule is not None
                else replace(claim, rule=self._rule_of(claim))
                for claim in entry.claims
            )
        )


def with_rule(entry: str, record: cm.ConflictRecord) -> str:
    """*entry* with the rules of *record* (:class:`StandingRules`)."""
    return StandingRules(record).named_in(entry)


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
    return caller_entry(_noted(claim, note), held=claims)


def _noted(claim: cm.Claim, note: str) -> cm.Claim:
    """*claim* with *note* after the ``Note`` it has."""
    return replace(claim, note=", ".join(filter(None, (claim.note, note))))
