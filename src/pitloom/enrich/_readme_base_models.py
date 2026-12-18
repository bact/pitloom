# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a local model card adds to a model: each the model file
does not name, its claim after the file's, one enrichment field each; and
the card's relation to them, when the model states none.

A base model is new when no base model the model already states names the
same model (:func:`~pitloom.extract.remote.base_model_key.base_model_identity`,
the rule the assembler names packages by: a Hub URL and its id are one
model). A card's spelling of a base the file names is kept as a claim of
it, never as an addition: an enrichment fragment draws only the additions,
so it adds no second package for one model.

The model file's statement stands over its card's: a file that states
none (a GGUF ``general.base_model.count`` of 0) takes no base model from
the card, and a card that states none leaves the file's; each with one
``INFO:`` (``model-field-conflict/card-base-models``).

See also: :mod:`pitloom.enrich.readme` (the enricher) and
:mod:`pitloom.core.base_models` (reading a card's ``base_model``).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    BASE_MODEL_RELATION_FIELD,
    BASE_MODELS_ENRICHED,
    CARD_BASE_MODEL_POINTER,
    CARD_BASE_MODEL_RELATION_POINTER,
    CARD_BASE_MODELS_CAP,
    base_models_entry,
    card_base_models,
    distinct_bases,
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
from pitloom.enrich.base import EnrichedField
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    CARD_BASES_NOT_ADDED_LINE,
    CARD_NO_BASE_LINE,
    MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
)

log = logging.getLogger(__name__)

__all__ = ["add_card_base_models", "add_card_relation", "base_model_texts"]


def base_model_texts(value: object) -> str | list[str | None] | None:
    """A card's ``base_model`` *value* with only its text kept: a string, a
    list with each item that is no string as ``None`` (so each keeps its
    index), else ``None``."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return [item if isinstance(item, str) else None for item in value]
    return None


def _claim(card_name: str, pointer: str, field: str = BASE_MODEL_FIELD) -> Claim:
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


def add_card_base_models(
    model: AiModelMetadata, value: object, card_path: Path
) -> list[EnrichedField]:
    """Add to *model* each base model the card at *card_path* states under
    ``base_model`` (*value*, :func:`base_model_texts`) that the model does
    not name yet, after its own, with its claim after theirs; an enrichment
    field for each that names a model none of the model's base models
    names. At most :data:`~pitloom.core.base_models.CARD_BASE_MODELS_CAP`
    from the card, with one ``WARNING:`` naming the card when it states
    more (``Change: cut`` on the card's last claim)."""
    stated = card_base_models({"base_model": value})
    if stated is None:
        return []
    if not stated:
        return _states_none(model, card_path)
    if model.base_models == []:
        emit(
            log,
            MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
            logging.INFO,
            line=CARD_BASES_NOT_ADDED_LINE,
            file=str(card_path),
            number=len(stated),
        )
        return []
    held = model.base_models or []
    kept, cut = distinct_bases(
        stated, CARD_BASE_MODELS_CAP, str(card_path), held=held, say_on=log
    )
    if not kept:
        return []
    claims = base_models_entry(
        [_claim(card_path.name, base.location) for base in kept], cut=cut
    ).claims
    _add_claims(model, claims)
    model.base_models = [*held, *(base.text for base in kept)]
    # Imported here: pitloom.extract.remote imports this package's readme
    # module while it loads (the Hub route reads cards with it).
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.remote.base_model_key import base_model_identity

    named = set().union(*(base_model_identity(text) for text in held))
    fields: list[EnrichedField] = []
    for index, (base, claim) in enumerate(zip(kept, claims, strict=True)):
        identity = base_model_identity(base.text)
        if not identity & named:
            fields.append(_field(len(held) + index, base.text, claim))
        named |= identity
    return fields


def add_card_relation(
    model: AiModelMetadata, relation: str | None, card_path: Path
) -> list[EnrichedField]:
    """Set *model*'s relation to its base models to the one the card at
    *card_path* states (*relation*, its ``base_model_relation`` as
    :func:`~pitloom.core.base_models.card_base_model_relation` reads it),
    with its claim and one enrichment field, when the card states one, the
    model states no relation of its own (which stands) and its SBOM draws a
    base model the relation is about
    (:func:`~pitloom.extract.remote.base_model_key.draws_a_base_model`)."""
    if relation is None or model.base_model_relation is not None:
        return []
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.remote.base_model_key import draws_a_base_model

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
