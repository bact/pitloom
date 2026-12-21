# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models of a Hugging Face Hub model and how it was derived from
them: the card's ``base_model`` list and ``base_model_relation``, the Hub's
``base_model:<relation>:<id>`` tags, and the claim of each.

See also: :mod:`pitloom.extract.remote.huggingface_field` (the other
fields) and :mod:`pitloom.core.base_models` (the relation words).
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Mapping
from typing import Any

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import model_cap
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    BASE_MODEL_RELATION_FIELD,
    BASE_MODEL_RELATION_TAGS_CAP,
    BASE_MODEL_RELATIONS,
    CARD_BASE_MODEL_POINTER,
    CARD_BASE_MODEL_RELATION_POINTER,
    CARD_BASE_MODELS_CAP,
    base_models_entry,
    card_base_model_relation,
    card_base_models,
    distinct_bases,
)
from pitloom.extract.remote._hub_claims import HubRepo, card_claim, tag_claim
from pitloom.messages.files import warn_over_cap

__all__ = [
    "card_relation",
    "card_relations_at",
    "extract_base_models",
    "relation_claim",
    "tag_relations",
]

log = logging.getLogger(__name__)


def tag_relations(
    info_tags: list[str], where: str
) -> tuple[str | None, int | None, dict[str, str]]:
    """The relation of the first ``base_model:<relation>:<id>`` tag and its
    place, and the relation each such tag states of the base model its id
    names (the first tag's of an id named twice); at most
    :data:`~pitloom.core.base_models.BASE_MODEL_RELATION_TAGS_CAP` tags
    read, with one ``WARNING:`` naming the model *where* past them."""
    first: str | None = None
    first_at: int | None = None
    relations: dict[str, str] = {}
    read = 0
    for index, tag in enumerate(info_tags):
        relation, colon, of = tag.removeprefix("base_model:").partition(":")
        if not (tag.startswith("base_model:") and colon):
            continue
        if relation not in BASE_MODEL_RELATIONS:
            continue
        if read == BASE_MODEL_RELATION_TAGS_CAP.limit:
            cap = model_cap(BASE_MODEL_RELATION_TAGS_CAP, "huggingface")
            warn_over_cap(log, cap, where, f"the first {cap.limit} read")
            break
        read += 1
        if first is None:
            first, first_at = relation, index
        if of.strip():
            relations.setdefault(of.strip(), relation)
    return first, first_at, relations


def extract_base_models(
    hf_data: dict[str, Any], provenance: dict[str, str], repo: HubRepo
) -> list[str] | None:
    """The base models the card of *repo* states
    (:func:`~pitloom.core.base_models.card_base_models`), each once, at most
    :data:`~pitloom.core.base_models.MAX_BASE_MODELS`, with one ``WARNING:``
    naming the model when more are stated; their entry, one claim per base
    model, goes in *provenance*; ``[]``, with the claim of the empty list,
    when the card states the model has none; ``None`` when it states
    nothing."""
    stated = card_base_models(hf_data.get("card_data") or {})
    if stated is None:
        return None
    if not stated:  # the card states the model has none
        claim = card_claim(BASE_MODEL_FIELD, CARD_BASE_MODEL_POINTER, repo)
        provenance[BASE_MODEL_FIELD] = base_models_entry([claim], cut=False)
        return []
    cap = model_cap(CARD_BASE_MODELS_CAP, "huggingface")
    kept, cut = distinct_bases(stated, cap, repo.url)
    claims = [card_claim(BASE_MODEL_FIELD, b.location, repo) for b in kept]
    provenance[BASE_MODEL_FIELD] = base_models_entry(claims, cut=cut)
    return [base.text for base in kept]


def card_relations_at(
    hf_data: dict[str, Any], base_models: list[str] | None
) -> dict[int, tuple[str, ...]]:
    """The relation the card states (its ``base_model_relation``,
    :func:`~pitloom.core.base_models.card_base_model_relation`) of each of
    its *base_models*, by index; none when it states none."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    relation = card_base_model_relation(card_data.get("base_model_relation"))
    if relation is None or not base_models:
        return {}
    return dict.fromkeys(range(len(base_models)), (relation,))


def card_relation(
    card_data: Mapping[str, Any], extra_data: Mapping[str, Any]
) -> str | None:
    """The relation the card states of its base models
    (:func:`~pitloom.core.base_models.card_base_model_relation`), when it
    states some (*extra_data* holds ``hf.base_model``); else ``None``."""
    if "hf.base_model" not in extra_data:
        return None
    return card_base_model_relation(card_data.get("base_model_relation"))


def relation_claim(
    card_data: Mapping[str, Any],
    extra_data: Mapping[str, Any],
    relation_at: int | None,
    repo: HubRepo,
) -> cm.Claim:
    """The claim of the relation to the base models the model states: the
    card's (the originator's, ``declared``) when the card states it of its
    base models, else the first relation tag's (at *relation_at*): another party's, and
    ``inferred``, as the Hub may have inferred it."""
    if card_relation(card_data, extra_data):
        return card_claim(
            BASE_MODEL_RELATION_FIELD, CARD_BASE_MODEL_RELATION_POINTER, repo
        )
    return dataclasses.replace(
        tag_claim(BASE_MODEL_RELATION_FIELD, f"#/tags/{relation_at}"),
        basis=cm.INFERRED,
    )
