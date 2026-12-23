# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""Two sources of a model's base models compared: how many base models one
of them names alone, by the fold the assembler draws by, and the
``conflict/1`` candidates of both.

See also: :mod:`pitloom.enrich._readme_base_conflict` (a model card against
the model) and :mod:`pitloom.core.base_model_caller` (a library caller
against the model's source).
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from typing import TYPE_CHECKING

from pitloom.core import claim as cm
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import model_bases
from pitloom.core.claim.entry import entry_claims
from pitloom.core.field_conflict import ConflictCandidate, candidate_role

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

__all__ = ["base_candidate", "claims_of_bases", "one_sided"]


def claims_of_bases(entry: str, count: int) -> tuple[cm.Claim, ...] | None:
    """The claims of a ``base_model`` provenance *entry* of *count* base
    models, one of each in order (of none, the one of the statement that
    there is none); ``None`` when the entry is no claim or holds another
    number of them."""
    claims = entry_claims(entry) if isinstance(entry, cm.ClaimText) else None
    return claims if claims is not None and len(claims) == max(count, 1) else None


def base_candidate(value: str, claim: cm.Claim) -> ConflictCandidate:
    """The ``conflict/1`` candidate of the base model *value* (``""``: the
    statement that there is none) *claim* states, its ``role`` that of the
    claim's asserter."""
    return {
        "value": value,
        "role": candidate_role(claim.asserter),
        "source": cm.claim_string(claim),
    }


def _sides(
    indices: Sequence[int], first: Collection[int], second: Collection[int]
) -> set[bool]:
    """The sources that state one of the statements at *indices*: the first
    (``False``) and the second (``True``)."""
    found: set[bool] = set()
    if any(index in first for index in indices):
        found.add(False)
    if any(index in second for index in indices):
        found.add(True)
    return found


def one_sided(
    model: AiModelMetadata, first: Collection[int], second: Collection[int]
) -> tuple[int, set[int]]:
    """How many base models of *model*'s fold
    (:func:`~pitloom.core.base_models.model_bases`) one of two sources names
    alone, and the index of each statement of a base model only the first
    names; the first states the statements at *first*, the second those at
    *second* (one may be both's)."""
    bases = model_bases(model, own_name_key(model))
    named: list[set[bool]] = []
    for position, group in enumerate(bases.fold.groups):
        members = [*group.members]
        members += [m for m, at in bases.fold.shared if position in at]
        named.append(_sides([bases.stated[m][0] for m in members], first, second))
    first_only = {
        bases.stated[member][0]
        for sides, group in zip(named, bases.fold.groups, strict=True)
        if sides == {False}
        for member in group.members
    }
    return sum(len(sides) == 1 for sides in named), first_only
