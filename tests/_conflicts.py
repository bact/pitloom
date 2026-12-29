# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The sides of a held conflict, as the tests of the producers read them.

See also: :mod:`tests._base_model_steps` (the records made of a model's).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.field_conflict import (
    ConflictSide,
    FieldConflict,
    source_order_conflict,
    with_conflict,
)
from tests._claim_entries import words_entry

__all__ = ["base_candidates", "conflict_of", "conflict_sides", "statement_of"]


def statement_of(claim: cm.Claim) -> str:
    """The string of *claim* without its value, as the ``source`` of a
    candidate of these helpers."""
    return cm.claim_string(dataclasses.replace(claim, value=None))


def _side(value: str, claim: cm.Claim) -> dict[str, str]:
    asserter = claim.asserter or ""
    return {"value": value, "asserter": asserter, "source": statement_of(claim)}


def _once(sides: Iterable[dict[str, str]]) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    for side in sides:
        if side not in found:
            found.append(side)
    return found


def conflict_sides(conflicts: Iterable[FieldConflict]) -> list[dict[str, str]]:
    """The candidates of *conflicts*, in the order held, each once: its
    value, its asserter, and its claim string without the value."""
    return _once(
        _side(one.claim.value or "", one.claim)
        for conflict in conflicts
        for one in conflict.candidates
    )


def conflict_of(field: str, kept: str, *dropped: str) -> FieldConflict:
    """The record of the value *kept* of *field* over each one *dropped*,
    every one of a source of its own."""
    first = ConflictSide(kept, words_entry(field, "kept"))
    held: tuple[FieldConflict, ...] = ()
    for value in dropped:
        side = ConflictSide(value, words_entry(field, f"of {value}"))
        held = with_conflict(held, source_order_conflict(field, first, side))
    (record,) = held
    return record


def base_candidates(model: AiModelMetadata) -> list[dict[str, str]]:
    """The statements held for the conflict of the base models of *model*,
    each once, as :func:`conflict_sides` gives a candidate; none when it
    holds no conflict of them."""
    return _once(_side(one.text, one.claim) for one in model.base_model_conflicts)
