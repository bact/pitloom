# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The models a model derives from, as each source states them.

A :class:`BaseModelReference` keeps what a source says of one base model as
precisely as it says it: the identifier as written, the organisation, name,
version and links a GGUF file states, and the derivation kind
(:data:`BASE_MODEL_RELATIONS`) only when a source states one (never
guessed). Only the assembler decides what SPDX can say of it.

:attr:`~pitloom.core.ai_metadata.AiModelMetadata.base_models` is tri-state:
``None`` when no source states anything about base models, ``[]`` when a
source states that there is none (a card's ``base_model: []``, a GGUF
``general.base_model.count`` of 0), else the references in stated order.

Two references name one base model when their identifiers have one
:func:`base_model_key` and neither states a version the other contradicts
(:func:`same_base_model`). :func:`fold_base_models` is the one fold of a
later (lower-precedence) source into an earlier one, for every route.

See also: :mod:`pitloom.extract.remote.huggingface_field` (the Hub route),
:mod:`pitloom.extract.ai_model._gguf_lineage` (GGUF),
:mod:`pitloom.enrich.readme` (a local card) and
:func:`pitloom.assemble.spdx3._ai_lineage.add_base_model_lineage`.
"""

from __future__ import annotations

import copy
import logging
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final, NamedTuple
from urllib.parse import urlsplit

from pitloom.core.dataset_metadata import DatasetReference
from pitloom.core.dataset_names import hub_name_key, is_hub_repo_id
from pitloom.core.internal_error import reraise_internal
from pitloom.core.provenance import (
    parse_provenance_value,
    provenance_segment,
    provenance_source,
)
from pitloom.messages.files import Cap, warn_over_cap

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

log = logging.getLogger(__name__)

__all__ = [
    "BASE_MODELS_CAP",
    "BASE_MODEL_RELATIONS",
    "DATASET_ROLE_METHOD",
    "ENRICHED_DATASETS_PREFIX",
    "ENRICHED_FIELD_PREFIX",
    "BaseModelFold",
    "BaseModelReference",
    "CapNotice",
    "base_model_key",
    "card_base_models",
    "card_relation",
    "base_model_datasets",
    "distinct_base_models",
    "finetune_role_provenance",
    "fold_base_models",
    "has_dataset_facts",
    "hub_model_id",
    "hub_model_name",
    "hub_model_page_id",
    "same_base_model",
]

#: The derivation kinds the Hugging Face Hub defines for ``base_model``
#: (``base_model_relation`` in a card, ``base_model:<kind>:<id>`` in its
#: tags). A source stating another value states none.
BASE_MODEL_RELATIONS: Final = frozenset({"finetune", "quantized", "merge", "adapter"})

#: The most base models read from one source: each is a package and a
#: relationship in the SBOM; a real merge lists a few dozen at most.
BASE_MODELS_CAP: Final = Cap(100, "item", "base-models")

#: The provenance ``Method`` of a dataset role derived from a base model's
#: derivation kind (a fine-tune's card datasets are its fine-tuning data).
DATASET_ROLE_METHOD: Final = "dataset_role_from_base_model_relation"

#: The enrichment field of a base model a run added, ``base_models:<id>``
#: (``after`` is ``<id>``); a field it filled is ``base_models:<id>.<field>``.
ENRICHED_FIELD_PREFIX: Final = "base_models:"

#: The enrichment field of the datasets a run read from a base model's own
#: card, ``base_model_datasets:<id>`` (``after`` lists the dataset names).
ENRICHED_DATASETS_PREFIX: Final = "base_model_datasets:"

#: The fields a later source may fill on a reference an earlier one holds.
_FILLED: Final = ("organization", "name", "version", "url", "repo_url", "relation")

#: The ``Source`` of a role derived from a kind with no provenance of its own
#: (a hand-built reference).
_NO_SOURCE: Final = "AiModelMetadata.base_models"

_HUB_HOST: Final = "huggingface.co"
#: First path segments of ``huggingface.co`` that are a site area, never a
#: model's owner.
_HUB_AREAS: Final = frozenset(
    {"api", "blog", "collections", "datasets", "docs", "papers", "spaces"}
)


@dataclass
class BaseModelReference:
    """One base model, as one source (or a fold of several) states it.

    Attributes:
        model_id: The identifier as stated: a Hub id (``owner/name``), a
            name, or a URL; a GGUF entry's Hub id derived from its
            ``repo_url`` (its provenance says so).
        organization: The organisation the source names, as written.
        name: The name the source states (a GGUF entry's ``name``).
        version: The version or revision the source states.
        url: A web page or paper of the base model (GGUF ``url``).
        repo_url: Its repository (GGUF ``repo_url``).
        relation: The derivation kind as stated, one of
            :data:`BASE_MODEL_RELATIONS`; ``None`` when no source states one.
        datasets: The datasets the base model's own card states (a Hub
            enrichment run reads them), as the base model's, never the
            scanned model's: ``None`` when none was read (offline, no
            enrichment, a base not on the Hub, a failed read), ``[]`` when
            its card was read and states none. Its provenance is
            ``provenance["datasets"]``. Not a field a later source fills
            (:func:`fold_base_models`).
        provenance: Field name (``model_id``, ``relation``, ``datasets``,
            ...) -> the provenance string of its value.
    """

    model_id: str
    organization: str | None = None
    name: str | None = None
    version: str | None = None
    url: str | None = None
    repo_url: str | None = None
    relation: str | None = None
    datasets: list[DatasetReference] | None = None
    provenance: dict[str, str] = field(default_factory=dict)


def hub_model_page_id(url: str) -> str | None:
    """The Hub id an ``http(s)://huggingface.co/<owner>/<name>`` model page
    *url* names (one or two path segments, no query or fragment, not a site
    area such as ``datasets/``); ``None`` for any other text."""
    if not url.lower().startswith(("http://", "https://")):
        return None
    try:
        parts = urlsplit(url)
    except ValueError as exc:  # a malformed address: no Hub page
        reraise_internal(exc)
        return None
    if parts.netloc.lower() != _HUB_HOST or parts.query or parts.fragment:
        return None
    path = parts.path.strip("/")
    if path.split("/", 1)[0].lower() in _HUB_AREAS:
        return None
    return path if path.count("/") <= 1 and is_hub_repo_id(path) else None


def hub_model_name(model_id: str) -> str:
    """The name of the package of the model *model_id* names: the Hub id of
    a Hub model page's address (:func:`hub_model_page_id`), else the whole
    identifier as spelt (``org-a/llama``, never ``llama``), so two owners'
    models of one name are two packages with two ids and registry keys. The
    one rule of a model read from the Hub and of a base model's stub."""
    stripped = model_id.strip()
    return hub_model_page_id(stripped) or stripped


def hub_model_id(reference: BaseModelReference) -> str | None:
    """The Hub repository id *reference* is known by: the address of a Hub
    model page (:func:`hub_model_page_id`) or a two-part Hub id
    (:func:`~pitloom.core.dataset_names.is_hub_repo_id`) it is identified
    by, else the Hub model page of its stated repository, else its one-part
    identifier when that is a Hub id (a legacy repository such as ``gpt2``,
    which a Model Provenance Kit name may spell too: a stated Hub page
    beats it). ``None`` for any other name, paper or address."""
    stated = reference.model_id.strip()
    page = hub_model_page_id(stated)
    if page is not None:
        return page
    if is_hub_repo_id(stated) and "/" in stated:
        return stated
    repository = hub_model_page_id((reference.repo_url or "").strip())
    if repository is not None:
        return repository
    return stated if is_hub_repo_id(stated) else None


def base_model_datasets(
    base_models: Iterable[BaseModelReference] | None,
) -> list[DatasetReference]:
    """The datasets the base models' own cards state, base by base, in order
    (a dataset two bases state is listed twice: each is one base's)."""
    return [d for reference in base_models or [] for d in reference.datasets or []]


def has_dataset_facts(model: AiModelMetadata) -> bool:
    """Whether *model* brings a dataset into its SBOM: its own, or one a
    base model's card states."""
    return bool(model.datasets) or bool(base_model_datasets(model.base_models))


def base_model_key(model_id: str) -> str:
    """What names one base model: a Hub model page's id, then the
    :func:`~pitloom.core.dataset_names.hub_name_key` of the identifier (a
    Hub id in lower case: the Hub redirects ``OpenAI-Community/GPT2`` to
    ``openai-community/gpt2``, measured 2026-11-28)."""
    stripped = model_id.strip()
    return hub_name_key(hub_model_page_id(stripped) or stripped)


def same_base_model(held: BaseModelReference, other: BaseModelReference) -> bool:
    """Whether *other* names the base model *held* names: one
    :func:`base_model_key`, and no two different versions stated (a
    reference that states none is another spelling of one that does)."""
    if base_model_key(held.model_id) != base_model_key(other.model_id):
        return False
    return (
        held.version is None or other.version is None or held.version == other.version
    )


# pylint: disable-next=too-few-public-methods
class CapNotice:
    """The one ``over-cap`` ``WARNING:`` of one input (*where*, the source)
    over *cap*, however many of its lists are cut: a Hub model's card and
    tags are two lists and their fold a third, one input."""

    def __init__(self, cap: Cap, where: str) -> None:
        self.cap: Cap = cap
        self.where: str = where
        self.said: bool = False

    def say(self) -> None:
        """Say the line, the first time only."""
        if not self.said:
            self.said = True
            limit = self.cap.limit
            warn_over_cap(log, self.cap, self.where, f"the first {limit} kept")


def distinct_base_models(
    references: Iterable[BaseModelReference],
    where: str,
    cap: Cap = BASE_MODELS_CAP,
    *,
    notice: CapNotice | None = None,
) -> list[BaseModelReference]:
    """*references* of one source, each base model once (a repeat fills
    what the first leaves unset, :func:`fold_base_models`), the first
    ``cap.limit`` of them; one ``WARNING:`` naming *where* (the source)
    when more are stated, through *notice* when given (one line for the
    lists of one input)."""
    notice = notice or CapNotice(cap, where)
    kept: list[BaseModelReference] = []
    for reference in references:
        if any(same_base_model(held, reference) for held in kept):
            fold_base_models(kept, [reference])
        elif len(kept) >= notice.cap.limit:
            notice.say()
            break
        else:
            kept.append(reference)
    return kept


class BaseModelFold(NamedTuple):
    """What :func:`fold_base_models` did."""

    #: The references after the fold (the earlier source's list, changed in
    #: place, or a new list when it held none).
    base_models: list[BaseModelReference] | None
    #: The references the later source added, in its order.
    added: list[BaseModelReference]
    #: Each (reference held, field) the later source filled.
    filled: list[tuple[BaseModelReference, str]]


def _fill(held: BaseModelReference, other: BaseModelReference) -> list[str]:
    """Fill each field of *held* that is unset from *other*, with its
    provenance; return the fields filled. A field both set is *held*'s:
    the earlier source is the more authoritative one."""
    filled: list[str] = []
    for name in _FILLED:
        theirs = getattr(other, name)
        if getattr(held, name) is None and theirs is not None:
            setattr(held, name, theirs)
            if name in other.provenance:
                held.provenance[name] = other.provenance[name]
            filled.append(name)
        elif theirs is not None and getattr(held, name) != theirs:
            log.debug("base model %s stated differently later; the first kept", name)
    return filled


def fold_base_models(
    held: list[BaseModelReference] | None,
    later: list[BaseModelReference] | None,
) -> BaseModelFold:
    """Fold the references of a *later* (lower-precedence) source into the
    *held* ones: a base model both name is one reference, *held*'s values
    kept and its gaps filled; one only *later* names is appended. *held*
    ``[]`` (a source stated there is none) stays empty; *held* ``None``
    takes *later* as it is. *later* is not changed: what it adds is copied."""
    if held is None:
        added = [copy.deepcopy(reference) for reference in later or []]
        return BaseModelFold(None if later is None else added, added, [])
    if not held:
        return BaseModelFold(held, [], [])
    added = []
    filled: list[tuple[BaseModelReference, str]] = []
    for reference in later or []:
        target = next((r for r in held if same_base_model(r, reference)), None)
        if target is None:
            copied = copy.deepcopy(reference)
            held.append(copied)
            added.append(copied)
        else:
            filled += [(target, name) for name in _fill(target, reference)]
    return BaseModelFold(held, added, filled)


def _card_ids(value: object) -> list[str] | None:
    """The base model ids a card's ``base_model`` states, stripped, in
    order: ``None`` when it states none (absent, blank, no list of text),
    ``[]`` for an empty list. An item that is no text is left out."""
    if isinstance(value, str):
        return [value.strip()] if value.strip() else None
    if not isinstance(value, list):
        if value is not None:
            log.debug("card base_model is not a string or a list; ignored")
        return None
    ids = [item.strip() for item in value if isinstance(item, str) and item.strip()]
    return ids if ids or not value else None


def card_relation(value: object) -> str | None:
    """A card's ``base_model_relation`` when it is one of
    :data:`BASE_MODEL_RELATIONS`; ``None`` otherwise."""
    if isinstance(value, str) and value.strip() in BASE_MODEL_RELATIONS:
        return value.strip()
    if value is not None:
        log.debug("card base_model_relation is not a known relation; ignored")
    return None


def card_base_models(
    card: Mapping[str, Any],
    field_provenance: Callable[[str], str],
    where: str,
    cap: Cap = BASE_MODELS_CAP,
    *,
    notice: CapNotice | None = None,
) -> list[BaseModelReference] | None:
    """The base models a model card's YAML *card* states: each id of
    ``base_model`` (a string or a list) once, in order, with the
    ``base_model_relation`` the card states for the model, if any, as the
    derivation kind of each. *field_provenance* gives the provenance of a
    card key; *where* names the card in the cap warning (said through
    *notice* when given). The one parse of every route that reads a card
    (the Hub's and a local one)."""
    ids = _card_ids(card.get("base_model"))
    if ids is None:
        return None
    relation = card_relation(card.get("base_model_relation"))
    references = []
    for model_id in ids:
        reference = BaseModelReference(
            model_id, provenance={"model_id": field_provenance("base_model")}
        )
        if relation is not None:
            reference.relation = relation
            reference.provenance["relation"] = field_provenance("base_model_relation")
        references.append(reference)
    return distinct_base_models(references, where, cap, notice=notice)


def finetune_role_provenance(
    base_models: list[BaseModelReference] | None,
) -> str | None:
    """The provenance of the dataset role ``finetunedOn`` for the datasets a
    model's card names, when the model states a base model with the
    derivation kind ``finetune`` (the first such): the ``Source`` and
    ``Field`` of that kind, the ``Method`` :data:`DATASET_ROLE_METHOD`;
    ``None`` when it states none, and the card's datasets are
    ``trainedOn``."""
    for reference in base_models or []:
        if reference.relation == "finetune":
            stated = parse_provenance_value(reference.provenance.get("relation", ""))
            role = provenance_source(stated.get("source", _NO_SOURCE))
            if "location" in stated:
                role = provenance_segment(role, "Field", stated["location"])
            return provenance_segment(role, "Method", DATASET_ROLE_METHOD)
    return None
