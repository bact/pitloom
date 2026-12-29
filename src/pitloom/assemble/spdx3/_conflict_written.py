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

import logging
from dataclasses import replace
from itertools import chain
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_record
from pitloom.core.claim.conflict import ordered_conflict
from pitloom.core.field_conflict import FieldConflict, broken_rules, record_of
from pitloom.core.invalid_claim import caller_entry, given_claims
from pitloom.core.legacy_entry import claims_entry
from pitloom.messages import emit
from pitloom.messages.claims import CLAIM_INVALID_RECORD

__all__ = [
    "StandingRules",
    "as_written",
    "record_to_write",
    "with_agrees",
    "with_note",
    "with_rule",
    "written_record",
]

log = logging.getLogger(__name__)

#: The word for a conflict one of whose sides is no one claim, so that no
#: record can be made of it.
_NOT_ONE_CLAIM: Final = "not-one-claim"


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


def _of_field(held: cm.ConflictRecord, field: str) -> cm.ConflictRecord:
    return held if held.field == field else _renamed(held, field)


def written_record(conflict: FieldConflict, field: str) -> cm.ConflictRecord | None:
    """The record of *conflict* to write, of the field the SBOM names
    *field* (``author`` for the reader's ``authors``), :func:`as_written`.
    ``None`` when *conflict* holds no typed record, or one that breaks a
    rule of :func:`~pitloom.core.claim.conflict_problems` (a caller's own)."""
    held = record_of(conflict)
    if held is None:
        return None
    record = as_written(kept_record(_of_field(held, field)))
    return None if cm.conflict_problems(record) else record


def record_to_write(
    conflict: FieldConflict, field: str, package: str
) -> cm.ConflictRecord | None:
    """:func:`written_record` of *conflict*, of *package*; with one
    ``WARNING:`` (``claim-invalid/record``) when there is none, what a
    library caller gave making no whole record."""
    record = written_record(conflict, field)
    if record is None:
        held = record_of(conflict)
        emit(
            log,
            CLAIM_INVALID_RECORD,
            logging.WARNING,
            package=package,
            claim_field=field,
            broken_rules=_NOT_ONE_CLAIM
            if held is None
            else broken_rules(as_written(kept_record(_of_field(held, field)))),
        )
    return record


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
        self._field = record.field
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
        claims = _claims_of(entry, self._field) if self._stands else ()
        ruled = tuple(
            claim
            if claim.rule is not None
            else replace(claim, rule=self._rule_of(claim))
            for claim in claims
        )
        return entry if ruled == claims else claims_entry(held=ruled)


def _claims_of(entry: str, field: str) -> tuple[cm.Claim, ...]:
    """The claims of *entry*, of *field*, given as a claim string too; none of
    the mark of a stand-in."""
    return given_claims(entry, field) if isinstance(entry, cm.ClaimText) else ()


def with_rule(entry: str, record: cm.ConflictRecord) -> str:
    """*entry* with the rules of *record* (:class:`StandingRules`)."""
    return StandingRules(record).named_in(entry)


def with_agrees(entry: str, claim: cm.Claim) -> str:
    """*entry*, the element's own, with those that agree with *claim*, the
    claim of the one value left of a conflict, on the first of its claims
    read from where *claim* was; as it is when it holds no such claim."""
    claims = list(_claims_of(entry, claim.field))
    for at, held in enumerate(claims):
        if _same_source(held, claim):
            claims[at] = replace(held, agrees=claim.agrees)
            return claims_entry(held=claims)
    return entry


def with_note(entry: str, claim: cm.Claim, note: str) -> str:
    """*entry*, the element's own (``""``: none), with *note* after the
    ``Note`` of the first of its claims read from where *claim* was, else
    of *claim*, put after them."""
    claims = list(given_claims(entry, claim.field))
    for at, held in enumerate(claims):
        if _same_source(held, claim):
            claims[at] = _noted(held, note)
            return claims_entry(held=claims)
    return caller_entry(_noted(claim, note), held=claims)


def _noted(claim: cm.Claim, note: str) -> cm.Claim:
    """*claim* with *note* after the ``Note`` it has."""
    return replace(claim, note=", ".join(filter(None, (claim.note, note))))
