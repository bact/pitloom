# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""When a local model card and the model file name different base models:
both sources' statements, held for the conflict of ``base_model``
(:func:`~pitloom.core.base_model_conflict.base_model_conflicts`), and the one
``WARNING:`` that says so.

Both are written when each source states something (a GGUF count of 0
and a card's empty list are statements; an absent one is none) and the
fold of the model's statements
(:func:`~pitloom.core.base_models.model_bases`, the rule the assembler
draws by) has a base model only one of them names. Every base model
either names stays linked (the union): a base model only the file names
is labelled, in its candidate's ``Note``, as a probable base of the model
the file was converted from.

See also: :mod:`pitloom.enrich._readme_base_models` (the card's base
models added).
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_statements import (
    BaseStatement,
    one_sided,
    settled_claims,
)
from pitloom.core.base_models import RELATION_CONVERTED
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    CARD_BASES_DIFFER_LINE,
    CARD_CALLER_BASES_DIFFER_LINE,
    CARDS_BASES_DIFFER_LINE,
    MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
)

__all__ = ["CardSide", "FILE_ONLY_NOTE", "record_difference"]

log = logging.getLogger(__name__)

#: The ``Note`` of a base model only the model file names, on its candidate.
FILE_ONLY_NOTE: Final = (
    "named by the model file only: a probable base model of the model it "
    "was converted from"
)


class CardSide(NamedTuple):
    """What a card states of the base models: each statement's text and
    claim, in order (none: the card's empty list, whose claim is
    *empty*), and the index in the model's list of each statement the card
    names (*indices*: one it added, or the file's own spelling it
    repeats)."""

    stated: Sequence[tuple[str, cm.Claim]]
    indices: Collection[int]
    empty: cm.Claim | None = None


def _held_statements(
    model: AiModelMetadata, held: Sequence[str], entry: str, held_only: set[int]
) -> list[BaseStatement]:
    """The statements the model held: each base model with its claim of
    *entry*, one of the model file's that nothing else names labelled
    (:data:`FILE_ONLY_NOTE`) unless it is the model the file was converted
    from; ``""`` for the statement that there is none."""
    claims = settled_claims(entry, len(held))
    details = model.base_model_details
    found: list[BaseStatement] = []
    for index, text in enumerate(held or [""]):
        detail = details.get(index) if held else None
        claim = claims[index]
        converted = RELATION_CONVERTED in model.base_model_relations_at.get(index, ())
        of_file = claim.kind == cm.KIND_ARTIFACT_CONTENT
        if index in held_only and of_file and not converted:
            claim = dataclasses.replace(claim, note=FILE_ONLY_NOTE)
        found.append(BaseStatement(text, claim, detail))
    return found


def record_difference(
    model: AiModelMetadata,
    held: Sequence[str],
    entry: str,
    card: CardSide,
    card_path: Path,
) -> None:
    """Record, when they differ, the base models the model file or a
    library caller states (*held*, their ``base_model`` *entry*) against
    those the card at *card_path* states (*card*), *model*'s list already
    holding the union: the statements held first, then the card's, held for
    the conflict of ``base_model``, and one ``WARNING:`` naming the card, the
    other side and how many base models one of them names alone. Nothing
    when the fold of both names the same base models."""
    number, held_only = one_sided(model, range(len(held)), card.indices)
    if not number:
        return
    of_card = [] if card.empty is None else [("", card.empty)]
    of_card += card.stated
    model.base_model_conflicts += (
        *_held_statements(model, held, entry, held_only),
        *(BaseStatement(*one) for one in of_card),
    )
    claims = settled_claims(entry, len(held))
    line = CARD_BASES_DIFFER_LINE
    if any(claim.asserter == cm.SBOM_AUTHOR for claim in claims):
        line = CARD_CALLER_BASES_DIFFER_LINE
    elif all(claim.kind == cm.KIND_CARD for claim in claims):
        line = CARDS_BASES_DIFFER_LINE
    emit(
        log,
        MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
        logging.WARNING,
        line=line,
        file=str(card_path),
        number=number,
    )
