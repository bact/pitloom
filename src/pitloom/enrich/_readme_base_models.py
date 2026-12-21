# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a local model card adds to a model: each the model file
does not name, its claim after the file's, one enrichment field each; and
the card's relation to them, when the model states none.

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

The model file's statement stands over its card's: a file that states
none (a GGUF ``general.base_model.count`` of 0) takes no base model from
the card (a ``WARNING:``), and a card that states none leaves the file's (an
``INFO:``), each said once (``model-field-conflict/card-base-models``).

See also: :mod:`pitloom.enrich.readme` (the enricher) and
:mod:`pitloom.core.base_models` (reading a card's ``base_model``).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    BASE_MODEL_RELATION_FIELD,
    BASE_MODELS_ENRICHED,
    CARD_BASE_MODEL_POINTER,
    CARD_BASE_MODEL_RELATION_POINTER,
    CARD_BASE_MODELS_CAP,
    StatedBase,
    base_models_entry,
    card_base_models,
    distinct_bases,
    draws_a_base_model,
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
from pitloom.core.field_conflict import (
    ConflictSide,
    source_order_conflict,
    with_conflict,
)
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.repeated_objects import each_once
from pitloom.enrich.base import EnrichedField
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    CARD_BASES_NOT_ADDED_LINE,
    CARD_NO_BASE_LINE,
    MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
)
from pitloom.messages.text import (
    CARD_BASE_ITEMS_LINE,
    CARD_BASE_SHAPE_LINE,
    CARD_MALFORMED,
)

log = logging.getLogger(__name__)

__all__ = ["add_card_base_models", "add_card_relation", "base_model_texts"]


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


def _states_none(model: AiModelMetadata, card_path: Path) -> list[EnrichedField]:
    """Record that the card at *card_path* states *model* has no base
    model, when the model states nothing of its own; the model file's bases
    stay when it names some (said)."""
    if model.base_models:
        emit(
            log,
            MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
            logging.INFO,
            line=CARD_NO_BASE_LINE,
            file=str(card_path),
            number=len(model.base_models),
        )
        return []
    if model.base_models is not None:
        return []
    claim = _claim(card_path.name, CARD_BASE_MODEL_POINTER)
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


def _record_not_added(
    model: AiModelMetadata, stated: list[StatedBase], card_path: Path
) -> None:
    """Record that the base models *stated* by the card at *card_path*
    are not added to *model*, whose file states it has none: one
    conflict of ``base_model`` (``source-order``), the file's statement
    (no base model, the value ``""``) kept, each base model of the card
    passed over with its claim, at most
    :data:`~pitloom.core.base_models.CARD_BASE_MODELS_CAP`; said by one
    ``WARNING:``."""
    emit(
        log,
        MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
        logging.WARNING,
        line=CARD_BASES_NOT_ADDED_LINE,
        file=str(card_path),
        number=len({base.text for base in stated}),
    )
    kept = ConflictSide("", model.provenance.get(BASE_MODEL_FIELD, ""))
    bases, _ = distinct_bases(stated, CARD_BASE_MODELS_CAP, str(card_path))
    for base in bases:
        claim = _claim(card_path.name, base.location)
        dropped = ConflictSide(base.text, claims_entry(claim))
        conflict = source_order_conflict(BASE_MODEL_FIELD, kept, dropped)
        model.base_model_conflicts = with_conflict(model.base_model_conflicts, conflict)


def add_card_base_models(
    model: AiModelMetadata, value: object, card_path: Path
) -> tuple[list[EnrichedField], int | None]:
    """Add to *model* each base model the card at *card_path* states under
    ``base_model`` (*value*, :func:`base_model_texts`) in a spelling the
    model does not state yet, after its own, with its claim after theirs;
    an enrichment field for each base model only the card names
    (:func:`_added`). At most
    :data:`~pitloom.core.base_models.CARD_BASE_MODELS_CAP` from the card,
    with one ``WARNING:`` naming the card when it states more
    (``Change: cut`` on the card's last claim). Return the fields, and how
    many base models the model stated before the card's (``None``: the
    card added none to the list)."""
    stated = card_base_models({"base_model": value})
    if stated is None:
        return [], None
    if not stated:
        return _states_none(model, card_path), None
    if model.base_models == []:
        _record_not_added(model, list(stated), card_path)
        return [], None
    held = model.base_models or []
    bases = stated_bases(model)
    kept, cut = distinct_bases(
        stated,
        CARD_BASE_MODELS_CAP,
        str(card_path),
        # A GGUF display name is no spelling of the card's text.
        held=(text for text, detail in bases if detail is None or not detail.display),
        say_on=log,
    )
    if not kept:
        return [], None
    claims = base_models_entry(
        [_claim(card_path.name, base.location) for base in kept], cut=cut
    ).claims
    _add_claims(model, claims)
    model.base_models = [*held, *(base.text for base in kept)]
    fields = [
        _field(index, model.base_models[index], claims[index - len(held)])
        for index in _added(model, len(held))
    ]
    return fields, len(held)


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


def add_card_relation(
    model: AiModelMetadata, relation: str | None, card_path: Path
) -> list[EnrichedField]:
    """Set *model*'s relation to its base models to the one the card at
    *card_path* states (*relation*, its ``base_model_relation`` as
    :func:`~pitloom.core.base_models.card_base_model_relation` reads it),
    with its claim and one enrichment field, when the card states one, the
    model states no relation of its own (which stands) and its SBOM draws a
    base model the relation is about
    (:func:`~pitloom.core.base_models.draws_a_base_model`)."""
    if relation is None or model.base_model_relation is not None:
        return []
    if not draws_a_base_model(model):
        return []
    entry = claims_entry(
        _claim(
            card_path.name, CARD_BASE_MODEL_RELATION_POINTER, BASE_MODEL_RELATION_FIELD
        )
    )
    model.base_model_relation = relation
    model.provenance[BASE_MODEL_RELATION_FIELD] = entry
    return [
        EnrichedField(
            field=BASE_MODEL_RELATION_FIELD,
            before=None,
            after=relation,
            role="declared",
            source=entry,
        )
    ]
