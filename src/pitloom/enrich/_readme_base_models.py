# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a local model card adds to a model: each the model file
does not name, its claim after the file's, one enrichment field each.

A base model is new when the model's statements, the card's after the
file's, fold into one that none of the file's names
(:func:`~pitloom.core.base_model_display.fold_bases`, the rule the
assembler draws packages by: a Hub URL and its id are one model, two
releases two). A card's spelling of a base the file names (one that
differs in any character, letter case too) is kept as a claim of it,
never as an addition, as is one naming several of the file's; the very
spelling the file states adds nothing. Nor is a base model that names
the model itself an addition (the assembler draws none, with its
``WARNING:``). An enrichment fragment draws the base models the run
names alone, by the same fold (the run reports where its own statements
start), so it adds no second package for one model.

Every base model either source names is the model's (the union): a file
that states none (a GGUF ``general.base_model.count`` of 0) takes the
card's too. Where the two differ, both stating something, the difference
is recorded and said once
(:mod:`pitloom.enrich._readme_base_conflict`). The card's
``base_model_relation`` is stated of the card's base models only (each it
adds, and each spelling of the file's it repeats), with its claim. A card
that names no base model the SBOM draws (no ``base_model``, or only the
model itself) states its relation of each base model the model file names
that the SBOM draws and no source states a relation of, its claim carrying
:data:`~pitloom.core.base_models.CARD_NO_BASE_RELATION_NOTE`; when each
already has one, its claim is recorded of none
(:data:`~pitloom.core.base_models.CARD_UNAPPLIED_RELATION_NOTE`), as when
it draws none (:data:`~pitloom.core.base_models.CARD_NO_BASE_DRAWN_NOTE`).
A card stating there is none (``base_model: []``) states its relation of none,
its claim recorded
(:data:`~pitloom.core.base_models.CARD_STATES_NO_BASE_NOTE`).

See also: :mod:`pitloom.enrich.readme` (the enricher) and
:mod:`pitloom.core.base_models` (reading a card's ``base_model``).
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    BASE_MODEL_RELATION_FIELD,
    BASE_MODELS_ENRICHED,
    CARD_BASE_MODEL_POINTER,
    CARD_BASE_MODEL_RELATION_POINTER,
    CARD_BASE_MODELS_CAP,
    CARD_NO_BASE_DRAWN_NOTE,
    CARD_NO_BASE_RELATION_NOTE,
    CARD_STATES_NO_BASE_NOTE,
    CARD_UNAPPLIED_RELATION_NOTE,
    StatedBase,
    base_models_entry,
    base_relations,
    card_base_models,
    distinct_bases,
    model_bases,
    stated_bases,
)
from pitloom.core.claim import (
    DECLARED,
    KIND_CARD,
    ORIGINATOR,
    Claim,
    ClaimText,
    SourceRef,
)
from pitloom.core.claim.entry import entry_claims
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.repeated_objects import each_once
from pitloom.enrich._readme_base_conflict import CardSide, record_difference
from pitloom.enrich.base import EnrichedField
from pitloom.messages import emit
from pitloom.messages.text import (
    CARD_BASE_ITEMS_LINE,
    CARD_BASE_SHAPE_LINE,
    CARD_MALFORMED,
)

log = logging.getLogger(__name__)

__all__ = ["CardBases", "add_card_base_models", "base_model_texts"]


class CardBases(NamedTuple):
    """What a card's ``base_model`` did to a model: the enrichment
    *fields*, how many base models the model stated before the card's
    (*held*; ``None``: the card added none to the list), the index of
    each of the model file's statements the card's relation is stated of,
    the card naming no base model (*related_held*), and the card's relation
    when its claim is recorded but stated of no base model (*unapplied*;
    the dataset role still follows it)."""

    fields: list[EnrichedField]
    held: int | None
    related_held: tuple[int, ...] = ()
    unapplied: str | None = None


class _Related(NamedTuple):
    """Where a card naming no base model stated its relation: its
    enrichment *fields*, the model file's statements it is stated of
    (*held*) and the relation when it is stated of none (*unapplied*)."""

    fields: list[EnrichedField]
    held: tuple[int, ...] = ()
    unapplied: str | None = None


def base_model_texts(value: object, card_path: Path) -> str | list[str | None] | None:
    """A card's ``base_model`` *value* with only its text kept: a string, a
    list with each item that is no string, or repeats an object listed
    before it (:func:`~pitloom.core.repeated_objects.each_once`: a YAML
    alias), as ``None`` (so each keeps its index), else ``None``. One
    ``WARNING:`` naming the card at *card_path* for a value of another
    shape (a mapping, a number, true/false), and one for a list holding
    items that are no text (``card-malformed``), each once per card."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        unread = sum(not isinstance(item, str) for item in value)
        if unread:
            emit(
                log,
                CARD_MALFORMED,
                logging.WARNING,
                line=CARD_BASE_ITEMS_LINE,
                once=f"card-base-items:{card_path}",
                file=str(card_path),
                number=unread,
            )
        return [item if isinstance(item, str) else None for item in each_once(value)]
    if value is not None:
        emit(
            log,
            CARD_MALFORMED,
            logging.WARNING,
            line=CARD_BASE_SHAPE_LINE,
            once=f"card-base-shape:{card_path}",
            file=str(card_path),
        )
    return None


def _claim(
    card_name: str, pointer: str | tuple[str, ...], field: str = BASE_MODEL_FIELD
) -> Claim:
    """The claim that the card *card_name* beside the model states its base
    models (or another *field*) at *pointer* of its front matter: the
    originator's, ``declared``, read."""
    return Claim(
        field=field,
        source=SourceRef(label=card_name, kind=KIND_CARD, location=pointer),
        asserter=ORIGINATOR,
        basis=DECLARED,
    )


def _add_claims(model: AiModelMetadata, claims: Sequence[Claim]) -> None:
    """Put *claims* after the claims *model*'s base-model entry holds. An
    entry in another form (a library caller's own text, a claim string that
    does not read whole) is kept as it is:
    the card's claims are then in its enrichment fields only."""
    entry = model.provenance.get(BASE_MODEL_FIELD)
    if entry is None:
        model.provenance[BASE_MODEL_FIELD] = claims_entry(*claims)
        return
    held = entry_claims(entry) if isinstance(entry, ClaimText) else None
    if held is not None:
        model.provenance[BASE_MODEL_FIELD] = claims_entry(*held, *claims)


def _field(index: int, text: str, claim: Claim) -> EnrichedField:
    """The enrichment field of the base model *text* added at *index* of
    the model's list: keyed by the index (a URL's credential is never part
    of a field's name), the text as its value."""
    return EnrichedField(
        field=f"{BASE_MODELS_ENRICHED}:{index}",
        before=None,
        after=text,
        # The card is the model's own statement of its base.
        role="declared",
        source=claims_entry(claim),
    )


def _states_none(model: AiModelMetadata, claim: Claim) -> list[EnrichedField]:
    """Record that a card states *model* has no base model (*claim*), when
    the model states nothing of its own; a statement of the model file's
    stays (the difference is recorded by the caller)."""
    if model.base_models is not None:
        return []
    _add_claims(model, (claim,))
    model.base_models = []
    return [
        EnrichedField(
            field=BASE_MODELS_ENRICHED,
            before=None,
            after=[],
            role="declared",
            source=claims_entry(claim),
        )
    ]


def add_card_base_models(
    model: AiModelMetadata,
    value: object,
    card_path: Path,
    relation: str | None = None,
) -> CardBases:
    """Add to *model* each base model the card at *card_path* states under
    ``base_model`` (*value*, :func:`base_model_texts`) in a spelling the
    model does not state yet, after its own, with its claim after theirs;
    an enrichment field for each base model only the card names
    (:func:`_added`). At most
    :data:`~pitloom.core.base_models.CARD_BASE_MODELS_CAP` from the card,
    with one ``WARNING:`` naming the card when it states more
    (``Change: cut`` on the card's last claim). The card's *relation*
    (its ``base_model_relation``, ``None``: none) is stated of each base
    model the card names (:func:`_add_relation`), or, when the card names
    none the SBOM draws (only the model itself, say), as
    :func:`_relate_unnamed` says; a difference
    from the model file's statement is recorded
    (:func:`~pitloom.enrich._readme_base_conflict.record_difference`)."""
    stated = card_base_models({"base_model": value})
    if not stated:
        return _names_none(model, stated is not None, relation, card_path)
    stated = list(stated)
    file_stated = model.base_models is not None
    held = list(model.base_models or [])
    entry = model.provenance.get(BASE_MODEL_FIELD, "")
    if model.base_models == []:
        # The file's statement of none is in the difference only: the
        # entry holds one claim per base model.
        model.provenance.pop(BASE_MODEL_FIELD, None)
    kept, cut = distinct_bases(
        stated,
        CARD_BASE_MODELS_CAP,
        str(card_path),
        # A GGUF display name is no spelling of the card's text.
        held=_spelt(model),
        say_on=log,
    )
    claims: tuple[Claim, ...] = ()
    bases = held
    if kept:
        claims = base_models_entry(
            [_claim(card_path.name, base.location) for base in kept], cut=cut
        ).claims
        _add_claims(model, claims)
        bases = [*held, *(base.text for base in kept)]
        model.base_models = bases
    named = _card_indices(model, len(held), stated)
    if _draws_any(model, named):
        related = _Related(_add_relation(model, relation, named, card_path))
    else:
        # Only the model itself: the card names no base model it has.
        related = _relate_unnamed(model, relation, card_path)
    if file_stated:
        side = CardSide(_card_statements(stated, card_path), named)
        record_difference(model, held, entry, side, card_path)
    if not kept:
        return CardBases(related.fields, None, related.held, related.unapplied)
    added = [
        _field(index, bases[index], claims[index - len(held)])
        for index in _added(model, len(held))
    ]
    return CardBases(added + related.fields, len(held), related.held, related.unapplied)


def _names_none(
    model: AiModelMetadata, states_none: bool, relation: str | None, card_path: Path
) -> CardBases:
    """What the card at *card_path*, which names no base model, does to
    *model*: its *relation* stated as :func:`_relate_unnamed` says, absent
    a ``base_model``; when it states there is none (*states_none*, an empty
    list), the relation recorded of none
    (:data:`~pitloom.core.base_models.CARD_STATES_NO_BASE_NOTE`) and that
    statement (:func:`_states_none`), a difference from the model file's
    recorded."""
    if not states_none:
        related = _relate_unnamed(model, relation, card_path)
        return CardBases(related.fields, None, related.held, related.unapplied)
    fields = _record_relation(model, relation, card_path, CARD_STATES_NO_BASE_NOTE)
    claim = _claim(card_path.name, CARD_BASE_MODEL_POINTER)
    if model.base_models is not None:
        held = list(model.base_models)
        entry = model.provenance.get(BASE_MODEL_FIELD, "")
        record_difference(model, held, entry, CardSide((), (), claim), card_path)
    return CardBases(
        fields + _states_none(model, claim),
        None,
        unapplied=relation if fields else None,
    )


def _relate_unnamed(
    model: AiModelMetadata, relation: str | None, card_path: Path
) -> _Related:
    """State the *relation* of the card at *card_path*, which names no base
    model the SBOM draws, of each base model the model file names that no
    source states a relation of (:func:`_unrelated_bases`, the claim noted
    :data:`~pitloom.core.base_models.CARD_NO_BASE_RELATION_NOTE`); when
    each it draws has one, record the claim of none
    (:data:`~pitloom.core.base_models.CARD_UNAPPLIED_RELATION_NOTE`), as
    when it draws none
    (:data:`~pitloom.core.base_models.CARD_NO_BASE_DRAWN_NOTE`). Nothing
    when the card states no relation."""
    related = _unrelated_bases(model)
    if related:
        fields = _add_relation(
            model, relation, related, card_path, CARD_NO_BASE_RELATION_NOTE
        )
        return _Related(fields, tuple(related) if fields else ())
    drawn = bool(model_bases(model, own_name_key(model)).stated)
    note = CARD_UNAPPLIED_RELATION_NOTE if drawn else CARD_NO_BASE_DRAWN_NOTE
    fields = _record_relation(model, relation, card_path, note)
    return _Related(fields, unapplied=relation if fields else None)


def _draws_any(model: AiModelMetadata, named: list[int]) -> bool:
    """Whether a statement at *named* (a card's) is a base model the SBOM
    draws: not blank and not naming the model itself
    (:func:`~pitloom.core.base_models.model_bases`)."""
    drawn = {index for index, _ in model_bases(model, own_name_key(model)).stated}
    return not drawn.isdisjoint(named)


def _spelt(model: AiModelMetadata) -> list[str]:
    """The texts *model* states that a card's text can repeat: each but a
    GGUF display name."""
    return [
        text
        for text, detail in stated_bases(model)
        if detail is None or not detail.display
    ]


def _card_indices(
    model: AiModelMetadata, held: int, stated: list[StatedBase]
) -> list[int]:
    """The index in *model*'s list of each statement the card's *stated*
    base models are: each added from *held* on, and each spelling of the
    model file's the card repeats."""
    texts = {base.text for base in stated}
    spelt = _spelt(model)
    return [
        index
        for index, text in enumerate(model.base_models or [])
        if index >= held or (text in texts and text in spelt)
    ]


def _card_statements(
    stated: list[StatedBase], card_path: Path
) -> list[tuple[str, Claim]]:
    """Each base model the card states, once, at most the cap, with its
    claim: the card's side of a difference."""
    bases, _ = distinct_bases(stated, CARD_BASE_MODELS_CAP, str(card_path))
    return [(base.text, _claim(card_path.name, base.location)) for base in bases]


def _unrelated_bases(model: AiModelMetadata) -> list[int]:
    """The index of each statement of each base model *model*'s SBOM draws
    (the fold of :func:`~pitloom.core.base_models.model_bases`: a blank
    one, or one naming the model itself, is not drawn) that no source
    states a relation of (:func:`~pitloom.core.base_models.base_relations`:
    a statement's, a Hub tag's, a library caller's one relation): what a
    card naming no base model states its relation of. A relation the model
    states stands (a GGUF file's ``converted`` source)."""
    bases = model_bases(model, own_name_key(model))
    per_base = base_relations(model, bases).per_base
    return sorted(
        bases.stated[member][0]
        for group, related in zip(bases.fold.groups, per_base, strict=True)
        if not related.relations
        for member in group.members
    )


def _add_relation(
    model: AiModelMetadata,
    relation: str | None,
    named: list[int],
    card_path: Path,
    note: str | None = None,
) -> list[EnrichedField]:
    """State the card's *relation* of each base model at *named*, with its
    claim (:func:`_record_relation`); nothing when the card states none or
    *named* is empty. *note*: the ``Note`` of the relation's claim (a card
    naming no base model)."""
    if relation is None or not named:
        return []
    for index in named:
        held = model.base_model_relations_at.get(index, ())
        if relation not in held:
            model.base_model_relations_at[index] = (*held, relation)
    return _record_relation(model, relation, card_path, note)


def _record_relation(
    model: AiModelMetadata,
    relation: str | None,
    card_path: Path,
    note: str | None = None,
) -> list[EnrichedField]:
    """Record the claim of the card's *relation* (``Note`` *note*) after
    the relation claims *model* holds, with one enrichment field; nothing
    when the card states none."""
    if relation is None:
        return []
    claim = dataclasses.replace(
        _claim(
            card_path.name,
            CARD_BASE_MODEL_RELATION_POINTER,
            BASE_MODEL_RELATION_FIELD,
        ),
        note=note,
    )
    before = model.provenance.get(BASE_MODEL_RELATION_FIELD)
    held_claims = entry_claims(before) if isinstance(before, ClaimText) else ()
    model.provenance[BASE_MODEL_RELATION_FIELD] = claims_entry(
        *(held_claims or ()), claim
    )
    return [
        EnrichedField(
            field=BASE_MODEL_RELATION_FIELD,
            before=None,
            after=relation,
            role="declared",
            source=claims_entry(claim),
        )
    ]


def _added(model: AiModelMetadata, held: int) -> list[int]:
    """The index of each base model *model* states from index *held* on
    (the card's) that is a base model of its own: the lead of each base
    model of the fold of its statements
    (:func:`~pitloom.core.base_models.model_bases`) that none of the first
    *held* names, the model itself left out (the assembler draws no link
    to it)."""
    bases = model_bases(model, own_name_key(model))
    return [
        bases.stated[group.lead][0]
        for group in bases.fold.groups
        if bases.stated[group.members[0]][0] >= held
    ]
