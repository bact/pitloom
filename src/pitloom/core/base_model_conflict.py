# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""Two sources of a model's base models compared: how many base models one
of them names alone, by the fold the assembler draws by, and the conflict
of the field ``base_model`` held for a difference, typed, with its
``conflict/1`` candidates (:data:`~pitloom.core.field_conflict.FieldConflict`).

The field holds a list, so several base models can stand
(:data:`~pitloom.core.claim.conflict.LIST_FIELDS`): one that stands alone
is ``selected``, several are ``coexisting``. Three differences are held:
:func:`union_conflict` (each source's stand, ``no-rule``),
:func:`caller_conflict` (a library caller's stand over the source's,
``source-order``) and :func:`match_conflict` (the declared one stands over
the one the weights match, ``basis-order``).

See also: :mod:`pitloom.enrich._readme_base_conflict` (a model card against
the model), :mod:`pitloom.core.base_model_caller` (a library caller against
the model's source), :mod:`pitloom.enrich.provenance_kit` (the weights) and
:mod:`pitloom.extract.remote._hub_base_models` (the conflict of the field
``base_model_relation``).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Final, TypeAlias

from pitloom.core import claim as cm
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import BASE_MODEL_FIELD, model_bases
from pitloom.core.claim.conflict import candidate_text
from pitloom.core.claim.entry import entry_claims
from pitloom.core.field_conflict import (
    ConflictCandidate,
    FieldConflict,
    UntypedConflict,
    candidate_role,
    claim_candidate,
    conflict_candidates,
    entry_role,
    held_conflict,
    record_of,
)

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

__all__ = [
    "EMPTY_LIST",
    "EMPTY_LIST_TYPE",
    "BaseStatement",
    "base_candidate",
    "caller_conflict",
    "claims_of_bases",
    "match_conflict",
    "one_sided",
    "union_conflict",
]

#: One statement of a source: a base model's text (``""``: that there is
#: none) and the claim of it.
BaseStatement: TypeAlias = "tuple[str, cm.Claim]"

#: The value and the ``value_type`` of the candidate whose source states
#: that there is no base model (``""`` in ``conflict/1``): an empty list,
#: which no base model's text is taken for.
EMPTY_LIST: Final = "[]"
EMPTY_LIST_TYPE: Final = "empty-list"


def claims_of_bases(entry: str, count: int) -> tuple[cm.Claim, ...] | None:
    """The claims of a ``base_model`` provenance *entry* of *count* base
    models, one of each in order (of none, the one of the statement that
    there is none); ``None`` when the entry is no claim or holds another
    number of them."""
    claims = entry_claims(entry) if isinstance(entry, cm.ClaimText) else None
    return claims if claims is not None and len(claims) == max(count, 1) else None


def base_candidate(value: str, claim: cm.Claim) -> ConflictCandidate:
    """The ``conflict/1`` candidate of the base model *value* (``""``: the
    statement that there is none) *claim* states, its ``role`` that of the
    claim's asserter."""
    return {
        "value": value,
        "role": candidate_role(claim.asserter),
        "source": cm.claim_string(claim),
    }


def _sides(
    indices: Sequence[int], first: Collection[int], second: Collection[int]
) -> set[bool]:
    """The sources that state one of the statements at *indices*: the first
    (``False``) and the second (``True``)."""
    found: set[bool] = set()
    if any(index in first for index in indices):
        found.add(False)
    if any(index in second for index in indices):
        found.add(True)
    return found


def one_sided(
    model: AiModelMetadata, first: Collection[int], second: Collection[int]
) -> tuple[int, set[int]]:
    """How many base models of *model*'s fold
    (:func:`~pitloom.core.base_models.model_bases`) one of two sources names
    alone, and the index of each statement of a base model only the first
    names; the first states the statements at *first*, the second those at
    *second* (one may be both's)."""
    bases = model_bases(model, own_name_key(model))
    named: list[set[bool]] = []
    for position, group in enumerate(bases.fold.groups):
        members = [*group.members]
        members += [m for m, at in bases.fold.shared if position in at]
        named.append(_sides([bases.stated[m][0] for m in members], first, second))
    first_only = {
        bases.stated[member][0]
        for sides, group in zip(named, bases.fold.groups, strict=True)
        if sides == {False}
        for member in group.members
    }
    return sum(len(sides) == 1 for sides in named), first_only


def _candidate(stated: BaseStatement, status: cm.CandidateStatus) -> cm.Candidate:
    """The candidate of the statement *stated*, with *status*."""
    value, claim = stated
    if value:
        return claim_candidate(BASE_MODEL_FIELD, claim, value, status)
    return claim_candidate(BASE_MODEL_FIELD, claim, EMPTY_LIST, status, EMPTY_LIST_TYPE)


def _passed(candidate: cm.Candidate) -> cm.Candidate:
    """*candidate* as one that gave way."""
    return replace(candidate, status=cm.PASSED_OVER, slot=None)


def _key(candidate: cm.Candidate) -> str:
    """What tells the statement of *candidate* from another's: all it
    writes but its status and the ``Note``, which says how one comparison
    counted it."""
    claim = replace(candidate.claim, note=None)
    return candidate_text(_passed(replace(candidate, claim=claim)))


def _base_conflict(
    stands: Iterable[cm.Candidate],
    gave_way: Iterable[cm.Candidate],
    rule: str,
    written: tuple[ConflictCandidate, ...],
) -> FieldConflict:
    """The conflict in which the candidates *stands* stand, ``selected``
    when one alone, else ``coexisting``, and those of *gave_way* that are
    none of them are ``passed-over`` by *rule* (``no-rule`` when there is
    none), each statement once (:func:`_key`), the first of it; *written*
    are its ``conflict/1`` candidates."""
    standing: dict[str, cm.Candidate] = {}
    for found in stands:
        standing.setdefault(_key(found), found)
    passed: dict[str, cm.Candidate] = {}
    for found in gave_way:
        if _key(found) not in standing:
            passed.setdefault(_key(found), _passed(found))
    status: cm.CandidateStatus = cm.SELECTED if len(standing) == 1 else cm.COEXISTING
    kept = [
        replace(found, status=status, slot=BASE_MODEL_FIELD)
        for found in standing.values()
    ]
    record = cm.ConflictRecord(
        field=BASE_MODEL_FIELD,
        candidates=(*kept, *passed.values()),
        rules=((BASE_MODEL_FIELD, rule if passed else cm.RULE_NO_RULE),),
    )
    return held_conflict(record, written)


def _agree(stated: Iterable[BaseStatement]) -> bool:
    """Whether no claim of *stated* states another value than the text it
    is the claim of: a candidate is never made to say another."""
    return all(claim.value in (None, value) for value, claim in stated)


def union_conflict(stated: Sequence[BaseStatement]) -> FieldConflict:
    """The conflict of two sources that name different base models, each of
    which stays linked: the statements *stated* of both, in order, each
    ``coexisting``, ``no-rule`` (ruled 2026-12-24, steps 8 and 9, question
    11)."""
    written = tuple(base_candidate(*one) for one in stated)
    if not _agree(stated):
        return UntypedConflict(written)
    stands = [_candidate(one, cm.COEXISTING) for one in stated]
    return _base_conflict(stands, (), cm.RULE_NO_RULE, written)


def match_conflict(
    base: str, claim: cm.Claim | None, entry: str, match: cm.Claim
) -> FieldConflict:
    """The conflict of the declared base model *base*, which stands, with
    the model the weights are found to share (*match*, the claim that names
    it): *claim* is the declared one's (``None``: its entry keeps no claim
    of each, so no record is typed) and *entry* what ``conflict/1`` writes
    of it. The rule is ``basis-order``, ``declared`` over ``detected``
    (ruled 2026-12-24, question 11); of a base model a caller's own claim
    states with another basis, ``source-order``."""
    matched = match.value or ""
    written = (
        ConflictCandidate(value=base, role=entry_role(entry), source=entry),
        base_candidate(matched, match),
    )
    if claim is None or not _agree([(base, claim)]):
        return UntypedConflict(written)
    declared = claim.basis == cm.DECLARED
    return _base_conflict(
        [_candidate((base, claim), cm.SELECTED)],
        [_candidate((matched, match), cm.PASSED_OVER)],
        cm.RULE_BASIS_ORDER if declared else cm.RULE_SOURCE_ORDER,
        written,
    )


def _written_key(candidate: ConflictCandidate) -> tuple[str, str]:
    """What tells the ``conflict/1`` *candidate* apart: its value and its
    source without the ``Note``, which says how one comparison counted it."""
    source = candidate["source"]
    parsed = cm.parse_claim_string(source, field=BASE_MODEL_FIELD)
    if not parsed.problems:
        source = cm.claim_string(replace(parsed.claim, note=None))
    return candidate["value"], source


def caller_conflict(
    held: Sequence[FieldConflict],
    callers: Sequence[BaseStatement],
    sources: Sequence[BaseStatement],
) -> FieldConflict:
    """The one conflict of a library caller's statements (*callers*), which
    stand and are first, with the candidates of each conflict *held*
    before, then those the source states (*sources*): each statement once,
    one held already with the ``Note`` it has there. What the caller does
    not state gave way to the caller, by ``source-order``, also a base
    model that stood in a conflict held before."""
    listed: dict[tuple[str, str], ConflictCandidate] = {}
    for one in (
        *(base_candidate(*stated) for stated in callers),
        *conflict_candidates(held),
        *(base_candidate(*stated) for stated in sources),
    ):
        listed.setdefault(_written_key(one), one)
    written = tuple(listed.values())
    records = [record for one in held if (record := record_of(one)) is not None]
    if len(records) < len(held) or not _agree((*callers, *sources)):
        return UntypedConflict(written)
    earlier = [found for record in records for found in record.candidates]
    return _base_conflict(
        [_candidate(one, cm.COEXISTING) for one in callers],
        [*earlier, *(_candidate(one, cm.PASSED_OVER) for one in sources)],
        cm.RULE_SOURCE_ORDER,
        written,
    )
