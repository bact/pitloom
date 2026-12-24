# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""The conflicts of a model's base models and of its relation to each: the
typed record of what became of the statements held
(:mod:`pitloom.core.base_model_statements`).

:func:`base_model_conflicts` derives each record once, when every source is
met, from what the SBOM links by: the fold of the model's base models
(:func:`~pitloom.core.base_models.model_bases`) and the relations of each
(:func:`~pitloom.core.base_models.base_relations`). So a record never says
of a base model what its relationship does not. An SBOM has the
``conflict/1`` candidates of the statements.

See also: :mod:`pitloom.assemble.spdx3._ai_weight_match` (which writes them)
and :mod:`pitloom.core.claim.conflict` (the record).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from dataclasses import replace
from typing import TYPE_CHECKING, Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.base_model_display import (
    BaseDetail,
    base_identity,
    same_base,
    statement_is_own,
)
from pitloom.core.base_model_statements import (
    BaseStatement,
    RelationStatements,
    claims_of_bases,
)
from pitloom.core.base_model_words import base_strength
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    BASE_MODEL_RELATION_FIELD,
    ModelBases,
    base_relations,
    model_bases,
    stated_base_models,
)
from pitloom.core.claim.conflict import candidate_text
from pitloom.core.field_conflict import (
    ConflictCandidate,
    UntypedConflict,
    agreeing_of,
    claim_candidate,
    conflict_candidates,
)
from pitloom.core.value_strength import Strength

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

__all__ = ["BaseConflict", "base_model_conflicts"]

log = logging.getLogger(__name__)

#: The value and the ``value_type`` of the candidate whose source states
#: that there is no base model (``""`` in ``conflict/1``): an empty list,
#: which no base model's text is taken for.
EMPTY_LIST: Final = "[]"
EMPTY_LIST_TYPE: Final = "empty-list"
#: The rule by which a statement that there is no base model gave way to a
#: base model another source states.
RULE_NONE_GAVE_WAY: Final = cm.RULE_STRENGTH
#: The ``Note`` of such a statement, and of one naming the model itself.
NONE_NOTE: Final = "states that there is no base model, beside a linked one"
OWN_BASE_NOTE: Final = "names the model itself, never its own base model"

#: The ``DEBUG`` line that says a conflict has no record, and why.
_NO_RECORD: Final = "conflict of %s has no record: %s"


class BaseConflict(NamedTuple):
    """One conflict of *field* as the SBOM has it: its ``conflict/1``
    candidates (*written*) and its typed *record* (``None``: none can be
    made, or it is another one's)."""

    field: str
    written: list[ConflictCandidate]
    record: cm.ConflictRecord | None


class _NoRecord(Exception):
    """No record can be made: a statement it needs has no claim."""


def _claim_of(one: BaseStatement) -> cm.Claim:
    """The claim of the statement *one*; one that states another value is
    never made to say this one."""
    if one.claim is None or one.claim.value not in (None, one.text):
        raise _NoRecord
    return one.claim


def _noted(claim: cm.Claim, note: str) -> cm.Claim:
    """*claim* with *note* after the ``Note`` it has."""
    return replace(claim, note=f"{claim.note}, {note}" if claim.note else note)


def _bare(claim: cm.Claim) -> cm.Claim:
    """What tells *claim* from another of the same value: not the ``Note``
    of a comparison, the ``Change`` that says a list was cut at it, nor
    who agrees."""
    return replace(claim, value=None, note=None, change=None, agrees=())


class _Standing:
    """The statement *text* by *claim*, which stands in the SBOM, and the
    others that name the same (:meth:`add`)."""

    def __init__(self, text: str, claim: cm.Claim) -> None:
        self.text = text
        self._claim = claim
        self._compared: str | None = None
        self._agrees = list(claim.agrees)

    def add(self, text: str, claim: cm.Claim) -> None:
        """Add the statement *text* by *claim*: itself, with the ``Note`` a
        comparison gave it, or a source that agrees."""
        if text == self.text and _bare(claim) == _bare(self._claim):
            self._compared = self._compared or claim.note
        else:
            self.agree(agreeing_of(claim))
        self.agree(claim.agrees)

    def agree(self, others: Iterable[cm.Agreeing]) -> None:
        """Add *others* to those that agree, each listed once."""
        self._agrees += [one for one in others if one not in self._agrees]

    @property
    def claim(self) -> cm.Claim:
        """The claim, with those that agree: with none, also with the
        ``Note`` of the comparison (that one source alone states it)."""
        note = self._claim.note or (None if self._agrees else self._compared)
        return replace(self._claim, note=note, agrees=tuple(self._agrees))


def _candidate(
    field: str, text: str, claim: cm.Claim, status: cm.CandidateStatus
) -> cm.Candidate:
    """The candidate of *field* that states *text*, ``""`` as the empty
    list."""
    if text:
        return claim_candidate(field, claim, text, status)
    return claim_candidate(field, claim, EMPTY_LIST, status, EMPTY_LIST_TYPE)


def _key(candidate: cm.Candidate) -> str:
    """What tells the statement of *candidate* from another's: all it
    writes of its source and value."""
    value = candidate.claim.value
    claim = replace(_bare(candidate.claim), value=value)
    return candidate_text(replace(candidate, claim=claim))


def _record(
    field: str, standing: Iterable[_Standing], passed: Iterable[tuple[str, cm.Claim]]
) -> cm.ConflictRecord | None:
    """The record of *field* in which each of *standing* stands, ``selected``
    when alone, else ``coexisting``, and each of *passed* was passed over,
    each statement once: of two that stand and are written alike, the first,
    with those that agree with either. ``None``, with a ``DEBUG`` line, when
    it breaks a rule of a record."""
    stand: dict[str, _Standing] = {}
    for one in standing:
        key = _key(_candidate(field, one.text, one.claim, cm.COEXISTING))
        stand.setdefault(key, one).agree(one.claim.agrees)
    gone: dict[str, cm.Candidate] = {}
    for text, claim in passed:
        found = _candidate(field, text, claim, cm.PASSED_OVER)
        gone.setdefault(_key(found), found)
    status: cm.CandidateStatus = cm.COEXISTING if len(stand) > 1 else cm.SELECTED
    kept = [_candidate(field, one.text, one.claim, status) for one in stand.values()]
    record = cm.ConflictRecord(
        field=field,
        candidates=(*kept, *gone.values()),
        rules=((field, _rule(kept, list(gone.values()))),),
    )
    if problems := cm.conflict_problems(record):
        codes = sorted({found.code for found in problems})
        log.debug(_NO_RECORD, field, f"it breaks {', '.join(codes)}")
        return None
    return record


def _states_no_base(candidate: cm.Candidate) -> bool:
    """Whether *candidate* states that there is no base model, or a
    placeholder."""
    if candidate.value_type == EMPTY_LIST_TYPE:
        return True
    return base_strength(candidate.claim.value or "", None) is Strength.PLACEHOLDER


def _rule(kept: list[cm.Candidate], gone: list[cm.Candidate]) -> str:
    """The rule by which the candidates *kept* stand over those of *gone*:
    ``no-rule`` when there are none of either (the slot is empty, or each
    stands); ``basis-order`` when a detected one gave way to a declared one;
    :data:`RULE_NONE_GAVE_WAY` when only statements of no base model (or a
    placeholder) did; else ``source-order``."""
    if not kept or not gone:
        return cm.RULE_NO_RULE
    if any(c.claim.basis == cm.DETECTED for c in gone) and any(
        c.claim.basis == cm.DECLARED for c in kept
    ):
        return cm.RULE_BASIS_ORDER
    if all(_states_no_base(c) for c in gone):
        return RULE_NONE_GAVE_WAY
    return cm.RULE_SOURCE_ORDER


class _Bases:
    """The base models *model*, whose name compares as *own_key*, links to
    (:attr:`bases`), and which of them a statement names."""

    def __init__(self, model: AiModelMetadata, own_key: str) -> None:
        self.model = model
        self.own_key = own_key
        self.bases: ModelBases = model_bases(model, own_key)
        self._exact: dict[tuple[str, BaseDetail | None], tuple[int, ...]] = {}
        stated, fold = self.bases.stated, self.bases.fold
        for position, group in enumerate(fold.groups):
            self._exact.update(
                dict.fromkeys((stated[m][1] for m in group.members), (position,))
            )
        self._exact.update((stated[member][1], at) for member, at in fold.shared)

    def is_own(self, text: str, detail: BaseDetail | None) -> bool:
        """Whether the statement *text* names the model itself."""
        return statement_is_own(self.own_key, text.strip(), detail)

    def named_by(self, text: str, detail: BaseDetail | None) -> tuple[int, ...]:
        """The position of each base model the statement *text* names, as
        the fold has it, else by the identity of each
        (:func:`~pitloom.core.base_model_display.same_base`)."""
        statement = (text.strip(), detail)
        if statement in self._exact:
            return self._exact[statement]
        identity = base_identity(*statement)
        groups = enumerate(self.bases.fold.groups)
        return tuple(at for at, one in groups if same_base(identity, one.identity))

    def standing(self) -> list[_Standing]:
        """The first statement of each base model linked to, with its claim
        of the model's entry."""
        groups = self.bases.fold.groups
        if not groups:
            return []
        texts = stated_base_models(self.model)
        entry = self.model.provenance.get(BASE_MODEL_FIELD, "")
        claims = claims_of_bases(entry, len(texts))
        if claims is None:
            raise _NoRecord
        first = [self.bases.stated[group.members[0]][0] for group in groups]
        return [_Standing(texts[index], claims[index]) for index in first]


def _bases_record(linked: _Bases) -> cm.ConflictRecord | None:
    """The record of ``base_model`` of the statements held: each base model
    *linked* stands, with the source of each other statement that names it;
    every other statement was passed over. One that there is none stands
    when the model links to none."""
    standing = linked.standing()
    passed: list[tuple[str, cm.Claim]] = []
    none: list[_Standing] = []
    for one in linked.model.base_model_conflicts:
        claim = _claim_of(one)
        strength = base_strength(one.text, one.detail)
        if strength in (None, Strength.NONE):  # "" or "none"
            if standing:
                passed.append(("", _noted(claim, NONE_NOTE)))
            else:
                none = none or [_Standing("", claim)]
                none[0].add("", claim)
        elif linked.is_own(one.text, one.detail):
            passed.append((one.text, _noted(claim, OWN_BASE_NOTE)))
        elif strength is Strength.REAL and (
            named := linked.named_by(one.text, one.detail)
        ):
            for at in named:
                standing[at].add(one.text, claim)
        else:
            passed.append((one.text, claim))
    return _record(BASE_MODEL_FIELD, standing or none, passed)


def _relation_record(
    linked: _Bases, held: RelationStatements, at: int
) -> cm.ConflictRecord | None:
    """The record of ``base_model_relation`` of the Hub tags *held* of the
    base model at position *at*: each relation its relationship has stands,
    by the first statement of it, a card's before a tag's; every other
    statement agrees with one or was passed over. None when a relation is
    of another (a library caller, a model file)."""
    stated = [
        one
        for card in linked.model.base_model_card_relations
        if at in linked.named_by(card.base, None)
        for one in card.statements
    ]
    stated += held.statements
    standing: dict[str, _Standing] = {}
    for word in base_relations(linked.model, linked.bases).per_base[at].relations:
        first = next((one for one in stated if one.text == word), None)
        if first is None:
            raise _NoRecord
        standing[word] = _Standing(word, _claim_of(first))
    passed: list[tuple[str, cm.Claim]] = []
    for one in stated:
        if one.text in standing:
            standing[one.text].add(one.text, _claim_of(one))
        else:
            passed.append((one.text, _claim_of(one)))
    return _record(BASE_MODEL_RELATION_FIELD, standing.values(), passed)


def _conflict(
    field: str,
    held: Iterable[BaseStatement],
    make: Callable[..., cm.ConflictRecord | None],
    *args: object,
) -> BaseConflict:
    """The conflict of *field* of the statements *held*, with the record
    *make* makes of *args*; with none, and a ``DEBUG`` line, when a statement
    has no claim."""
    try:
        record = make(*args)
    except _NoRecord:
        log.debug(_NO_RECORD, field, "a statement has no claim")
        record = None
    return BaseConflict(field, _all_written(held), record)


def base_model_conflicts(model: AiModelMetadata, own_key: str) -> list[BaseConflict]:
    """The conflicts of the statements *model* (settled, its name comparing
    as *own_key*) holds, each with its record: one of its base models, and
    one of its relation to each base model it links to. A relation held of
    a base model it does not link to has no record, and one held twice (of
    two spellings of a base model) has one."""
    if not (model.base_model_conflicts or model.base_model_relation_conflicts):
        return []
    found: list[BaseConflict] = []
    linked = _Bases(model, own_key)
    if held := model.base_model_conflicts:
        found.append(_conflict(BASE_MODEL_FIELD, held, _bases_record, linked))
    recorded: set[int | None] = {None}
    for tags in model.base_model_relation_conflicts:
        field, statements = BASE_MODEL_RELATION_FIELD, tags.statements
        at = next(iter(linked.named_by(tags.base, None)), None)
        if at in recorded:
            found.append(BaseConflict(field, _all_written(statements), None))
            continue
        recorded.add(at)
        found.append(_conflict(field, statements, _relation_record, linked, tags, at))
    return found


def _all_written(held: Iterable[BaseStatement]) -> list[ConflictCandidate]:
    """The ``conflict/1`` candidates of the statements *held*, each once."""
    return conflict_candidates([UntypedConflict(tuple(one.written for one in held))])
