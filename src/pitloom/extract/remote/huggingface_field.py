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
:mod:`pitloom.extract.remote._hub_claims` (the typed claim behind each entry)
and :mod:`pitloom.extract.remote._hub_domain_tags` (the task names).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from types import MappingProxyType
from typing import Any, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import model_cap
from pitloom.core.dataset_metadata import DatasetReference
from pitloom.core.dataset_names import CARD_DATASETS_CAP
from pitloom.core.hub_dataset_id import CardDatasetSource, hub_card_datasets
from pitloom.extract.dataset.values import stated_texts
from pitloom.extract.remote._card_description import card_paragraph
from pitloom.extract.remote._hub_claims import (
    CONFIG_FILE,
    GENERATION_CONFIG_FILE,
    HubRepo,
    api_claim,
    card_claim,
    file_claim,
    hub_entry,
    tag_claim,
)
from pitloom.extract.remote._hub_domain_tags import DOMAIN_TAGS as _DOMAIN_TAGS
from pitloom.extract.remote._hub_part_claims import (
    EXTRA_DATA,
    extra_data_claims,
    extra_lists_claims,
    licence_parts_entry,
)

# config.json keys that map directly to SPDX AI hyperparameters
_HYPER_KEYS: tuple[str, ...] = (
    "vocab_size",
    "hidden_size",
    "num_hidden_layers",
    "num_attention_heads",
    "num_key_value_heads",
    "head_dim",
    "intermediate_size",
    "max_position_embeddings",
    "torch_dtype",
    "rope_theta",
    "sliding_window",
    "seq_length",
)

# generation_config.json keys included as hyperparameters
_GEN_HYPER_KEYS: tuple[str, ...] = (
    "temperature",
    "top_p",
    "top_k",
    "repetition_penalty",
    "max_new_tokens",
)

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


def _parse_config_data(
    hf_data: dict[str, Any],
    provenance: dict[str, str],
    repo: HubRepo,
) -> tuple[str | None, str | None, dict[str, Any]]:
    """Extract model type, architecture, and hyperparameters from the config
    files of *repo*."""
    config: dict[str, Any] | None = hf_data.get("config")
    generation_config: dict[str, Any] | None = hf_data.get("generation_config")

    type_of_model: str | None = None
    architecture: str | None = None
    if config:
        model_type = config.get("model_type")
        if model_type:
            type_of_model = str(model_type)
            provenance["type_of_model"] = hub_entry(
                file_claim("type_of_model", CONFIG_FILE, "#/model_type", repo)
            )
        architectures = config.get("architectures")
        if isinstance(architectures, list) and architectures:
            architecture = str(architectures[0])
            provenance["architecture"] = hub_entry(
                file_claim("architecture", CONFIG_FILE, "#/architectures/0", repo)
            )

    hyperparameters: dict[str, Any] = {}
    # Where each hyperparameter was read: its file and its key there.
    read_at: dict[str, tuple[str, str]] = {}
    if config:
        for key in _HYPER_KEYS:
            val = config.get(key)
            if val is not None:
                hyperparameters[key] = val
                read_at[key] = (CONFIG_FILE, key)
    if generation_config:
        for key in _GEN_HYPER_KEYS:
            val = generation_config.get(key)
            if val is not None:
                hyperparameters[f"generation.{key}"] = val
                read_at[f"generation.{key}"] = (GENERATION_CONFIG_FILE, key)
    # One entry per hyperparameter, in sorted order: the files' own key order
    # must not change the output bytes.
    for name in sorted(read_at):
        file, key = read_at[name]
        field = f"hyperparameters.{name}"
        provenance[field] = hub_entry(file_claim(field, file, f"#/{key}", repo))
    return type_of_model, architecture, hyperparameters


def _parse_info_tags(info_tags: list[str]) -> _InfoTagData:
    """Parse prefix-encoded metadata from Hub API computed tags."""
    base_model_relation: str | None = None
    arxiv_ids: list[str] = []
    doi_val: str | None = None
    info_dataset_ids: list[str] = []
    relation_at: int | None = None
    doi_at: int | None = None
    dataset_at: dict[str, int] = {}

    for index, tag in enumerate(info_tags):
        if tag.startswith("base_model:") and ":" in tag[11:]:
            rest = tag[11:]
            colon_pos = rest.index(":")
            relation = rest[:colon_pos]
            if base_model_relation is None and relation in _BASE_MODEL_RELATIONS:
                base_model_relation = relation
                relation_at = index
        elif tag.startswith("arxiv:"):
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
    # A card may state one dataset as a bare string; non-text items are left out.
    card_dataset_ids = stated_texts(
        card_data.get("datasets"), "Hugging Face model card", "datasets", split=False
    )
    if card_dataset_ids:
        names = card_dataset_ids
        source = hub_entry(card_claim("datasets", "#/datasets", repo))
        entries = _card_dataset_entries(card_data.get("datasets"), repo)
    elif tag_data.info_dataset_ids:
        names = tag_data.info_dataset_ids
        source = hub_entry(tag_claim("datasets", "#/tags", note="prefix dataset:"))
        entries = _tag_dataset_entries(tag_data.dataset_at)
    else:
        return []
    cap = model_cap(CARD_DATASETS_CAP, "huggingface")
    provenance["datasets"] = source
    card = CardDatasetSource(source, source, locate_ids=True, claims=entries)
    return [
        DatasetReference(role="trainedOn", metadata=meta)
        for meta in hub_card_datasets(names, card, cap, repo.url)
    ]


def _resolve_base_model_id(hf_data: dict[str, Any]) -> str | None:
    """Return the fine-tuning base model ID from the model card YAML."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    raw_base_model = card_data.get("base_model")
    if isinstance(raw_base_model, list) and raw_base_model:
        return str(raw_base_model[0])
    if isinstance(raw_base_model, str) and raw_base_model:
        return raw_base_model
    return None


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


def name_claim(model_id: str, hub_info: Mapping[str, Any]) -> cm.Claim | None:
    """The claim of a model's name *model_id*: the Hub's own spelling when
    its API answer names the repository so (``#/id``); ``None`` for the
    target as the user gave it (the Hub did not answer, or answered with
    another id for a model it has moved), which has no entry."""
    if hub_info.get("id") != model_id:
        return None
    return api_claim("name", "#/id", cm.OTHER_PARTY)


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
        # The first of a list (_resolve_base_model_id), else the one stated.
        pointer = "#/base_model"
        if isinstance(card_data.get("base_model"), list):
            pointer = "#/base_model/0"
        shared["hf.base_model"] = card_claim("base_model", pointer, repo)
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
    base_model_id: str | None,
    provenance: dict[str, str],
) -> dict[str, Any]:
    """Build the ``extra_data`` mapping with HF-specific fields. Each part
    has its own claim and entry
    (:func:`~pitloom.extract.remote._hub_part_claims.extra_data_claims`),
    but ``hf.url``, which Pitloom composes, and the licence's parts, kept
    under today's one entry for the table."""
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

    if base_model_id:
        extra_data["hf.base_model"] = base_model_id
    if tag_data.base_model_relation:
        extra_data["hf.base_model_relation"] = tag_data.base_model_relation
    if tag_data.doi_val:
        extra_data["hf.doi"] = tag_data.doi_val
    shared.update(_repeated_parts(extra_data, card_data, tag_data, repo))
    for claim in shared.values():
        if claim.field != "name":
            provenance[claim.field] = hub_entry(claim)
    table = licence_parts_entry(extra_data)
    if table is not None:
        provenance[EXTRA_DATA] = table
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
    raw_language = card_data.get("language")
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
