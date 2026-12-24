# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict of a project-metadata field as the SBOM writes it
(``conflict/2``): its record, and the rule that settled it on the element's
own entry of the field.

What is held (:mod:`pitloom.core.field_conflict`) says which candidate
stands and by which rule. As written, the claim that stands names that
rule itself, in the record (:func:`written_record`) and in the main
package's entry (:func:`with_rule`) alike, so a reader of either sees one
claim.

See also: :mod:`pitloom.assemble.spdx3._document_conflicts` (the
Annotations), :mod:`pitloom.assemble.spdx3._main_package_provenance` (the
entries) and :mod:`pitloom.core.claim.conflict` (the statement).
"""

from __future__ import annotations

from dataclasses import replace

from pitloom.core import claim as cm
from pitloom.core.claim.conflict import ordered_conflict
from pitloom.core.claim.entry import ClaimEntry, LegacyEntry
from pitloom.core.field_conflict import FieldConflict, record_of
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.provenance import provenance_segment

__all__ = ["with_rule", "written_record"]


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
    stands names the rule of its slot, unless it has a rule of its own."""
    claim, slot = candidate.claim, candidate.slot
    if slot is None or claim.rule is not None:
        return candidate
    return replace(candidate, claim=replace(claim, rule=rules.get(slot)))


def written_record(conflict: FieldConflict, field: str) -> cm.ConflictRecord | None:
    """The record of *conflict* to write, of the field the SBOM names
    *field* (``author`` for the reader's ``authors``): its candidates in the
    one order of :func:`~pitloom.core.claim.conflict.ordered_conflict`,
    whatever order they were met in, the one that stands with its rule.
    ``None`` when *conflict* holds no typed record, or one that breaks a
    rule of :func:`~pitloom.core.claim.conflict_problems` (a caller's own)."""
    held = record_of(conflict)
    if held is None:
        return None
    if held.field != field:
        held = _renamed(held, field)
    rules = dict(held.rules)
    found = tuple(_named(one, rules) for one in held.candidates)
    record = ordered_conflict(replace(held, candidates=found))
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
                *(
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
