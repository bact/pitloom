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
ones drawn; what the source states instead is in the conflict record.

See also: :mod:`pitloom.core.base_model_statements` (the comparison),
:mod:`pitloom.core.base_model_caller_relations` (a caller's relations) and
:mod:`pitloom.enrich._readme_base_models` (a model card's, added after a
caller's).
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Sequence
from typing import TYPE_CHECKING, TypeVar

from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_agrees
from pitloom.core.base_model_caller_relations import (
    callers_relations,
    drop_relation_claims,
    hold_file_relations,
    settle_relations,
)
from pitloom.core.base_model_display import ReadBases
from pitloom.core.base_model_statements import (
    BaseStatement,
    claims_of_bases,
    one_sided,
    with_caller_statements,
)
from pitloom.core.base_model_words import StatedBase, say_no_base, settle_bases
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    BASE_MODEL_RELATION_FIELD,
    stated_base_models,
)
from pitloom.core.invalid_claim import caller_entry, given_claims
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
        model.provenance.get(BASE_MODEL_RELATION_FIELD, ""),
    )


def _is_callers(model: AiModelMetadata) -> bool:
    """Whether *model* states base models, or that it has none, other than
    Pitloom read, or an entry of its own that holds no claim of each."""
    read = model.base_models_read
    if model.base_models is None:
        return read is not None or bool(stated_base_models(model))
    if read is None or tuple(model.base_models) != read.texts:
        return True
    if callers_relations(model):
        return True
    entry = model.provenance.get(BASE_MODEL_FIELD, "")
    if entry == read.entry:
        return False
    claims = claims_of_bases(entry, len(read.texts))
    return claims is None or any(
        claim.value not in (None, text)
        for claim, text in zip(claims, read.texts or [""], strict=True)
    )


def _of_texts(
    claims: Sequence[cm.Claim], texts: Sequence[str], file: str
) -> tuple[cm.Claim, ...]:
    """The caller's *claims* of the base models *texts* (none: of the
    statement that there is none), one whose ``Value`` is not its base
    model's text as the caller's claim of that text
    (:func:`~pitloom.core.invocation.caller_claim`), its own as the
    ``Note``, less each bad entry of ``agrees`` (said, naming *file*)."""
    return tuple(
        claim
        if claim.value in (None, text)
        else caller_claim(BASE_MODEL_FIELD, cm.claim_string(kept_agrees(claim, file)))
        for claim, text in zip(claims, texts or [""], strict=True)
    )


def _claims_of_texts(
    entry: str, texts: Sequence[str], others: Sequence[cm.Claim]
) -> Sequence[cm.Claim] | None:
    """The claims of the caller's *entry*, one of each of the base models
    *texts*; ``None`` when it holds another number of them. One claim for
    several, all :func:`~pitloom.core.claim.claim_text` can give, is of the
    base model its ``Value`` names, the others with the claims *others* give
    them; with no ``Value``, or one that names none, of each."""
    own = claims_of_bases(entry, len(texts))
    if own is not None:
        return own
    claims = given_claims(entry, BASE_MODEL_FIELD)
    if len(claims) != 1:
        return None
    (claim,) = claims
    if claim.value not in texts:
        return claims * len(texts)
    return [
        claim if text == claim.value else other
        for text, other in zip(texts, others, strict=True)
    ]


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
    model: AiModelMetadata, texts: list[str], at: list[int | None]
) -> tuple[list[cm.Claim], tuple[cm.Claim, ...]]:
    """The claim of each base model of a caller's list (*texts*; *at*, the
    index of each in the source's; none: the claim that there is none) and of each the
    source states (none when Pitloom read none, or no claim of each): the
    caller's own claims (:func:`_of_texts`), when it gave an entry that
    holds one of each, or one for all (:func:`_claims_of_texts`); else
    the source's of one the source states too, and the caller's
    (:func:`~pitloom.core.invocation.caller_claim`) of any other."""
    entry = model.provenance.get(BASE_MODEL_FIELD)
    read = model.base_models_read
    sources: tuple[cm.Claim, ...] = ()
    if read is not None:
        sources = claims_of_bases(read.entry, len(read.texts)) or ()
    caller = caller_claim(BASE_MODEL_FIELD)
    claims = [
        sources[source] if sources and source is not None else caller for source in at
    ]
    if entry is not None and (read is None or entry != read.entry):
        own = _claims_of_texts(entry, texts, claims)
        if own is not None:
            return list(_of_texts(own, texts, model.shown_source)), sources
    return claims or [caller], sources


def _write_entry(model: AiModelMetadata, claims: list[cm.Claim]) -> list[cm.Claim]:
    """Make *claims*, one of each base model, the entry of *model*, unless
    it holds them already; return them less each bad entry of ``agrees``. An
    entry kept but for such an entry is not checked again: a claim of it
    that breaks another rule stays as the caller gave it.

    Raises:
        pitloom.messages.CodedValueError: The entry is written anew and a
            claim breaks a rule (``claim-invalid/entry``)."""
    file = model.shown_source
    sound = [kept_agrees(claim, file) for claim in claims]
    entry = model.provenance.get(BASE_MODEL_FIELD, "")
    held = claims_of_bases(entry, len(model.base_models or []))
    if held != tuple(claims):
        model.provenance[BASE_MODEL_FIELD] = caller_entry(*claims, file=file)
    elif sound != claims:
        model.provenance[BASE_MODEL_FIELD] = claims_entry(held=sound)
    return sound


def _record_conflict(
    model: AiModelMetadata, claims: list[cm.Claim], sources: tuple[cm.Claim, ...]
) -> None:
    """Record, when they differ, the base models *model* states (one of
    *claims* each) against those its source states (*sources* each): both
    held with the statements held before
    (:func:`~pitloom.core.base_model_statements.with_caller_statements`), the
    caller's first, and one ``WARNING:``. Of a list that only leaves out
    some of the source's, each base model has the caller's claim beside the
    source's: it says who passed over the others."""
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
    # A list that only leaves some out: each it keeps has the source's claim.
    shortened = all(claim in sources for claim in claims)
    caller = (caller_claim(BASE_MODEL_FIELD),) if shortened else ()
    model.base_model_conflicts = with_caller_statements(
        model.base_model_conflicts,
        [
            BaseStatement(text, one, model.base_model_details.get(at))
            for at, (text, claim) in enumerate(zip(held or [""], claims, strict=True))
            for one in (claim, *caller)
        ],
        [
            BaseStatement(text, claim, read.details.get(at))
            for at, (text, claim) in enumerate(
                zip(read.texts or [""], sources, strict=True)
            )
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


def _unset(model: AiModelMetadata, read: ReadBases) -> None:
    """Leave out of *model*, whose caller unset its base models, what was
    *read* beside them: their claims, details and relations, but for what
    the caller changed. *read* itself stays, to hold a list the caller sets
    later against."""
    if model.provenance.get(BASE_MODEL_FIELD) == read.entry:
        del model.provenance[BASE_MODEL_FIELD]
    if model.base_model_details == read.details:
        model.base_model_details = {}
    if model.base_model_relations_at == read.relations:
        model.base_model_relations_at = {}
    drop_relation_claims(model)


def _as_read(model: AiModelMetadata, read: ReadBases | None) -> None:
    """Give *model* the base models that were *read* (``None``: none), with
    their details, relations and claims."""
    model.base_models = None if read is None else list(read.texts)
    model.base_model_details = {} if read is None else dict(read.details)
    model.base_model_relations_at = {} if read is None else dict(read.relations)
    model.provenance.pop(BASE_MODEL_FIELD, None)
    if read is not None and read.entry:
        model.provenance[BASE_MODEL_FIELD] = read.entry


def settle_caller_bases(model: AiModelMetadata) -> None:
    """Settle the base models a library caller states of *model*, in place;
    nothing when they are the ones Pitloom read (:func:`mark_read`). A list
    unset (``None``) states nothing, and what was read beside it goes
    (:func:`_unset`). A placeholder is left out, one ``INFO:`` each; a list
    of nothing else states nothing, so the base models the source states
    stand; ``none`` beside no base model states that there is none. Each
    base model has its claim (:func:`_claims`), what the reader recorded
    beside one moves with it (the claim of a relation stated of a base model
    left out goes: :func:`drop_relation_claims`), and a difference from the
    source is recorded (:func:`_record_conflict`). A relation the caller
    states has its claim too (:func:`settle_relations`)."""
    if not _is_callers(model):
        return
    texts = stated_base_models(model)
    read = model.base_models_read
    if model.base_models is None and read is not None and not texts:
        _unset(model, read)
        return
    at = _sources_index(texts, read)
    details = _moved(
        model.base_model_details, at, None if read is None else read.details
    )
    relations = _moved(
        model.base_model_relations_at, at, None if read is None else read.relations
    )
    claims, sources = _claims(model, texts, at)
    # The location of each statement: its index in the caller's list.
    settled = settle_bases(
        StatedBase(text, str(index), details.get(index))
        for index, text in enumerate(texts)
    )
    say_no_base(log, settled, model.shown_source)
    if texts and not settled.named and settled.none is None:
        _as_read(model, read)  # Placeholders and blanks: nothing is stated.
        return
    kept = [int(str(base.location)) for base in settled.named]
    model.base_models = [texts[index] for index in kept]
    model.base_model_details = {
        new: details[old] for new, old in enumerate(kept) if old in details
    }
    # Of a list as it was read, a relation stated ahead of the base model a
    # card may name there stays.
    ahead = read is not None and tuple(texts) == read.texts
    model.base_model_relations_at = {
        **{at: relations[at] for at in relations if ahead and at >= len(texts)},
        **{new: relations[old] for new, old in enumerate(kept) if old in relations},
    }
    if settled.none is not None:
        kept = [int(str(settled.none.location))]
    if texts:
        claims = [claims[index] for index in kept]
    claims = _write_entry(model, claims)
    if read is not None:
        hold_file_relations(model, read)
    if read is not None or model.base_model_tag_relations:
        drop_relation_claims(model)
    settle_relations(model)
    _record_conflict(model, claims, sources)
    mark_read(model)
