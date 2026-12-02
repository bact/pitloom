# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a Hugging Face model states: its card's, then its tags'.

See also: :mod:`pitloom.extract.remote.huggingface_field` for the other
fields of a Hub model (it parses the tags and re-exports
:func:`hub_base_models`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pitloom.core.ai_metadata import model_cap
from pitloom.core.base_model import (
    BASE_MODELS_CAP,
    BaseModelReference,
    CapNotice,
    card_base_models,
    distinct_base_models,
    fold_base_models,
)
from pitloom.core.provenance import provenance_segment, provenance_source

if TYPE_CHECKING:
    from pitloom.extract.remote.huggingface_field import InfoTagData

__all__ = ["hub_base_models", "hub_field_provenance"]


def hub_field_provenance(field: str) -> str:
    """``"Source: Hugging Face Hub | Field: <field>"``."""
    return provenance_segment(provenance_source("Hugging Face Hub"), "Field", field)


#: The Hub fields a base model is read from, as the provenance names them.
_CARD_BASE_FIELD = "model card YAML (%s)"
_TAG_BASE_FIELD = "model_info tags (base_model:*)"
_TAG_RELATION_FIELD = "model_info tags (base_model:<relation>:*)"


def _tag_base_model(model_id: str, relation: str | None) -> BaseModelReference:
    """The base model a Hub tag names, with its provenance."""
    reference = BaseModelReference(
        model_id, provenance={"model_id": hub_field_provenance(_TAG_BASE_FIELD)}
    )
    if relation is not None:
        reference.relation = relation
        reference.provenance["relation"] = hub_field_provenance(_TAG_RELATION_FIELD)
    return reference


def hub_base_models(
    hf_data: dict[str, Any],
    tag_data: InfoTagData,
    provenance: dict[str, str],
    where: str,
) -> list[BaseModelReference] | None:
    """The base models a Hub model states: its card's ``base_model`` (each
    id, in order, with the card's ``base_model_relation``;
    :func:`~pitloom.core.base_model.card_base_models`), then each one only
    its ``base_model:`` tags name; a tag naming a card's base fills the
    relation the card leaves unset. One base model once, its Hub id in any
    letter case (:func:`~pitloom.core.base_model.base_model_key`); at most
    :data:`~pitloom.core.base_model.BASE_MODELS_CAP`, said once naming *where*.
    ``None`` when neither states any (``[]``: the card states an empty
    list and no tag names one). *provenance* gets ``base_models``."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    cap = model_cap(BASE_MODELS_CAP, "huggingface")
    notice = CapNotice(cap, where)  # one input: one line, whichever list is cut
    card = card_base_models(
        card_data,
        lambda key: hub_field_provenance(_CARD_BASE_FIELD % key),
        where,
        cap,
        notice=notice,
    )
    tags = distinct_base_models(
        (_tag_base_model(*named) for named in tag_data.base_model_tags),
        where,
        cap,
        notice=notice,
    )
    if card is None and not tags:
        return None
    # A card's empty list states there is none: no tag adds one.
    fold = fold_base_models(card, tags or None)
    fields = [_CARD_BASE_FIELD % "base_model"] if card is not None else []
    fields += [_TAG_BASE_FIELD] if fold.added or fold.filled else []
    provenance["base_models"] = hub_field_provenance(", ".join(fields))
    return distinct_base_models(fold.base_models or [], where, cap, notice=notice)
