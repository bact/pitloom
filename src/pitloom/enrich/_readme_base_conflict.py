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
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import (
    RELATION_CONVERTED,
    model_bases,
)
from pitloom.core.claim.entry import entry_claims
from pitloom.core.field_conflict import (
    ConflictCandidate,
    UntypedConflict,
    with_conflict,
)
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
)

__all__ = ["CardSide", "FILE_ONLY_NOTE", "record_difference"]

log = logging.getLogger(__name__)

#: The ``Note`` of a base model only the model file names, on its candidate.
FILE_ONLY_NOTE: Final = (
    "named by the model file only: a probable base model of the model it "
    "was converted from"
)
#: The ``role`` of every candidate: each source's own statement.
_ROLE: Final = "declared"


class CardSide(NamedTuple):
    """What a card states of the base models: each statement's text and
    claim, in order (none: the card's empty list, whose claim is
    *empty*), and the index in the model's list of each statement the card
    names (*indices*: one it added, or the file's own spelling it
    repeats)."""

    stated: Sequence[tuple[str, cm.Claim]]
    indices: Collection[int]
    empty: cm.Claim | None = None


def _sides(index: int, held: int, card: Collection[int]) -> set[bool]:
    """The sources that state the statement at *index*: the file (``False``)
    for one of its first *held*, the card (``True``) for one at *card*."""
    found: set[bool] = set()
    if index < held:
        found.add(False)
    if index in card:
        found.add(True)
    return found


def _one_sided(
    model: AiModelMetadata, held: int, card: Collection[int]
) -> tuple[int, set[int]]:
    """How many base models of *model*'s fold one source names alone, and
    the index of each statement of a base model only the file names; the
    file states the first *held* statements, the card those at *card*."""
    bases = model_bases(model, own_name_key(model))
    named: list[set[bool]] = [set() for _ in bases.fold.groups]
    for position, group in enumerate(bases.fold.groups):
        for member in group.members:
            named[position] |= _sides(bases.stated[member][0], held, card)
    for member, positions in bases.fold.shared:
        for position in positions:
            named[position] |= _sides(bases.stated[member][0], held, card)
    file_only = {
        bases.stated[member][0]
        for position, group in enumerate(bases.fold.groups)
        if named[position] == {False}
        for member in group.members
    }
    return sum(len(sides) == 1 for sides in named), file_only


def _candidate(value: str, source: str) -> ConflictCandidate:
    return {"value": value, "role": _ROLE, "source": source}


def _file_candidates(
    model: AiModelMetadata, held: Sequence[str], entry: str, file_only: set[int]
) -> list[ConflictCandidate]:
    """The file's statements as candidates: each base model with its claim
    (*entry*, the file's ``base_model`` entry, one claim per base model;
    the entry as a whole when it is in another form), one only the file
    names labelled (:data:`FILE_ONLY_NOTE`) unless it is the model the file
    was converted from; ``""`` for the file's statement of none."""
    claims = entry_claims(entry) if isinstance(entry, cm.ClaimText) else None
    if claims is None or len(claims) != max(len(held), 1):
        return [_candidate(text, entry) for text in held or [""]]
    if not held:
        return [_candidate("", cm.claim_string(claims[0]))]
    found: list[ConflictCandidate] = []
    for index, (text, claim) in enumerate(zip(held, claims, strict=True)):
        converted = RELATION_CONVERTED in model.base_model_relations_at.get(index, ())
        if index in file_only and not converted:
            claim = dataclasses.replace(claim, note=FILE_ONLY_NOTE)
        found.append(_candidate(text, cm.claim_string(claim)))
    return found


def record_difference(
    model: AiModelMetadata,
    held: Sequence[str],
    entry: str,
    card: CardSide,
    card_path: Path,
) -> None:
    """Record, when they differ, the base models the model file states
    (*held*, its ``base_model`` *entry*) against those the card at
    *card_path* states (*card*), *model*'s list already holding the
    union: one ``conflict/1`` record of ``base_model``, the file's
    statements first, then the card's, and one ``WARNING:`` naming the
    card and how many base models one of them names alone. Nothing when
    the fold of both names the same base models."""
    number, file_only = _one_sided(model, len(held), card.indices)
    if card.empty is not None and held:
        number = max(number, 1)
    if not number:
        return
    candidates = _file_candidates(model, held, entry, file_only)
    if card.empty is not None:
        candidates.append(_candidate("", cm.claim_string(card.empty)))
    candidates += [_candidate(text, cm.claim_string(c)) for text, c in card.stated]
    conflict = UntypedConflict(tuple(candidates))
    model.base_model_conflicts = with_conflict(model.base_model_conflicts, conflict)
    emit(
        log,
        MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
        logging.WARNING,
        file=str(card_path),
        number=number,
    )
