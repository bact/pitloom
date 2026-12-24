# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""The statements of a model's base models, and of its relation to each,
held for a conflict as each source is met (:class:`BaseStatement`), and two
sources compared: how many base models one of them names alone, by the fold
the assembler draws by (:func:`one_sided`).

A producer holds statements only: whether one stands is known when every
source is met, so :mod:`pitloom.core.base_model_conflict` says it then.

See also: the producers :mod:`pitloom.enrich._readme_base_conflict` (a model
card against the model), :mod:`pitloom.core.base_model_caller` (a library
caller against the model's source), :mod:`pitloom.enrich.provenance_kit`
(the weights) and :mod:`pitloom.extract.remote._hub_base_models` (Hub
relation tags).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import BASE_MODEL_FIELD, model_bases
from pitloom.core.claim.entry import entry_claims
from pitloom.core.field_conflict import ConflictCandidate, candidate_role, entry_role

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

__all__ = [
    "BaseStatement",
    "RelationStatements",
    "base_statement",
    "claims_of_bases",
    "entry_statement",
    "one_sided",
    "with_caller_statements",
]


class BaseStatement(NamedTuple):
    """One statement of a source held for a conflict: its *text* (a base
    model, ``""`` that there is none, or a word of relation), its *claim*
    (``None``: its entry keeps no claim of each), its ``conflict/1``
    candidate (*written*), and what a GGUF entry states beside the text
    (*detail*)."""

    text: str
    claim: cm.Claim | None
    written: ConflictCandidate
    detail: BaseDetail | None = None


class RelationStatements(NamedTuple):
    """The *statements* of the relation to the base model stated as
    *base*."""

    base: str
    statements: tuple[BaseStatement, ...]


def claims_of_bases(entry: str, count: int) -> tuple[cm.Claim, ...] | None:
    """The claims of a ``base_model`` provenance *entry* of *count* base
    models, one of each in order (of none, the one of the statement that
    there is none); ``None`` when the entry is no claim or holds another
    number of them."""
    claims = entry_claims(entry) if isinstance(entry, cm.ClaimText) else None
    return claims if claims is not None and len(claims) == max(count, 1) else None


def base_statement(
    text: str, claim: cm.Claim, detail: BaseDetail | None = None
) -> BaseStatement:
    """The statement of the base model *text* (``""``: that there is none)
    by *claim*, its ``role`` in ``conflict/1`` that of the claim's
    asserter."""
    role = candidate_role(claim.asserter)
    written = ConflictCandidate(value=text, role=role, source=cm.claim_string(claim))
    return BaseStatement(text, claim, written, detail)


def entry_statement(
    text: str, claim: cm.Claim | None, entry: str, detail: BaseDetail | None = None
) -> BaseStatement:
    """The statement of the base model *text* by *claim*, whose
    ``conflict/1`` source is the provenance *entry*."""
    written = ConflictCandidate(value=text, role=entry_role(entry), source=entry)
    return BaseStatement(text, claim, written, detail)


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


def _written_key(candidate: ConflictCandidate) -> tuple[str, str]:
    """What tells the ``conflict/1`` *candidate* apart: its value and its
    source without the ``Note``, which says how one comparison counted it."""
    source = candidate.get("source", "")
    parsed = cm.parse_claim_string(source, field=BASE_MODEL_FIELD)
    if not parsed.problems:
        source = cm.claim_string(replace(parsed.claim, note=None))
    return candidate["value"], source


def with_caller_statements(
    held: Iterable[BaseStatement],
    callers: Iterable[BaseStatement],
    sources: Iterable[BaseStatement],
) -> tuple[BaseStatement, ...]:
    """The statements *held* with a library caller's (*callers*) before
    them and its source's (*sources*) after: each once, one held already
    with the ``Note`` it has there."""
    listed: dict[tuple[str, str], BaseStatement] = {}
    for one in (*callers, *held, *sources):
        listed.setdefault(_written_key(one.written), one)
    return tuple(listed.values())
