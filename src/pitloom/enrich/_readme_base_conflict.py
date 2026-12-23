# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""When a local model card and the model file name different base models:
the ``conflict/1`` record of ``base_model`` listing both sources'
statements, and the one ``WARNING:`` that says so.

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
from pitloom.core.base_model_conflict import (
    base_candidate,
    claims_of_bases,
    one_sided,
)
from pitloom.core.base_models import RELATION_CONVERTED
from pitloom.core.field_conflict import (
    ConflictCandidate,
    UntypedConflict,
    entry_role,
    with_conflict,
)
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    CARD_BASES_DIFFER_LINE,
    CARD_CALLER_BASES_DIFFER_LINE,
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


def _held_candidates(
    model: AiModelMetadata,
    held: Sequence[str],
    claims: tuple[cm.Claim, ...] | None,
    entry: str,
    held_only: set[int],
) -> list[ConflictCandidate]:
    """The statements the model held as candidates: each base model with
    its claim (of *claims*; the whole *entry* when it is in another form),
    one only the model file names labelled (:data:`FILE_ONLY_NOTE`) unless
    it is the model the file was converted from; ``""`` for the statement
    that there is none."""
    if claims is None:
        return [
            {"value": text, "role": entry_role(entry), "source": entry}
            for text in held or [""]
        ]
    if not held:
        return [base_candidate("", claims[0])]
    found: list[ConflictCandidate] = []
    for index, (text, claim) in enumerate(zip(held, claims, strict=True)):
        converted = RELATION_CONVERTED in model.base_model_relations_at.get(index, ())
        if index in held_only and not converted and claim.asserter != cm.SBOM_AUTHOR:
            claim = dataclasses.replace(claim, note=FILE_ONLY_NOTE)
        found.append(base_candidate(text, claim))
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
    holding the union: one ``conflict/1`` record of ``base_model``, the
    ones held first, then the card's, and one ``WARNING:`` naming the
    card, the other side and how many base models one of them names alone.
    Nothing when the fold of both names the same base models."""
    number, held_only = one_sided(model, range(len(held)), card.indices)
    if not number:
        return
    claims = claims_of_bases(entry, len(held))
    candidates = _held_candidates(model, held, claims, entry, held_only)
    if card.empty is not None:
        candidates.append(base_candidate("", card.empty))
    candidates += [base_candidate(text, claim) for text, claim in card.stated]
    callers = any(claim.asserter == cm.SBOM_AUTHOR for claim in claims or ())
    conflict = UntypedConflict(tuple(candidates))
    model.base_model_conflicts = with_conflict(model.base_model_conflicts, conflict)
    emit(
        log,
        MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
        logging.WARNING,
        line=CARD_CALLER_BASES_DIFFER_LINE if callers else CARD_BASES_DIFFER_LINE,
        file=str(card_path),
        number=number,
    )
