# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Field-extraction helpers for Hugging Face model metadata.

Each function here maps some slice of the raw data gathered by
:func:`pitloom.extract.remote.huggingface_fetch._fetch_all_hf_data` onto fields of
:class:`~pitloom.core.ai_metadata.AiModelMetadata`, populating *provenance*
in-place as it goes.

See also: :mod:`pitloom.extract.remote.huggingface` (public facade),
:mod:`pitloom.extract.remote.huggingface_fetch` (Hugging Face Hub I/O and license
resolution), :mod:`pitloom.extract.remote.huggingface_hub_info` (the owner,
parameter count and revision the Hub states),
:mod:`pitloom.extract.remote._hub_claims` (the typed claim behind each entry),
:mod:`pitloom.extract.remote._hub_domain_tags` (the task names) and
:mod:`pitloom.extract.remote._hub_config_fields` (the config files' fields).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from types import MappingProxyType
from typing import Any, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import model_cap
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    BASE_MODEL_RELATION_TAGS_CAP,
    CARD_BASE_MODEL_POINTER,
    CARD_BASE_MODELS_CAP,
    base_models_entry,
    card_base_models,
    distinct_bases,
)
from pitloom.core.dataset_metadata import DatasetReference
from pitloom.core.dataset_names import CARD_DATASETS_CAP
from pitloom.core.hub_dataset_id import CardDatasetSource, hub_card_datasets
from pitloom.core.model_keys import DATASET_KEY
from pitloom.core.repeated_objects import first_of_each
from pitloom.extract.dataset.values import stated_texts
from pitloom.extract.remote._card_description import card_paragraph
from pitloom.extract.remote._hub_claims import (
    HubRepo,
    card_claim,
    hub_entry,
    name_claim,
    tag_claim,
)
from pitloom.extract.remote._hub_domain_tags import DOMAIN_TAGS as _DOMAIN_TAGS
from pitloom.extract.remote._hub_part_claims import (
    EXTRA_DATA,
    extra_data_claims,
    extra_lists_claims,
    table_entry,
)
from pitloom.messages.files import warn_over_cap

log = logging.getLogger(__name__)

# Sentinel used by some tokenizers for "unlimited" context length
_TOKENIZER_MAX_LEN_UNLIMITED = 10**20

# Relation keywords that can appear in ``base_model:{relation}:{id}`` Hub tags.
_BASE_MODEL_RELATIONS: frozenset[str] = frozenset(
    {"finetune", "quantized", "merge", "adapter"}
)


class _InfoTagData(NamedTuple):
    """Structured data extracted from prefix-encoded Hub API tags."""

    base_model_relation: str | None
    arxiv_ids: list[str]
    doi_val: str | None
    info_dataset_ids: list[str]
    #: The place in the tag list of the tag each value was read from
    #: (a dataset id: of the first tag naming it).
    relation_at: int | None = None
    doi_at: int | None = None
    dataset_at: Mapping[str, int] = MappingProxyType({})
    #: The relation each relation tag (``base_model:<rel>:<id>``) states of
    #: the base model its id names, in tag order, the first tag's for an id
    #: named twice; ``None`` when there is no such tag.
    relations: Mapping[str, str] | None = None


def _extract_description(
    hf_data: dict[str, Any],
    provenance: dict[str, str],
    repo: HubRepo,
) -> str | None:
    """Return prose description from the model card of *repo*, or
    ``None``; one cut short says so (``Change: cut``)."""
    card_text: str | None = hf_data.get("card_text")
    if not card_text:
        return None
    found = card_paragraph(card_text)
    if found is None or not found.text:
        return None
    provenance["description"] = hub_entry(
        card_claim(
            "description",
            None,
            repo,
            parsed=cm.TECHNIQUE_FIRST_PARAGRAPH,
            cut=found.cut,
        )
    )
    return found.text


def _relations(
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
        if relation not in _BASE_MODEL_RELATIONS:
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


def _parse_info_tags(info_tags: list[str], where: str) -> _InfoTagData:
    """Parse prefix-encoded metadata from Hub API computed tags of the
    model *where* (its URL, as a warning names it)."""
    base_model_relation, relation_at, relations = _relations(info_tags, where)
    arxiv_ids: list[str] = []
    doi_val: str | None = None
    info_dataset_ids: list[str] = []
    doi_at: int | None = None
    dataset_at: dict[str, int] = {}

    for index, tag in enumerate(info_tags):
        if tag.startswith("arxiv:"):
            arxiv_id = tag[6:].strip()
            if arxiv_id:
                arxiv_ids.append(arxiv_id)
        elif tag.startswith("doi:"):
            doi_val = tag[4:].strip() or None
            doi_at = index
        elif tag.startswith("dataset:"):
            ds_id = tag[8:].strip()
            if ds_id:
                info_dataset_ids.append(ds_id)
                dataset_at.setdefault(ds_id, index)

    return _InfoTagData(
        base_model_relation=base_model_relation,
        relations=None if base_model_relation is None else relations,
        arxiv_ids=arxiv_ids,
        doi_val=doi_val,
        info_dataset_ids=info_dataset_ids,
        relation_at=relation_at,
        doi_at=doi_at,
        dataset_at=dataset_at,
    )


def _extract_domains(
    hf_data: dict[str, Any],
    provenance: dict[str, str],
    repo: HubRepo,
) -> list[str]:
    """Return task/capability domains for ``AiModelUsage.domains``, as the
    card of *repo* states them: its ``pipeline_tag``, then each of its
    ``tags`` that is a task name."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    usage_domains: list[str] = []
    read_at: list[str] = []
    pipeline_tag = card_data.get("pipeline_tag")
    if pipeline_tag:
        usage_domains.append(str(pipeline_tag))
        read_at.append("#/pipeline_tag")
    for tag in card_data.get("tags") or []:
        tag_str = str(tag)
        if tag_str in _DOMAIN_TAGS and tag_str not in usage_domains:
            usage_domains.append(tag_str)
            if "#/tags" not in read_at:
                read_at.append("#/tags")
    if read_at:
        note: str | None = None
        if "#/tags" in read_at:
            note = "task names only"
        pointer: str | tuple[str, ...] = tuple(read_at)
        if len(read_at) == 1:
            pointer = read_at[0]
        provenance["domain"] = hub_entry(card_claim("domain", pointer, repo, note=note))
    return usage_domains


def _each_once(value: object) -> object:
    """A card's list *value* with each repeat of an object listed before
    it as ``None``
    (:func:`~pitloom.core.repeated_objects.first_of_each`: a YAML alias
    names one text many times, and a reader walking each item would copy
    it each time); any other value as it is."""
    return first_of_each(value) if isinstance(value, list) else value


def _card_dataset_entries(
    stated: object, repo: HubRepo
) -> Callable[[str, str, bool], str]:
    """How a dataset's field read from the card's ``datasets`` (*stated*,
    as the front matter holds it) is written: the card's claim at the
    item's place in the list (the list itself for a text that is no item
    as spelt: one bare string, a node), the name ``parsed`` by ``url-path``
    when it is the id a page URL names."""
    where: dict[str, str] = {}
    items: list[object] = []
    if isinstance(stated, list):
        items = stated
    for index, item in enumerate(items):
        if isinstance(item, str):
            where.setdefault(item.strip(), f"#/datasets/{index}")

    def entry(field: str, text: str, page_id: bool) -> str:
        parsed: str | None = None
        if page_id:
            parsed = cm.TECHNIQUE_URL_PATH
        pointer = where.get(text, "#/datasets")
        return hub_entry(card_claim(field, pointer, repo, parsed=parsed))

    return entry


def _tag_dataset_entries(at: Mapping[str, int]) -> Callable[[str, str, bool], str]:
    """How a dataset's field read from a ``dataset:`` tag the Hub adds is
    written: the tag's claim at its place (*at*, by the tag's rest)."""

    def entry(field: str, text: str, _page_id: bool) -> str:
        return hub_entry(tag_claim(field, f"#/tags/{at[text]}"))

    return entry


def _extract_datasets(
    hf_data: dict[str, Any],
    tag_data: _InfoTagData,
    provenance: dict[str, str],
    repo: HubRepo,
) -> list[DatasetReference]:
    """The training dataset references the card of *repo* lists (else the
    tags state, *tag_data*):
    :func:`~pitloom.core.hub_dataset_id.hub_card_datasets`, each once, at
    most :data:`~pitloom.core.dataset_names.MAX_CARD_DATASETS`, with one
    ``WARNING:`` naming the model when more are listed."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    # A card may state one dataset as a bare string; non-text items are left
    # out, and so is each repeat of an object (a YAML alias), at its index.
    stated = _each_once(card_data.get("datasets"))
    card_dataset_ids = stated_texts(
        stated, "Hugging Face model card", "datasets", split=False
    )
    if card_dataset_ids:
        names = card_dataset_ids
        source = hub_entry(card_claim(DATASET_KEY, "#/datasets", repo))
        entries = _card_dataset_entries(stated, repo)
    elif tag_data.info_dataset_ids:
        names = tag_data.info_dataset_ids
        source = hub_entry(tag_claim(DATASET_KEY, "#/tags", note="prefix dataset:"))
        entries = _tag_dataset_entries(tag_data.dataset_at)
    else:
        return []
    cap = model_cap(CARD_DATASETS_CAP, "huggingface")
    provenance[DATASET_KEY] = source
    card = CardDatasetSource(source, source, locate_ids=True, claims=entries)
    return [
        DatasetReference(relationship_type="trainedOn", metadata=meta)
        for meta in hub_card_datasets(names, card, cap, repo.url)
    ]


def _extract_base_models(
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


def _get_library_name(hf_data: dict[str, Any]) -> str | None:
    """Return the ML framework / library name from the model card YAML."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    lib = card_data.get("library_name")
    return str(lib) if lib else None


def _populate_hub_info(extra_data: dict[str, Any], hub_info: dict[str, Any]) -> None:
    """Populate Hub metadata keys on extra_data."""
    for key in ("author", "sha", "created_at", "last_modified"):
        val = hub_info.get(key)
        if val:
            extra_data[f"hf.{key}"] = str(val)


def _populate_tokenizer_info(
    extra_data: dict[str, Any], tokenizer_config: dict[str, Any] | None
) -> None:
    """Populate tokenizer configuration keys on extra_data."""
    if not tokenizer_config:
        return
    tc_class = tokenizer_config.get("tokenizer_class")
    if tc_class:
        extra_data["hf.tokenizer_class"] = str(tc_class)
    max_len = tokenizer_config.get("model_max_length")
    if (
        max_len is not None
        and isinstance(max_len, (int, float))
        and max_len < _TOKENIZER_MAX_LEN_UNLIMITED
    ):
        extra_data["hf.tokenizer_max_length"] = int(max_len)


def _repeated_parts(
    extra_data: Mapping[str, Any],
    card_data: Mapping[str, Any],
    tag_data: _InfoTagData,
    repo: HubRepo,
) -> dict[str, cm.Claim]:
    """The claim of each field of the model that a part of *extra_data*
    repeats (the base model, its relation, the DOI), by the part's key."""
    shared: dict[str, cm.Claim] = {}
    if "hf.base_model" in extra_data:
        # The first base model the card states (_extract_base_models).
        first = next(iter(card_base_models(card_data) or ()))
        shared["hf.base_model"] = card_claim(BASE_MODEL_FIELD, first.location, repo)
    if "hf.base_model_relation" in extra_data:
        shared["hf.base_model_relation"] = tag_claim(
            "base_model_relation", f"#/tags/{tag_data.relation_at}"
        )
    if "hf.doi" in extra_data:
        shared["hf.doi"] = tag_claim("doi", f"#/tags/{tag_data.doi_at}")
    return shared


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _build_extra_data(
    model_id: str,
    repo: HubRepo,
    hf_data: dict[str, Any],
    tag_data: _InfoTagData,
    vague_raw_license: str | None,
    base_models: list[str] | None,
    provenance: dict[str, str],
) -> dict[str, Any]:
    """Build the ``extra_data`` mapping with HF-specific fields. Each part
    has its own claim and entry
    (:func:`~pitloom.extract.remote._hub_part_claims.extra_data_claims`),
    but ``hf.url``, which Pitloom composes, and the licence's parts, kept
    under today's one entry for the table
    (:func:`~pitloom.extract.remote._hub_part_claims.table_entry`)."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    hub_info: dict[str, Any] = hf_data.get("hub_info") or {}
    # The parts that repeat a field of the model, each with its claim.
    shared: dict[str, cm.Claim] = {}
    named = name_claim(model_id, hub_info)
    if named is not None:
        shared["hf.model_id"] = named

    extra_data: dict[str, Any] = {"hf.model_id": model_id, "hf.url": repo.url}

    if vague_raw_license:
        extra_data["hf.license_raw"] = vague_raw_license
    _populate_hub_info(extra_data, hub_info)

    for key in ("library_name", "license_name"):
        if card_data.get(key):
            extra_data[f"hf.{key}"] = str(card_data[key])

    _populate_tokenizer_info(extra_data, hf_data.get("tokenizer_config"))

    model_index = card_data.get("model-index")
    if model_index:
        extra_data["hf.model_index"] = model_index

    if base_models:
        extra_data["hf.base_model"] = base_models[0]
    if tag_data.base_model_relation:
        extra_data["hf.base_model_relation"] = tag_data.base_model_relation
    if tag_data.doi_val:
        extra_data["hf.doi"] = tag_data.doi_val
    shared.update(_repeated_parts(extra_data, card_data, tag_data, repo))
    for claim in shared.values():
        # A name has its own entry; the base models have one of all of them.
        if claim.field not in ("name", BASE_MODEL_FIELD):
            provenance[claim.field] = hub_entry(claim)
    # Every table holds hf.url, which has no claim of its own.
    provenance[EXTRA_DATA] = table_entry()
    for part in extra_data_claims(extra_data, shared, repo):
        provenance[part.field] = hub_entry(part)
    return extra_data


def _build_extra_lists(
    hf_data: dict[str, Any],
    arxiv_ids: list[str],
    provenance: dict[str, str],
    repo: HubRepo,
) -> dict[str, list[Any]]:
    """Build the ``extra_lists`` mapping with HF-specific list fields, from
    the card of *repo* and the tags the Hub adds. Each part has its own
    claim and entry
    (:func:`~pitloom.extract.remote._hub_part_claims.extra_lists_claims`)."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    extra_lists: dict[str, list[Any]] = {}

    # Language normalisation: card YAML may give "language" as a string scalar
    # ("ja") or as a list. YAML 1.1 parses the ISO 639-1 code "no" (Norwegian)
    # as the boolean False - filter those out.
    raw_language = _each_once(card_data.get("language"))
    if isinstance(raw_language, str):
        language_list: list[Any] = [raw_language] if raw_language else []
    elif isinstance(raw_language, list):
        language_list = raw_language
    else:
        language_list = []
    valid_languages = [
        str(lang) for lang in language_list if lang is not False and lang
    ]
    if valid_languages:
        extra_lists["hf.language"] = valid_languages

    specific_tags = [
        str(t) for t in (card_data.get("tags") or []) if str(t) not in _DOMAIN_TAGS
    ]
    if specific_tags:
        extra_lists["hf.tags"] = specific_tags

    if arxiv_ids:
        extra_lists["hf.arxiv"] = arxiv_ids

    for part in extra_lists_claims(extra_lists, repo):
        provenance[part.field] = hub_entry(part)
    return extra_lists
