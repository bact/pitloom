# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The role a model card's datasets play for the model, implied by the
model's relation to its base models: a fine-tune's card datasets are the
data it was fine-tuned on (``finetunedOn``), not the data it was trained on
from scratch.

A model card's ``datasets`` list states training data (``trainedOn``); the
relation narrows that, it does not contradict it, so the narrowed role
replaces ``trainedOn`` and no conflict is recorded. The relation is the
model's, one for every base model it names, so one role is implied for all
of the card's datasets whatever the number of base models. Only
``finetune`` implies a role: a quantised copy, a merge or an adapter states
nothing about what the card's datasets were used for beyond training.

The role's claim sits on each dataset's package under
:data:`DATASET_ROLE_FIELD`: Pitloom's own (``sbom-tool``), ``synthesized``
by ``relation-implied``, ``inferred``, citing where the relation is stated.

See also: :mod:`pitloom.core.base_models` (the relation's kinds),
:mod:`pitloom.enrich.readme` (a local card) and
:mod:`pitloom.extract.remote.huggingface` (a Hub card).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from pitloom.core import claim as cm
from pitloom.core.base_models import BASE_MODEL_RELATION_FIELD
from pitloom.core.claim.entry import entry_claims
from pitloom.core.claim.technique_names import TECHNIQUE_RELATION_IMPLIED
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
RELATION_ROLES: Final[Mapping[str, str]] = MappingProxyType({"finetune": "finetunedOn"})


def _role_claim(model: AiModelMetadata) -> cm.ClaimText | None:
    """The claim of the role implied by *model*'s relation: Pitloom's,
    citing the source of the relation's own claim; ``None`` when the
    relation has no claim that reads whole (a library caller's own
    text)."""
    stated = model.provenance.get(BASE_MODEL_RELATION_FIELD)
    held = entry_claims(stated) if isinstance(stated, cm.ClaimText) else None
    if not held:
        return None
    return claims_entry(
        cm.Claim(
            field=DATASET_ROLE_FIELD,
            source=held[0].source,
            asserter=cm.SBOM_TOOL,
            method=cm.SYNTHESIZED,
            technique=TECHNIQUE_RELATION_IMPLIED,
            basis=cm.INFERRED,
        )
    )


def implied_dataset_role(
    model: AiModelMetadata,
) -> tuple[str, cm.ClaimText | None] | None:
    """The role of *model*'s card datasets its relation to its base models
    implies (:data:`RELATION_ROLES`), and its claim (``None`` when the
    relation has none); ``None`` when the relation implies none, or its
    SBOM draws no base model for it
    (:func:`~pitloom.extract.remote.base_model_key.draws_a_base_model`: a
    blank one, or one naming the model itself, is not drawn)."""
    role = RELATION_ROLES.get(model.base_model_relation or "")
    if role is None:
        return None
    # Imported here: pitloom.extract.remote imports this module while it
    # loads (the Hub route implies roles with it).
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.remote.base_model_key import draws_a_base_model

    if not draws_a_base_model(model):
        return None
    return role, _role_claim(model)


def imply_dataset_roles(
    model: AiModelMetadata, references: Iterable[DatasetReference]
) -> None:
    """Give each of *references*, the datasets *model*'s card states (its
    ``datasets`` list, or on the Hub route the card's ``dataset:<id>`` tags
    when the list is absent: both state training data), the role its
    relation implies (:func:`implied_dataset_role`), with the claim on the
    dataset; nothing when it implies none."""
    implied = implied_dataset_role(model)
    if implied is None:
        return
    role, claim = implied
    for reference in references:
        reference.relationship_type = role
        if claim is not None:
            reference.metadata.provenance[DATASET_ROLE_FIELD] = claim
