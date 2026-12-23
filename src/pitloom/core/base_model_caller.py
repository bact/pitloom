# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""The base models a library caller states of a model: told apart from the
ones Pitloom read, each with the caller's claim (``sbom-author``,
``declared``), and the difference from the model's source recorded.

Pitloom marks the base models it read (:func:`mark_read`). A model whose
base models are others, or that has some with no claim, is a caller's:
:func:`settle_caller_bases` gives each its claim, through the mechanism of
every value the user gives a run
(:func:`~pitloom.core.invocation.caller_claim`), keeps the claim of each
one the source states too, and leaves out a placeholder
(:mod:`pitloom.core.base_model_words`). The caller's base models are the
ones drawn; what the source states instead is in the ``conflict/1`` record.

See also: :mod:`pitloom.core.base_model_conflict` (the comparison) and
:mod:`pitloom.enrich._readme_base_models` (a model card's, added after a
caller's).
"""

from __future__ import annotations

import dataclasses
import logging
from typing import TYPE_CHECKING, TypeVar

from pitloom.core import claim as cm
from pitloom.core.base_model_conflict import (
    base_candidate,
    claims_of_bases,
    one_sided,
)
from pitloom.core.base_model_display import ReadBases
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_model_words import StatedBase, say_no_base, settle_bases
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    BASE_MODEL_RELATION_FIELD,
    CARD_RELATION_UNAPPLIED_NOTES,
    RELATION_CONVERTED,
    base_models_entry,
    base_relations,
    model_bases,
    stated_base_models,
)
from pitloom.core.claim.entry import entry_claims
from pitloom.core.field_conflict import (
    ConflictCandidate,
    FieldConflict,
    UntypedConflict,
)
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    CALLER_BASES_DIFFER_LINE,
    MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
)

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

__all__ = ["mark_read", "settle_caller_bases", "with_caller_bases"]

log = logging.getLogger(__name__)

_Value = TypeVar("_Value")


def mark_read(model: AiModelMetadata) -> None:
    """Mark the base models *model* states as the ones Pitloom read (or has
    settled): any others are a library caller's. Nothing when it states
    none."""
    if model.base_models is None:
        return
    model.base_models_read = ReadBases(
        tuple(model.base_models),
        dict(model.base_model_details),
        dict(model.base_model_relations_at),
        model.provenance.get(BASE_MODEL_FIELD, ""),
    )


def _own_words(model: AiModelMetadata) -> str | None:
    """The caller's own words on where the base models of *model* are from:
    a provenance entry that is no claim (Pitloom writes none); ``None``
    when there is none."""
    entry = model.provenance.get(BASE_MODEL_FIELD, "")
    return None if isinstance(entry, cm.ClaimText) else entry.strip() or None


def _is_callers(model: AiModelMetadata) -> bool:
    """Whether *model* states base models, or that it has none, other than
    Pitloom read, or an entry of its own that holds no claim of each."""
    read = model.base_models_read
    if model.base_models is None:
        return bool(stated_base_models(model))
    if read is None or tuple(model.base_models) != read.texts:
        return True
    entry = model.provenance.get(BASE_MODEL_FIELD, "")
    return entry != read.entry and claims_of_bases(entry, len(read.texts)) is None


def with_caller_bases(model: AiModelMetadata) -> AiModelMetadata:
    """*model* with a library caller's base models settled
    (:func:`settle_caller_bases`), in a copy; *model* itself, unchanged,
    when they are the ones Pitloom read. The step of every assembler before
    it reads a model's base models."""
    if not _is_callers(model):
        return model
    settled = dataclasses.replace(model, provenance=dict(model.provenance))
    settle_caller_bases(settled)
    return settled


def _sources_index(texts: list[str], read: ReadBases | None) -> list[int | None]:
    """The index in *read* of each of *texts*, the first not taken of the
    same text; ``None`` for one the source does not state."""
    free: dict[str, list[int]] = {}
    for index, text in enumerate(read.texts if read else ()):
        free.setdefault(text, []).append(index)
    return [free[text].pop(0) if free.get(text) else None for text in texts]


def _moved(
    held: dict[int, _Value], at: list[int | None], old: dict[int, _Value] | None
) -> dict[int, _Value]:
    """What *held* states of each base model of a caller's list by its
    index: *held* itself when the caller changed it, else (it is still
    *old*, the reader's) moved to where the caller's list has each base
    model (*at*, its index in the reader's)."""
    if old is None or held != old:
        return held
    return {
        index: old[source]
        for index, source in enumerate(at)
        if source is not None and source in old
    }


def _claims(
    model: AiModelMetadata, at: list[int | None]
) -> tuple[list[cm.Claim], tuple[cm.Claim, ...]]:
    """The claim of each base model of a caller's list (*at*, its index in
    the source's; none: the claim that there is none) and of each the
    source states (none when Pitloom read none, or no claim of each): the
    caller's own claims, when it gave an entry that holds one of each; else
    the caller's (:func:`~pitloom.core.invocation.caller_claim`), with its
    own words as the ``Note``, or, when it gave none, the source's of one
    the source states too."""
    entry = model.provenance.get(BASE_MODEL_FIELD)
    read = model.base_models_read
    if entry is not None and (read is None or entry != read.entry):
        own = claims_of_bases(entry, len(at))
    else:
        own = None
    sources: tuple[cm.Claim, ...] = ()
    if read is not None:
        sources = claims_of_bases(read.entry, len(read.texts)) or ()
    if own is not None:
        return list(own), sources
    words = _own_words(model)
    caller = caller_claim(BASE_MODEL_FIELD, words)
    claims = [
        sources[source] if sources and words is None and source is not None else caller
        for source in at
    ]
    return claims or [caller], sources


def _candidate_key(candidate: ConflictCandidate) -> tuple[str, str]:
    """What tells *candidate* apart: its value and its source without the
    ``Note``, which says how one comparison counted it."""
    source = candidate["source"]
    parsed = cm.parse_claim_string(source, field=BASE_MODEL_FIELD)
    if not parsed.problems:
        source = cm.claim_string(dataclasses.replace(parsed.claim, note=None))
    return str(candidate["value"]), source


def _joined_conflicts(
    held: tuple[FieldConflict, ...],
    callers: list[ConflictCandidate],
    sources: list[ConflictCandidate],
) -> tuple[FieldConflict, ...]:
    """*held*, the conflicts of the base models, as one record with the
    difference of the *callers* candidates, which stand first, from the
    *sources*': each candidate once (:func:`_candidate_key`), one held
    already with the ``Note`` it has there."""
    listed: dict[tuple[str, str], ConflictCandidate] = {}
    earlier = [c for h in held if isinstance(h, UntypedConflict) for c in h.candidates]
    for candidate in [*callers, *earlier, *sources]:
        listed.setdefault(_candidate_key(candidate), candidate)
    typed = (h for h in held if not isinstance(h, UntypedConflict))
    return (*typed, UntypedConflict(tuple(listed.values())))


def _record_conflict(
    model: AiModelMetadata, claims: list[cm.Claim], sources: tuple[cm.Claim, ...]
) -> None:
    """Record, when they differ, the base models *model* states (one of
    *claims* each) against those its source states (*sources* each): one
    ``conflict/1`` record, the caller's first, and one ``WARNING:``."""
    read = model.base_models_read
    if read is None or not sources:
        return
    held = model.base_models or []
    count = len(held)
    both = dataclasses.replace(
        model,
        base_models=[*held, *read.texts],
        base_model_details={
            **model.base_model_details,
            **{count + at: detail for at, detail in read.details.items()},
        },
    )
    number, _ = one_sided(both, range(count), range(count, count + len(read.texts)))
    if not number:
        return
    model.base_model_conflicts = _joined_conflicts(
        model.base_model_conflicts,
        [base_candidate(*pair) for pair in zip(held or [""], claims, strict=True)],
        [
            base_candidate(*pair)
            for pair in zip(read.texts or [""], sources, strict=True)
        ],
    )
    emit(
        log,
        MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
        logging.WARNING,
        line=CALLER_BASES_DIFFER_LINE,
        file=model.shown_source,
        number=number,
    )


def _drop_relation_claims(model: AiModelMetadata) -> None:
    """Leave out of *model* each claim of a relation that is stated of no
    base model it still states: a model file's (``converted``) when none
    has that relation, a card's when none has another, a Hub tag's when no
    tag names one. A claim recorded of no base model stays."""
    entry = model.provenance.get(BASE_MODEL_RELATION_FIELD)
    held = entry_claims(entry) if isinstance(entry, cm.ClaimText) else None
    if not held:
        return
    words = set().union(*model.base_model_relations_at.values())
    related = base_relations(model, model_bases(model, own_name_key(model)))
    kept = []
    for claim in held:
        kind = None if claim.source is None else claim.source.kind
        if kind == cm.KIND_CARD:
            unapplied = claim.note in CARD_RELATION_UNAPPLIED_NOTES
            stated = unapplied or bool(words - {RELATION_CONVERTED})
        elif kind == cm.KIND_REGISTRY:
            stated = any(one.tag is not None for one in related.per_base)
        else:
            stated = RELATION_CONVERTED in words
        if stated:
            kept.append(claim)
    if len(kept) == len(held):
        return
    del model.provenance[BASE_MODEL_RELATION_FIELD]
    if kept:
        model.provenance[BASE_MODEL_RELATION_FIELD] = claims_entry(*kept)


def settle_caller_bases(model: AiModelMetadata) -> None:
    """Settle the base models a library caller states of *model*, in place;
    nothing when they are the ones Pitloom read (:func:`mark_read`). A
    placeholder is left out, one ``INFO:`` each; a list of nothing else
    states nothing, so the base models the source states stand (``None``:
    it states none); ``none`` beside no base model states that there is
    none. Each base model has its claim (:func:`_claims`), what the reader
    recorded beside one moves with it (the claim of a relation stated of a
    base model left out goes: :func:`_drop_relation_claims`), and a
    difference from the source is recorded (:func:`_record_conflict`)."""
    if not _is_callers(model):
        return
    texts = stated_base_models(model)
    read = model.base_models_read
    at = _sources_index(texts, read)
    details = _moved(
        model.base_model_details, at, None if read is None else read.details
    )
    relations = _moved(
        model.base_model_relations_at, at, None if read is None else read.relations
    )
    claims, sources = _claims(model, at)
    # The location of each statement: its index in the caller's list.
    settled = settle_bases(
        StatedBase(text, str(index), details.get(index))
        for index, text in enumerate(texts)
    )
    say_no_base(log, settled, model.shown_source)
    if texts and not settled.named and settled.none is None:
        # Placeholders and blanks only: the caller states nothing.
        model.base_models = None if read is None else list(read.texts)
        model.base_model_details = {} if read is None else dict(read.details)
        model.base_model_relations_at = {} if read is None else dict(read.relations)
        model.provenance.pop(BASE_MODEL_FIELD, None)
        if read is not None and read.entry:
            model.provenance[BASE_MODEL_FIELD] = read.entry
        return
    kept = [int(str(base.location)) for base in settled.named]
    model.base_models = [texts[index] for index in kept]
    model.base_model_details = {
        new: details[old] for new, old in enumerate(kept) if old in details
    }
    model.base_model_relations_at = {
        new: relations[old] for new, old in enumerate(kept) if old in relations
    }
    if settled.none is not None:
        kept = [int(str(settled.none.location))]
    if texts:
        claims = [claims[index] for index in kept]
    entry = model.provenance.get(BASE_MODEL_FIELD, "")
    if claims_of_bases(entry, len(model.base_models)) != tuple(claims):
        model.provenance[BASE_MODEL_FIELD] = base_models_entry(claims, cut=False)
    if read is not None:
        _drop_relation_claims(model)
    _record_conflict(model, claims, sources)
    mark_read(model)
