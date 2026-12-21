# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a model states, as each reader takes them: the text of
each, where it was read, each once, at most :data:`MAX_BASE_MODELS`, and
the one provenance entry of the field ``base_model`` (one claim per base
model, in the order kept).

:attr:`~pitloom.core.ai_metadata.AiModelMetadata.base_models` is tri-state:
``None`` when no source states a base model, ``[]`` when one states that
there is none (a card's ``base_model: []``, a GGUF
``general.base_model.count`` of 0), else the texts in stated order.

Each text is kept as spelt, once: the assembler folds the spellings of
one model (two letter cases of a Hub id, a Hub URL and its id) into one
package and one relationship, said by one ``INFO:``
(:mod:`pitloom.assemble.spdx3._ai_base_model`); their claims stay apart.

See also: :mod:`pitloom.extract.remote.huggingface_field` (the Hub card),
:mod:`pitloom.enrich.readme` (a local card) and
:mod:`pitloom.extract.ai_model._gguf_base_models` (a GGUF header).
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING, Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.base_model_display import BaseDetail, statement_is_own
from pitloom.core.base_model_fold import BaseFold, fold_bases
from pitloom.core.base_model_key import base_model_identity
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.repeated_objects import first_of_each
from pitloom.messages import emit
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.text import (
    CARD_BASE_ITEMS_LINE,
    CARD_BASE_SHAPE_LINE,
    CARD_MALFORMED,
)

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

__all__ = [
    "BASE_MODEL_FIELD",
    "BASE_MODEL_RELATIONS",
    "BASE_MODEL_RELATION_FIELD",
    "BASE_MODELS_ENRICHED",
    "BASE_MODEL_RELATION_TAGS_CAP",
    "CARD_BASE_MODEL_POINTER",
    "CARD_BASE_MODEL_RELATION_POINTER",
    "CARD_NO_BASE_DRAWN_NOTE",
    "CARD_NO_BASE_RELATION_NOTE",
    "CARD_RELATION_UNAPPLIED_NOTES",
    "CARD_STATES_NO_BASE_NOTE",
    "CARD_UNAPPLIED_RELATION_NOTE",
    "CARD_BASE_MODELS_CAP",
    "MAX_BASE_MODELS",
    "ModelRelations",
    "RELATION_ADAPTER",
    "RELATION_CONVERTED",
    "RELATION_FINETUNE",
    "RELATION_MERGE",
    "RELATION_QUANTIZED",
    "BaseRelations",
    "StatedBase",
    "base_models_entry",
    "base_relations",
    "card_base_model_relation",
    "card_base_models",
    "distinct_bases",
    "model_bases",
    "say_unread_card_bases",
    "stated_base_models",
    "stated_bases",
]

log = logging.getLogger(__name__)

#: The field key of the claims of a model's base models.
BASE_MODEL_FIELD: Final = "base_model"
#: The field key of the claims of how a model was derived from its base
#: models (a card's ``base_model_relation``, a Hub tag, a GGUF source).
BASE_MODEL_RELATION_FIELD: Final = "base_model_relation"

#: How a model was derived from a base model, as a source states it: the
#: Hub's four words (a card's ``base_model_relation``, a
#: ``base_model:<relation>:<id>`` tag), and ``converted`` for the model a
#: GGUF file was converted from (``general.source.*``).
RELATION_FINETUNE: Final = "finetune"
RELATION_ADAPTER: Final = "adapter"
RELATION_QUANTIZED: Final = "quantized"
RELATION_MERGE: Final = "merge"
RELATION_CONVERTED: Final = "converted"
#: The kinds of relation to a base model the Hugging Face Hub defines (a
#: card's ``base_model_relation``, a ``base_model:<relation>:<id>`` tag).
#: A source stating another value states none.
BASE_MODEL_RELATIONS: Final = frozenset(
    {RELATION_FINETUNE, RELATION_QUANTIZED, RELATION_MERGE, RELATION_ADAPTER}
)

#: The list field an enrichment record names a base model it adds by,
#: ``base_models:<text>`` (:class:`~pitloom.enrich.base.EnrichedField`).
BASE_MODELS_ENRICHED: Final = "base_models"

#: The most base models read from one source: each is a package and a
#: relationship in the SBOM; a real merge names a few dozen at most.
MAX_BASE_MODELS: Final = 100

#: The cap of the base models one model card names (a Hub or a local one).
CARD_BASE_MODELS_CAP: Final = Cap(MAX_BASE_MODELS, "entry", "model-card-base-models")
#: The cap of the relation tags (``base_model:<relation>:<id>``) read of one
#: Hub model: each is compared with every base model it states.
BASE_MODEL_RELATION_TAGS_CAP: Final = Cap(
    MAX_BASE_MODELS, "entry", "base-model-relation-tags"
)

#: The key of a card's base models, and the JSON Pointer of the key.
_CARD_KEY: Final = "base_model"
CARD_BASE_MODEL_POINTER: Final = "#/base_model"
#: The JSON Pointer of a card's relation to its base models.
CARD_BASE_MODEL_RELATION_POINTER: Final = "#/base_model_relation"
#: The ``Note`` of the claim of a card's ``base_model_relation`` when the
#: card names no base model: the relation is then stated of the base models
#: the model file names, and of the dataset role it implies.
CARD_NO_BASE_RELATION_NOTE: Final = "relation from the card, which names no base model"
#: The ``Note`` of that claim when each base model the SBOM draws already
#: has a relation (a GGUF ``converted`` source, a library caller's one
#: relation): the claim is recorded, stated of no base model. ``, `` joins
#: the parts, as it joins a dataset role's ``Note`` to this one: a ``;``
#: would be written ``\u003b`` in a provenance comment.
CARD_UNAPPLIED_RELATION_NOTE: Final = (
    f"{CARD_NO_BASE_RELATION_NOTE}, not applied: each base has a relation"
)
#: The ``Note`` of that claim when the SBOM draws no base model at all.
CARD_NO_BASE_DRAWN_NOTE: Final = (
    f"{CARD_NO_BASE_RELATION_NOTE}, not applied: no base model drawn"
)
#: The ``Note`` of the claim of a card's ``base_model_relation`` when the
#: card states there is no base model (``base_model: []``): recorded,
#: stated of no base model.
CARD_STATES_NO_BASE_NOTE: Final = "the card states no base model"
#: The notes of a card's relation claim stated of no base model.
CARD_RELATION_UNAPPLIED_NOTES: Final = frozenset(
    {
        CARD_UNAPPLIED_RELATION_NOTE,
        CARD_NO_BASE_DRAWN_NOTE,
        CARD_STATES_NO_BASE_NOTE,
    }
)


class StatedBase(NamedTuple):
    """One base model as a source states it: its *text* (a card's as stated,
    white space and all; a GGUF entry's stripped), the
    *location* it was read at (a JSON Pointer of a card, or the GGUF keys of
    its entry that state it) and the *detail* a GGUF entry states beside
    the text (``None``: a source that states none)."""

    text: str
    location: str | tuple[str, ...]
    detail: BaseDetail | None = None


def card_base_models(card: object) -> Iterable[StatedBase] | None:
    """The base models a model card's front matter *card* states under
    ``base_model``, in order: a string is one (``#/base_model``), each
    string of a list one (``#/base_model/<index>``). ``[]`` for an empty
    list (the card states there is none); ``None`` when it states none:
    absent, blank, another type, or a list with no string that is not
    blank. An entry that is no string or is blank is left out, silently,
    as is a repeat of an object listed before it
    (:func:`~pitloom.core.repeated_objects.first_of_each`: a YAML alias), so
    each text is read once and the cost of a list is bounded by the card's
    size, not by the expansion of its aliases. The list is walked whole
    (a reader's cap, :func:`distinct_bases`, bounds what is kept, not what
    is read); each text is kept as stated, its surrounding white space
    too (``gguf-py`` writes a GGUF entry from it so; each comparison
    strips it)."""
    value = card.get(_CARD_KEY) if isinstance(card, dict) else None
    if isinstance(value, str):
        blank = not value or value.isspace()
        return None if blank else [StatedBase(value, CARD_BASE_MODEL_POINTER)]
    if not isinstance(value, list):
        return None
    if not value:
        return []
    named = [
        (index, item)
        for index, item in enumerate(first_of_each(value))
        if isinstance(item, str) and item and not item.isspace()
    ]
    if not named:
        return None
    return (
        StatedBase(item, f"{CARD_BASE_MODEL_POINTER}/{index}") for index, item in named
    )


def say_unread_card_bases(value: object, card: str) -> None:
    """Say what of a card's ``base_model`` *value* names no model, naming
    the card *card* (a local card's path, a Hub model's page): one
    ``WARNING:`` for a value of another shape than a text or a list (a
    mapping, a number, true/false), and one for a list holding items that
    are no text (``card-malformed``), each once per card. ``None`` (no
    statement) and a text say nothing."""
    if isinstance(value, list):
        unread = sum(not isinstance(item, str) for item in value)
        if unread:
            emit(
                log,
                CARD_MALFORMED,
                logging.WARNING,
                line=CARD_BASE_ITEMS_LINE,
                once=f"card-base-items:{card}",
                file=card,
                number=unread,
            )
    elif value is not None and not isinstance(value, str):
        emit(
            log,
            CARD_MALFORMED,
            logging.WARNING,
            line=CARD_BASE_SHAPE_LINE,
            once=f"card-base-shape:{card}",
            file=card,
        )


def card_base_model_relation(value: object) -> str | None:
    """A card's ``base_model_relation`` *value* when it is one of
    :data:`BASE_MODEL_RELATIONS` as written (white space around it
    stripped); ``None`` for any other value, silently: the card states no
    relation the Hub defines."""
    if isinstance(value, str) and value.strip() in BASE_MODEL_RELATIONS:
        return value.strip()
    return None


def distinct_bases(
    stated: Iterable[StatedBase],
    cap: Cap,
    where: str,
    *,
    held: Iterable[str] = (),
    say_on: logging.Logger | None = None,
) -> tuple[list[StatedBase], bool]:
    """Each base model of *stated* once (by its text, as spelt, and its
    detail), in order, leaving out one the texts *held* already spell; the
    first ``cap.limit`` of them, and whether more were stated (one
    ``WARNING:`` naming *where*, on *say_on*, a reader's logger so that a
    model scan relays it, or this module's). Another spelling of one model
    (a letter case, a Hub URL) is kept with its claim: the assembler folds
    it, and says so."""
    seen: set[tuple[str, BaseDetail | None]] = {(text, None) for text in held}
    kept: list[StatedBase] = []
    for base in stated:
        if (base.text, base.detail) in seen:
            continue
        if len(kept) >= cap.limit:
            warn_over_cap(say_on or log, cap, where, f"the first {cap.limit} kept")
            return kept, True
        seen.add((base.text, base.detail))
        kept.append(base)
    return kept, False


def base_models_entry(claims: Sequence[cm.Claim], *, cut: bool) -> ClaimEntry:
    """The provenance entry of a model's base models: one claim per base
    model kept, in order; *cut*: more were stated than kept, said on the
    last claim (``Change: cut``: the list ends there).

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claims_entry`.
    """
    kept = list(claims)
    if cut and kept:
        kept[-1] = dataclasses.replace(
            kept[-1], change=cm.ChangeSteps(kinds=(cm.CHANGE_CUT,))
        )
    return claims_entry(*kept)


def stated_base_models(model: AiModelMetadata) -> list[str]:
    """The base models *model* states, in order:
    :attr:`~pitloom.core.ai_metadata.AiModelMetadata.base_models`, else the
    ones its Hub part ``hf.base_model`` names, one text or a list of them
    (a model built with that part alone; an item that is no text left
    out)."""
    if model.base_models is not None:
        return list(model.base_models)
    part = model.extra_data.get("hf.base_model")
    if isinstance(part, list):
        return [item for item in part if isinstance(item, str)]
    return [part] if isinstance(part, str) else []


def stated_bases(model: AiModelMetadata) -> list[tuple[str, BaseDetail | None]]:
    """Each base model *model* states (:func:`stated_base_models`), in
    order, with the detail its source states beside it
    (:attr:`~pitloom.core.ai_metadata.AiModelMetadata.base_model_details`;
    ``None``: none)."""
    details = model.base_model_details
    return [
        (text, details.get(index))
        for index, text in enumerate(stated_base_models(model))
    ]


class ModelBases(NamedTuple):
    """A model's base models as every route counts them (:func:`model_bases`):
    each statement that is a base model, by its index in the model's list,
    its text stripped (*stated*); the index of each that names the model
    itself (*own*); and the fold of *stated* (*fold*, its indices into
    *stated*)."""

    stated: list[tuple[int, tuple[str, BaseDetail | None]]]
    own: list[int]
    fold: BaseFold


def model_bases(model: AiModelMetadata, own_key: str) -> ModelBases:
    """The base models *model* (whose name compares as *own_key*) states
    (:func:`stated_bases`), each text stripped (``gguf-py``'s entry
    written from its text as stated), a blank one left out, one
    naming the model itself
    (:func:`~pitloom.core.base_model_display.statement_is_own`) set aside,
    and the rest folded into base models
    (:func:`~pitloom.core.base_model_fold.fold_bases`): what the
    assembler draws, an enrichment run adds and the Model Provenance Kit
    counts."""
    stated: list[tuple[int, tuple[str, BaseDetail | None]]] = []
    raws: list[str] = []
    own: list[int] = []
    for index, (raw, detail) in enumerate(stated_bases(model)):
        text = raw.strip()
        if not text:
            continue
        if statement_is_own(own_key, text, detail):
            own.append(index)
        else:
            stated.append((index, (text, detail)))
            raws.append(raw)
    return ModelBases(stated, own, fold_bases([s for _, s in stated], raws))


class BaseRelations(NamedTuple):
    """How a model was derived from one base model it draws: the
    *relations* stated of it (none: ``()``), and the id of the Hub relation
    tag that states them (*tag*; ``None``: a source states them of the
    base it names, or a library caller of every base)."""

    relations: tuple[str, ...]
    tag: str | None = None


class ModelRelations(NamedTuple):
    """The relations of each base model of a fold, in its order
    (*per_base*), and the id of each Hub relation tag, in tag order, that
    names none of them (*unmatched*: its relation is on no edge)."""

    per_base: list[BaseRelations]
    unmatched: list[str]


def _stated_relations(model: AiModelMetadata, bases: ModelBases) -> list[set[str]]:
    """What the statements naming each base model of *bases* state of it
    (:attr:`~pitloom.core.ai_metadata.AiModelMetadata.base_model_relations_at`),
    a statement naming several of each of them."""
    groups = bases.fold.groups
    stated: list[set[str]] = [set() for _ in groups]
    at = model.base_model_relations_at
    for position, group in enumerate(groups):
        for member in group.members:
            stated[position].update(at.get(bases.stated[member][0], ()))
    for member, positions in bases.fold.shared:
        for position in positions:
            stated[position].update(at.get(bases.stated[member][0], ()))
    return stated


def base_relations(model: AiModelMetadata, bases: ModelBases) -> ModelRelations:
    """The relations *model* states of each base model of *bases*
    (:func:`model_bases`), in the order of its fold: what the statements
    naming it state (a card's relation of each base the card names, or of
    the file's when it names none; ``converted`` of a GGUF file's source;
    :func:`_stated_relations`);
    when they state none, the first relation tag's whose id names it
    (:attr:`~pitloom.core.ai_metadata.AiModelMetadata.base_model_relations`,
    each tag's identity computed once; none names it: none); when the
    model states no such tags (``None``), its one relation of every base
    model. The rule the assembler puts a relation on each ``descendantOf``
    by; with the tags that name no base model."""
    groups = bases.fold.groups
    stated = _stated_relations(model, bases)
    tags = model.base_model_relations
    one = model.base_model_relation or model.extra_data.get("hf.base_model_relation")
    keyed = [(base_model_identity(of), of, rel) for of, rel in (tags or {}).items()]
    found: list[BaseRelations] = []
    for position, group in enumerate(groups):
        if stated[position]:
            found.append(BaseRelations(tuple(sorted(stated[position]))))
        elif tags is None:
            found.append(BaseRelations((str(one),) if one else ()))
        else:
            found.append(
                next(
                    (
                        BaseRelations((rel,), of)
                        for keys, of, rel in keyed
                        if keys & group.identity.keys
                    ),
                    BaseRelations(()),
                )
            )
    unmatched = [
        of
        for keys, of, _ in keyed
        if not any(keys & group.identity.keys for group in groups)
    ]
    return ModelRelations(found, unmatched)
