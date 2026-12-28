# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a model card's front matter states of the model's base models: its
``base_model`` and its ``base_model_relation``, read by one rule for a Hub
model's card and one beside a local model.

See also: :mod:`pitloom.core.base_models` (the base models of a model),
:mod:`pitloom.core.base_model_words` (a text that names no base model),
:mod:`pitloom.extract.remote._hub_base_models` (the Hub card) and
:mod:`pitloom.enrich._readme_base_models` (a local card).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.base_model_words import StatedBase, say_no_base, settle_bases
from pitloom.core.base_models import hub_relation
from pitloom.core.model_name_cap import MODEL_NAME_CAP, cap_model_name
from pitloom.core.repeated_objects import first_of_each
from pitloom.core.value_strength import is_real, strength_of
from pitloom.logging_config import once_path
from pitloom.messages import emit
from pitloom.messages.files import warn_over_cap
from pitloom.messages.model_fields import (
    BASE_RELATION_PLACEHOLDER_LINE,
    MODEL_FIELD_INVALID_BASE_PLACEHOLDER,
)
from pitloom.messages.text import (
    CARD_BASE_ITEMS_LINE,
    CARD_BASE_SHAPE_LINE,
    CARD_MALFORMED,
    CARD_RELATION_SHAPE_LINE,
)

__all__ = [
    "CardRelation",
    "CARD_BASE_MODEL_POINTER",
    "CARD_BASE_MODEL_RELATION_POINTER",
    "card_base_model_relation",
    "card_base_models",
    "say_unread_card_bases",
    "say_unread_card_relation",
]

log = logging.getLogger(__name__)

#: The key of a card's base models, and the JSON Pointer of the key.
_CARD_KEY: Final = "base_model"
CARD_BASE_MODEL_POINTER: Final = "#/base_model"
#: The JSON Pointer of a card's relation to its base models.
CARD_BASE_MODEL_RELATION_POINTER: Final = "#/base_model_relation"


class CardRelation(NamedTuple):
    """How a card says its model was derived from its base models: the
    *word*, and how it differs from the card's (*change*, for its claim;
    ``None``: as written)."""

    word: str
    change: cm.ChangeSteps | None = None


def _statements(value: object) -> Iterator[StatedBase]:
    """Each text of a card's ``base_model`` *value*, in order, with its
    pointer: a string is one (``#/base_model``), each string of a list one
    (``#/base_model/<index>``). An item that is no string is left out, as is
    a repeat of an object listed before it
    (:func:`~pitloom.core.repeated_objects.first_of_each`: a YAML alias)."""
    if isinstance(value, str):
        yield StatedBase(value, CARD_BASE_MODEL_POINTER)
    elif isinstance(value, list):
        for index, item in enumerate(first_of_each(value)):
            if isinstance(item, str):
                yield StatedBase(item, f"{CARD_BASE_MODEL_POINTER}/{index}")


def card_base_models(card: object) -> list[StatedBase] | None:
    """The base models a model card's front matter *card* states under
    ``base_model``, in order (:func:`_statements`). ``[]`` for an empty
    list, or for ``none`` beside no base model (the card states there is
    none); ``None`` when it states nothing: absent, another type, or no text
    that is not blank or a placeholder
    (:func:`~pitloom.core.base_model_words.settle_bases`; what is left out
    is said by :func:`say_unread_card_bases`). Each text is read once, so
    the cost of a list is bounded by the card's
    size, not by the expansion of its aliases. The list is walked whole
    (a reader's cap, :func:`~pitloom.core.base_models.distinct_bases`,
    bounds what is kept, not what
    is read); each text is kept as stated, its surrounding white space
    too (``gguf-py`` writes a GGUF entry from it so; each comparison
    strips it)."""
    value = card.get(_CARD_KEY) if isinstance(card, dict) else None
    if value == []:
        return []
    settled = settle_bases(_statements(value))
    return settled.named or (None if settled.none is None else [])


def say_unread_card_bases(value: object, card: str) -> None:
    """Say what of a card's ``base_model`` *value* names no model, naming
    the card *card* (a local card's path, a Hub model's page): one
    ``WARNING:`` for a value of another shape than a text or a list (a
    mapping, a number, true/false), and one for a list holding items that
    are no text (``card-malformed``), each once per card; one ``INFO:`` for
    each placeholder or ``none``
    (:func:`~pitloom.core.base_model_words.say_no_base`). ``None`` (no
    statement) and a text naming a model say nothing."""
    say_no_base(log, settle_bases(_statements(value)), card)
    if isinstance(value, list):
        unread = sum(not isinstance(item, str) for item in value)
        if unread:
            emit(
                log,
                CARD_MALFORMED,
                logging.WARNING,
                line=CARD_BASE_ITEMS_LINE,
                once=f"card-base-items:{once_path(card)}",
                file=card,
                number=unread,
            )
    elif value is not None and not isinstance(value, str):
        emit(
            log,
            CARD_MALFORMED,
            logging.WARNING,
            line=CARD_BASE_SHAPE_LINE,
            once=f"card-base-shape:{once_path(card)}",
            file=card,
        )


def card_base_model_relation(value: object) -> CardRelation | None:
    """A card's ``base_model_relation`` *value*: one of
    :data:`~pitloom.core.base_models.BASE_MODEL_RELATIONS`, in any letter
    case (:func:`~pitloom.core.base_models.hub_relation`), or any other
    word, kept as stated (its letter case too) on one line, cut as a model's
    name is (:func:`~pitloom.core.model_name_cap.cap_model_name`); ``None``
    when it states no relation: no text, blank, a placeholder or ``none``
    (said by :func:`say_unread_card_relation`)."""
    if not isinstance(value, str) or not is_real("base-model", value):
        return None
    text = " ".join(value.split())
    word = hub_relation(text)
    if word != text:
        return CardRelation(word, cm.ChangeSteps(kinds=(cm.CHANGE_FORM,)))
    if (word := cap_model_name(text)) != text:
        return CardRelation(word, cm.ChangeSteps(kinds=(cm.CHANGE_CUT,)))
    return CardRelation(word)


def say_unread_card_relation(value: object, card: str) -> None:
    """Say (one ``INFO:`` naming the card *card*, once per card) that its
    ``base_model_relation`` *value* is a placeholder or ``none``, which
    states no relation, or (one ``WARNING:``) that it is no text (a list, a
    number, true/false: ``card-malformed``) or that the word it states is
    cut; an absent or blank value and any other relation say nothing."""
    if value is not None and not isinstance(value, str):
        emit(
            log,
            CARD_MALFORMED,
            logging.WARNING,
            line=CARD_RELATION_SHAPE_LINE,
            once=f"card-base-relation-shape:{once_path(card)}",
            file=card,
        )
        return
    if is_real("base-model", value):
        if cap_model_name(word := " ".join(str(value).split())) != word:
            outcome = "base_model_relation cut"
            warn_over_cap(log, MODEL_NAME_CAP, card, outcome, once=True)
        return
    if strength_of("base-model", value) is None:
        return
    emit(
        log,
        MODEL_FIELD_INVALID_BASE_PLACEHOLDER,
        logging.INFO,
        line=BASE_RELATION_PLACEHOLDER_LINE,
        once=f"base-relation-placeholder:{once_path(card)}",
        file=card,
        entry=str(value).strip(),
    )
