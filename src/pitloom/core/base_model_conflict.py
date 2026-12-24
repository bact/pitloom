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
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from functools import partial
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
    CARD_RELATION_UNAPPLIED_NOTES,
    ModelBases,
    base_relations,
    model_bases,
    related_words,
    stated_base_models,
)
from pitloom.core.claim.conflict import candidate_text
from pitloom.core.claim.entry import entry_claims
from pitloom.core.field_conflict import (
    ConflictCandidate,
    UntypedConflict,
    claim_candidate,
    conflict_candidates,
    held_conflict,
    record_of,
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


class BaseConflict(NamedTuple):
    """One conflict of *field* as the SBOM has it: its ``conflict/1``
    candidates (*written*) and its typed *record* (``None``: none can be
    made, or it is another one's)."""

    field: str
    written: list[ConflictCandidate]
    record: cm.ConflictRecord | None


class _NoRecord(Exception):
    """A statement a record needs has no claim of its own."""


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


def _agreeing(claim: cm.Claim) -> tuple[cm.Agreeing, ...]:
    """The source of *claim* as one that agrees; none for no source."""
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


class _Standing:
    """The statement *text* by *claim*, which stands in the SBOM, and the
    others that name the same (:meth:`add`)."""

    def __init__(self, text: str, claim: cm.Claim) -> None:
        self.text = text
        self._claim = claim
        self._compared: str | None = None
        self._agrees: list[cm.Agreeing] = []

    def add(self, one: BaseStatement) -> None:
        """Add the statement *one*: itself, with the ``Note`` a comparison
        gave it, or a source that agrees, listed once."""
        claim = _claim_of(one)
        if one.text == self.text and _bare(claim) == _bare(self._claim):
            self._compared = self._compared or claim.note
            return
        self._agrees += [a for a in _agreeing(claim) if a not in self._agrees]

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
    field: str,
    standing: Iterable[_Standing],
    passed: Iterable[tuple[str, cm.Claim]],
    written: list[ConflictCandidate],
) -> cm.ConflictRecord | None:
    """The record of *field* in which each of *standing* stands, ``selected``
    when alone, else ``coexisting``, and each of *passed* was passed over,
    each statement once; ``None``, with a ``DEBUG`` line, when it breaks a
    rule of a record."""
    stand: dict[str, cm.Candidate] = {}
    for one in standing:
        found = _candidate(field, one.text, one.claim, cm.COEXISTING)
        stand.setdefault(_key(found), found)
    gone: dict[str, cm.Candidate] = {}
    for text, claim in passed:
        found = _candidate(field, text, claim, cm.PASSED_OVER)
        gone.setdefault(_key(found), found)
    kept = list(stand.values())
    if len(kept) == 1:
        kept = [replace(kept[0], status=cm.SELECTED)]
    record = cm.ConflictRecord(
        field=field,
        candidates=(*kept, *gone.values()),
        rules=((field, _rule(kept, list(gone.values()))),),
    )
    return record_of(held_conflict(record, tuple(written)))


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
    placeholder) did;
    else ``source-order``."""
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
        self._keyed: dict[str, list[int]] = {}
        stated, fold = self.bases.stated, self.bases.fold
        for position, group in enumerate(fold.groups):
            self._exact.update(
                dict.fromkeys((stated[m][1] for m in group.members), (position,))
            )
            for key in group.identity.keys:
                self._keyed.setdefault(key, []).append(position)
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
        groups = self.bases.fold.groups
        near = {at for key in identity.keys for at in self._keyed.get(key, ())}
        return tuple(
            at for at in sorted(near) if same_base(identity, groups[at].identity)
        )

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


def _bases_record(
    held: Sequence[BaseStatement], linked: _Bases, written: list[ConflictCandidate]
) -> cm.ConflictRecord | None:
    """The record of ``base_model`` of the statements *held*: each base
    model *linked* stands, with the source of each other statement that
    names it; every other statement was passed over. One that there is none
    stands when the model links to none."""
    standing = linked.standing()
    passed: list[tuple[str, cm.Claim]] = []
    none: _Standing | None = None
    for one in held:
        strength = base_strength(one.text, one.detail)
        if strength is not Strength.REAL:
            text = one.text if strength is Strength.PLACEHOLDER else ""
            one = one._replace(text=text, claim=replace(_claim_of(one), value=None))
            claim = _claim_of(one)
            if text or standing:
                passed.append((text, claim if text else _noted(claim, NONE_NOTE)))
            elif none is None:
                none = _Standing("", claim)
            else:
                none.add(one)
        elif linked.is_own(one.text, one.detail):
            passed.append((one.text, _noted(_claim_of(one), OWN_BASE_NOTE)))
        elif named := linked.named_by(one.text, one.detail):
            for at in named:
                standing[at].add(one)
        else:
            passed.append((one.text, _claim_of(one)))
    return _record(
        BASE_MODEL_FIELD, standing if none is None else [none], passed, written
    )


def _card_relation_claim(model: AiModelMetadata) -> cm.Claim | None:
    """The one claim of *model*'s entry by which a card states a relation of
    a base model; ``None`` for none, and for several (a Hub card's and a
    local one's): a claim there does not say which word it states."""
    entry = model.provenance.get(BASE_MODEL_RELATION_FIELD)
    claims = entry_claims(entry) if isinstance(entry, cm.ClaimText) else None
    found = {
        _bare(claim): claim
        for claim in claims or ()
        if claim.source is not None
        and claim.source.kind == cm.KIND_CARD
        and claim.note not in CARD_RELATION_UNAPPLIED_NOTES
    }
    return next(iter(found.values())) if len(found) == 1 else None


def _relation_record(
    held: RelationStatements,
    linked: _Bases,
    at: int,
    written: list[ConflictCandidate],
) -> cm.ConflictRecord | None:
    """The record of ``base_model_relation`` of the Hub tags *held* of the
    base model at position *at*: each relation its relationship has stands,
    by the claim of the card that states it, else by the first tag's; every
    other tag agrees with one or was passed over."""
    model, bases = linked.model, linked.bases
    by_card = _card_relation_claim(model)
    of_cards = {word for word, _ in related_words(model, bases)[at]}
    tagged = {one.text: _claim_of(one) for one in reversed(held.statements)}
    standing: dict[str, _Standing] = {}
    for word in base_relations(model, bases).per_base[at].relations:
        claim = by_card if word in of_cards else tagged.get(word)
        if claim is None:
            raise _NoRecord
        standing[word] = _Standing(word, claim)
    passed: list[tuple[str, cm.Claim]] = []
    for one in held.statements:
        if one.text in standing:
            standing[one.text].add(one)
        else:
            passed.append((one.text, _claim_of(one)))
    return _record(BASE_MODEL_RELATION_FIELD, standing.values(), passed, written)


def _made(
    field: str, make: Callable[[], cm.ConflictRecord | None]
) -> cm.ConflictRecord | None:
    """The record of *field* that *make* makes; ``None``, with a ``DEBUG``
    line, when a statement it needs has no claim."""
    try:
        return make()
    except _NoRecord:
        log.debug("conflict of %s held untyped: a statement has no claim", field)
        return None


def base_model_conflicts(model: AiModelMetadata, own_key: str) -> list[BaseConflict]:
    """The conflicts of the statements *model* (settled, its name comparing
    as *own_key*) holds, each with its record: one of its base models, and
    one of its relation to each base model it links to. A relation held of
    a base model it links to no more has no record, and one held twice (of
    two spellings of a base model) has one."""
    if not (model.base_model_conflicts or model.base_model_relation_conflicts):
        return []
    found: list[BaseConflict] = []
    linked = _Bases(model, own_key)
    if held := model.base_model_conflicts:
        written = _all_written(held)
        record = _made(BASE_MODEL_FIELD, partial(_bases_record, held, linked, written))
        found.append(BaseConflict(BASE_MODEL_FIELD, written, record))
    recorded: set[int] = set()
    for tags in model.base_model_relation_conflicts:
        written, record = _all_written(tags.statements), None
        at = next(iter(linked.named_by(tags.base, None)), None)
        if at is not None and at not in recorded:
            recorded.add(at)
            record = _made(
                BASE_MODEL_RELATION_FIELD,
                partial(_relation_record, tags, linked, at, written),
            )
        found.append(BaseConflict(BASE_MODEL_RELATION_FIELD, written, record))
    return found


def _all_written(held: Iterable[BaseStatement]) -> list[ConflictCandidate]:
    """The ``conflict/1`` candidates of the statements *held*, each once."""
    return conflict_candidates([UntypedConflict(tuple(one.written for one in held))])
