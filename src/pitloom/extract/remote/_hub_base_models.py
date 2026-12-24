# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models of a Hugging Face Hub model and how it was derived from
them: the card's ``base_model`` list and ``base_model_relation``, the Hub's
``base_model:<relation>:<id>`` tags, and the claim of each.

See also: :mod:`pitloom.extract.remote.huggingface_field` (the other
fields) and :mod:`pitloom.core.base_model_card` (the card's words).
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Mapping
from typing import Any, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.base_model_card import (
    CARD_BASE_MODEL_POINTER,
    CARD_BASE_MODEL_RELATION_POINTER,
    CardRelation,
    card_base_model_relation,
    card_base_models,
    say_unread_card_bases,
    say_unread_card_relation,
)
from pitloom.core.base_model_key import base_model_identity
from pitloom.core.base_model_statements import (
    BaseStatement,
    RelationStatements,
)
from pitloom.core.base_model_words import base_strength
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    BASE_MODEL_RELATION_FIELD,
    BASE_MODEL_RELATION_TAGS_CAP,
    BASE_MODEL_RELATIONS,
    CARD_BASE_MODELS_CAP,
    CARD_NO_BASE_DRAWN_NOTE,
    CARD_STATES_NO_BASE_NOTE,
    base_models_entry,
    distinct_bases,
    hub_relation,
    leaves_no_tag,
)
from pitloom.core.source_metadata import model_cap
from pitloom.core.value_strength import Strength
from pitloom.extract.remote._hub_claims import HubRepo, card_claim, tag_claim
from pitloom.messages import emit
from pitloom.messages.files import warn_over_cap
from pitloom.messages.model_fields import MODEL_FIELD_CONFLICT_BASE_RELATION_TAGS

__all__ = [
    "card_relation",
    "card_relation_statements",
    "card_relations_at",
    "extract_base_models",
    "relation_claims",
    "tag_relation_conflicts",
    "tag_relations",
    "tag_statements",
    "unapplied_relation",
]

log = logging.getLogger(__name__)


class RelationTag(NamedTuple):
    """One ``base_model:<relation>:<id>`` tag read: its place in the tag
    list (*at*), the base model id it names (*of*) and its *relation*."""

    at: int
    of: str
    relation: str


class TagRelations(NamedTuple):
    """The relation tags of a model: the first one's relation and place,
    the relation each id is first named with, and every tag read, in
    order."""

    first: str | None
    first_at: int | None
    relations: dict[str, str]
    tags: tuple[RelationTag, ...]


def tag_relations(info_tags: list[str], where: str) -> TagRelations:
    """The relation of the first ``base_model:<relation>:<id>`` tag and its
    place, the relation each such tag states of the base model its id
    names (the first tag's of an id named twice; none of a placeholder,
    :func:`~pitloom.core.base_model_words.base_strength`), and each tag
    read; at
    most :data:`~pitloom.core.base_models.BASE_MODEL_RELATION_TAGS_CAP`
    tags read, with one ``WARNING:`` naming the model *where* past them."""
    first: str | None = None
    first_at: int | None = None
    relations: dict[str, str] = {}
    tags: list[RelationTag] = []
    read = 0
    for index, tag in enumerate(info_tags):
        relation, colon, of = tag.removeprefix("base_model:").partition(":")
        if not (tag.startswith("base_model:") and colon):
            continue
        relation = hub_relation(relation)
        if relation not in BASE_MODEL_RELATIONS:
            continue
        if read == BASE_MODEL_RELATION_TAGS_CAP.limit:
            cap = model_cap(BASE_MODEL_RELATION_TAGS_CAP, "huggingface")
            warn_over_cap(log, cap, where, f"the first {cap.limit} read")
            break
        read += 1
        if first is None:
            first, first_at = relation, index
        if base_strength(of) is Strength.REAL:
            relations.setdefault(of.strip(), relation)
            tags.append(RelationTag(index, of.strip(), relation))
    return TagRelations(first, first_at, relations, tuple(tags))


def extract_base_models(
    hf_data: dict[str, Any], provenance: dict[str, str], repo: HubRepo, *, card: str
) -> list[str] | None:
    """The base models the card of *repo* states
    (:func:`~pitloom.core.base_model_card.card_base_models`), each once, at most
    :data:`~pitloom.core.base_models.MAX_BASE_MODELS`, with one ``WARNING:``
    naming the model when more are stated; their entry, one claim per base
    model, goes in *provenance*; ``[]``, with the claim of the empty list,
    when the card states the model has none; ``None`` when it states
    nothing. What of the card's ``base_model`` names no model is said, as
    of a local card, naming the card by the repository id it was read
    from, *card*, as a card that does not parse is named
    (:func:`~pitloom.core.base_model_card.say_unread_card_bases`), and so
    is a relation that states none
    (:func:`~pitloom.core.base_model_card.say_unread_card_relation`)."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    say_unread_card_relation(card_data.get("base_model_relation"), card)
    say_unread_card_bases(card_data.get("base_model"), card)
    stated = card_base_models(card_data)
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
    :func:`~pitloom.core.base_model_card.card_base_model_relation`) of each of
    its *base_models*, by index; none when it states none."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    relation = card_base_model_relation(card_data.get("base_model_relation"))
    if relation is None or not base_models:
        return {}
    return dict.fromkeys(range(len(base_models)), (relation.word,))


def card_relation(hf_data: Mapping[str, Any]) -> CardRelation | None:
    """The relation the card states
    (:func:`~pitloom.core.base_model_card.card_base_model_relation`);
    ``None`` when it has no ``base_model`` and the Hub has a ``base_model:``
    tag, which then says what the relation is to."""
    card_data = hf_data.get("card_data") or {}
    tags = (hf_data.get("hub_info") or {}).get("tags") or ()
    if card_data.get("base_model") is None and any(
        str(tag).startswith("base_model:") for tag in tags
    ):
        return None
    return card_base_model_relation(card_data.get("base_model_relation"))


def _drawn(base_models: list[str] | None, own_url: str) -> list[str] | None:
    """The *base_models* but the model at *own_url* itself; ``None`` when a
    card names that alone, as when it names none."""
    own = base_model_identity(own_url)
    others = [b for b in base_models or () if not base_model_identity(b) & own]
    return others or (None if base_models else base_models)


def unapplied_relation(
    hf_data: Mapping[str, Any], base_models: list[str] | None, own_url: str
) -> str | None:
    """The relation the card states when it names no base model but the
    model at *own_url* itself (*base_models*): recorded, stated of none, as a
    local card's is."""
    stated = card_relation(hf_data)
    return None if _drawn(base_models, own_url) or stated is None else stated.word


def relation_claims(
    stated: CardRelation | None,
    base_models: list[str] | None,
    relation_at: int | None,
    tags: tuple[RelationTag, ...],
    repo: HubRepo,
) -> list[cm.Claim]:
    """The claims of the relation to the base models the model states: the
    card's (*stated*; the originator's, ``declared``), then, when its word
    leaves a tag's
    (:func:`~pitloom.core.base_models.leaves_no_tag`), that of the first of
    the relation *tags* naming each base model, which is drawn beside it
    (:func:`~pitloom.core.base_models.base_relations`). A card that names no
    base model but the model itself (*base_models* ``None``, or ``[]``: it
    states there is none) has its relation recorded of none, noted so, as a
    local card's is, and the first tag's beside it when its word leaves one;
    one that states no relation leaves the first tag's alone (at
    *relation_at*; ``None``: no tag). A tag's is another party's, and
    ``inferred``, as the Hub may have inferred it."""
    base_models = _drawn(base_models, repo.url)
    first = [] if relation_at is None else [_tag_relation_claim(relation_at)]
    if stated is None:
        return first
    note = None
    if not base_models:
        states_none = base_models is not None
        note = CARD_STATES_NO_BASE_NOTE if states_none else CARD_NO_BASE_DRAWN_NOTE
    claims = [dataclasses.replace(_card_relation_claim(stated, repo), note=note)]
    if leaves_no_tag(stated.word):
        return claims
    if not base_models:
        return claims + first
    named = {naming[0].at for base in base_models if (naming := _naming(tags, base))}
    return claims + [_tag_relation_claim(at) for at in sorted(named)]


def _card_relation_claim(stated: CardRelation, repo: HubRepo) -> cm.Claim:
    """The claim of the relation the card of *repo* states (*stated*)."""
    claim = card_claim(
        BASE_MODEL_RELATION_FIELD, CARD_BASE_MODEL_RELATION_POINTER, repo
    )
    return dataclasses.replace(claim, change=stated.change)


def _tag_relation_claim(at: int) -> cm.Claim:
    """The claim of the relation the tag at *at* states: another party's,
    ``inferred``."""
    return dataclasses.replace(
        tag_claim(BASE_MODEL_RELATION_FIELD, f"#/tags/{at}"), basis=cm.INFERRED
    )


def _naming(tags: tuple[RelationTag, ...], base: str) -> list[RelationTag]:
    """The *tags* whose id names the base model *base*, in tag order."""
    keys = base_model_identity(base)
    return [tag for tag in tags if base_model_identity(tag.of) & keys]


def _tag_statement(tag: RelationTag) -> BaseStatement:
    """The statement of the relation of *tag*."""
    return BaseStatement(tag.relation, _tag_relation_claim(tag.at))


def card_relation_statements(
    stated: CardRelation | None, base_models: list[str] | None, repo: HubRepo
) -> tuple[RelationStatements, ...]:
    """The relation the card states (*stated*) of each of its *base_models*,
    with its claim; none when it states none."""
    if stated is None:
        return ()
    one = BaseStatement(stated.word, _card_relation_claim(stated, repo))
    return tuple(RelationStatements(base, (one,)) for base in base_models or ())


def tag_statements(tags: tuple[RelationTag, ...]) -> tuple[RelationStatements, ...]:
    """The statement of each of the relation *tags*, of the id it names, in
    tag order, whatever base models the card states: a library caller or a
    local card may state one of them later."""
    return tuple(RelationStatements(tag.of, (_tag_statement(tag),)) for tag in tags)


def tag_relation_conflicts(
    tags: tuple[RelationTag, ...],
    base_models: list[str] | None,
    card_states_relation: bool,
    where: str,
) -> tuple[RelationStatements, ...]:
    """The disagreements of the relation *tags* naming one of the
    *base_models* (each in any spelling) with two relations, when the card
    states none that leaves no tag's (*card_states_relation* false): the
    statements of each such base model, in tag order; one ``INFO:``
    naming the model *where*, how many base models and the first."""
    if card_states_relation or not tags:
        return ()
    conflicts: list[RelationStatements] = []
    first: tuple[str, str] | None = None
    for base in dict.fromkeys(b.strip() for b in base_models or () if b.strip()):
        naming = _naming(tags, base)
        if len({tag.relation for tag in naming}) < 2:
            continue
        first = first or (base, naming[0].relation)
        statements = tuple(_tag_statement(tag) for tag in naming)
        conflicts.append(RelationStatements(base, statements))
    if first is not None:
        emit(
            log,
            MODEL_FIELD_CONFLICT_BASE_RELATION_TAGS,
            logging.INFO,
            format="huggingface",
            file=where,
            number=len(conflicts),
            base=first[0],
            kept=first[1],
        )
    return tuple(conflicts)
