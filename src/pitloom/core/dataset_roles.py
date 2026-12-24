# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The role a model card's datasets play for the model, implied by the
model's relation to its base models: the card datasets of a fine-tune, or
of an adapter, are the data it was fine-tuned on (``finetunedOn``), not the
data it was trained on from scratch.

A model card's ``datasets`` list states training data (``trainedOn``); the
relation narrows that, it does not contradict it, so the narrowed role
replaces ``trainedOn`` and no conflict is recorded. The relation is read of
each base model the SBOM draws (a Hub model's relation tags state one per
base model); the first drawn base model whose relation implies a role
gives it, to all of the card's datasets. ``finetune`` and ``adapter`` imply
one: a quantised copy or a merge states nothing about what the card's
datasets were used for beyond training.

The role's claim sits on each dataset's package under
:data:`DATASET_ROLE_FIELD`: Pitloom's own (``sbom-tool``), ``synthesized``
by ``relation-implied``, ``inferred``, citing where the relation is stated
(a card's ``base_model_relation``, or a Hub relation tag), with a ``Note``
naming the relation and whether a card states it or only a Hub tag. A
card that names no base model states its relation of the base models the
model file names (:mod:`pitloom.enrich._readme_base_models`); the role's
``Note`` then ends with the relation claim's own
(:data:`~pitloom.core.base_models.CARD_NO_BASE_RELATION_NOTE`). A card's
relation recorded of no base model (each already has one, or the card
states there is none) still gives the role, when no drawn base model's
relation does: the role follows what the claim states.

See also: :mod:`pitloom.core.base_models` (the relation's kinds),
:mod:`pitloom.enrich.readme` (a local card) and
:mod:`pitloom.extract.remote.huggingface` (a Hub card).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from pitloom.core import claim as cm
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import (
    BASE_MODEL_RELATION_FIELD,
    CARD_RELATION_UNAPPLIED_NOTES,
    RELATION_ADAPTER,
    RELATION_FINETUNE,
    base_relations,
    model_bases,
)
from pitloom.core.claim.entry import entry_claims
from pitloom.core.claim.technique_names import TECHNIQUE_RELATION_IMPLIED
from pitloom.core.invalid_claim import checked_claim
from pitloom.core.legacy_entry import claims_entry

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata
    from pitloom.core.dataset_metadata import DatasetReference

__all__ = [
    "CARD_DATASET_ROLE",
    "DATASET_ROLE_FIELD",
    "RELATION_ROLES",
    "imply_dataset_roles",
    "implied_dataset_role",
]

#: The role a model card's ``datasets`` list states: training data.
CARD_DATASET_ROLE: Final = "trainedOn"
#: The field key of a dataset role's claim, on the dataset's package.
DATASET_ROLE_FIELD: Final = "relationship_type"
#: The role of a card's datasets each relation to a base model implies.
RELATION_ROLES: Final[Mapping[str, str]] = MappingProxyType(
    {RELATION_FINETUNE: "finetunedOn", RELATION_ADAPTER: "finetunedOn"}
)


def _relation_note(relation: str, stated: cm.Claim) -> str:
    """The ``Note`` of a role's claim: the *relation* it is implied by
    (``derivation: <relation>``), and whether a card states it (*stated*,
    the relation's claim, a card's) or only a Hub tag (a registry's
    answer); the relation claim's own ``Note`` after a card's (a card
    naming no base model)."""
    kind = None if stated.source is None else stated.source.kind
    if kind == cm.KIND_CARD:
        note = f"derivation: {relation} (card-stated)"
        return note if stated.note is None else f"{note}, {stated.note}"
    if kind == cm.KIND_REGISTRY:
        return f"derivation: {relation} (Hub tag only)"
    return f"derivation: {relation}"


def _unapplied(claim: cm.Claim) -> bool:
    """Whether *claim* is of a card's relation stated of no base model."""
    return claim.note in CARD_RELATION_UNAPPLIED_NOTES


def _stating(held: tuple[cm.Claim, ...], tagged: bool) -> cm.Claim:
    """Of the claims of a model's relations *held*, the first a card or a
    Hub tag states (the sources of a relation that implies a role; a
    model file states only ``converted``), else the first; of a relation a
    tag states (*tagged*), a tag's before a card's."""
    kinds = (cm.KIND_REGISTRY,) if tagged else (cm.KIND_CARD, cm.KIND_REGISTRY)
    return next(
        (
            claim
            for claim in held
            if claim.source is not None and claim.source.kind in kinds
        ),
        held[0],
    )


def _role_claim(
    model: AiModelMetadata,
    relation: str,
    tagged: bool,
    pointer: str | None,
    unapplied: bool = False,
) -> cm.ClaimText | None:
    """The claim of the role implied by *relation*, *model*'s relation to a
    base model: Pitloom's, citing the source of the relation's own claim;
    of a relation a tag states (*tagged*), at *pointer*, the tag's place
    (``None``: no location, as the claim's own may be another base
    model's tag). A card's relation stated of no base model is cited only
    for itself (*unapplied*), never for a drawn base model's. ``None``
    when the relation has no claim that reads whole (a library caller's
    own text)."""
    stated = model.provenance.get(BASE_MODEL_RELATION_FIELD)
    held = entry_claims(stated) if isinstance(stated, cm.ClaimText) else None
    held = tuple(c for c in held or () if _unapplied(c) == unapplied)
    if not held:
        return None
    stating = _stating(held, tagged)
    source = stating.source
    if source is None:
        checked_claim(stating)  # a library caller's: refused
    if tagged and source is not None:
        source = dataclasses.replace(source, location=pointer)
    return claims_entry(
        cm.Claim(
            field=DATASET_ROLE_FIELD,
            source=source,
            asserter=cm.SBOM_TOOL,
            method=cm.SYNTHESIZED,
            technique=TECHNIQUE_RELATION_IMPLIED,
            basis=cm.INFERRED,
            note=_relation_note(relation, stating),
        )
    )


def implied_dataset_role(
    model: AiModelMetadata,
    pointers: Mapping[str, str] | None = None,
    unapplied: str | None = None,
) -> tuple[str, cm.ClaimText | None] | None:
    """The role of *model*'s card datasets its relation to its base models
    implies (:data:`RELATION_ROLES`), and its claim (``None`` when the
    relation has none): of the first base model its SBOM draws whose
    relation implies one, the first such relation stated of it
    (:func:`~pitloom.core.base_models.base_relations`, the relations the
    assembler maps each base model's edges from: a blank base model, or
    one naming the model itself, is not drawn). *pointers*: the JSON
    Pointer of each relation tag, by the id it names (a Hub model's); a
    tag with none is cited with no location. Else the role *unapplied*
    implies, a card's relation recorded of no base model. ``None`` when
    neither implies one."""
    bases = model_bases(model, own_name_key(model))
    for related in base_relations(model, bases).per_base:
        for relation in related.relations:
            if relation not in RELATION_ROLES:
                continue
            of = related.tag
            pointer = None if pointers is None or of is None else pointers.get(of)
            claim = _role_claim(model, relation, of is not None, pointer)
            return RELATION_ROLES[relation], claim
    if unapplied is not None and unapplied in RELATION_ROLES:
        claim = _role_claim(model, unapplied, False, None, unapplied=True)
        return RELATION_ROLES[unapplied], claim
    return None


def imply_dataset_roles(
    model: AiModelMetadata,
    references: Iterable[DatasetReference],
    pointers: Mapping[str, str] | None = None,
    unapplied: str | None = None,
) -> None:
    """Give each of *references*, the datasets *model*'s card states (its
    ``datasets`` list, or on the Hub route the card's ``dataset:<id>`` tags
    when the list is absent: both state training data), the role its
    relation implies (:func:`implied_dataset_role`, *pointers* and
    *unapplied* as there), with the claim on the dataset; nothing when it
    implies none."""
    implied = implied_dataset_role(model, pointers, unapplied)
    if implied is None:
        return
    role, claim = implied
    for reference in references:
        reference.relationship_type = role
        if claim is not None:
            reference.metadata.provenance[DATASET_ROLE_FIELD] = claim
