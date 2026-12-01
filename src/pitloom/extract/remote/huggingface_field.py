# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Field-extraction helpers for Hugging Face model metadata.

Each function here maps some slice of the raw data gathered by
:func:`pitloom.extract.remote.huggingface_fetch._fetch_all_hf_data` onto fields of
:class:`~pitloom.core.ai_metadata.AiModelMetadata`, populating *provenance*
in-place as it goes.

See also: :mod:`pitloom.extract.remote.huggingface` (public facade) and
:mod:`pitloom.extract.remote.huggingface_fetch` (Hugging Face Hub I/O and license
resolution).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any, NamedTuple

from pitloom.core.ai_metadata import model_cap
from pitloom.core.base_model import (
    BASE_MODEL_RELATIONS,
    BASE_MODELS_CAP,
    BaseModelReference,
    CapNotice,
    card_base_models,
    distinct_base_models,
    finetune_role_provenance,
    fold_base_models,
)
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.dataset_names import CARD_DATASETS_CAP, distinct_dataset_names
from pitloom.core.model_originators import (
    ORIGINATORS_PROVENANCE_KEY,
    REPOSITORY_OWNER_METHOD,
    SUPPLIER_PROVENANCE_KEY,
    originator_names,
)
from pitloom.core.model_parameters import (
    PARAMETER_COUNT_PROVENANCE_KEY,
    TENSOR_ELEMENT_SUM_METHOD,
    ParameterCountRejected,
    stated_parameter_count,
)
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.core.purl import commit_hash
from pitloom.extract._extract_utils import record_dict_field_provenance
from pitloom.extract.ai_model.hf_config import config_fields
from pitloom.extract.ai_model.parameter_count import warn_parameter_count
from pitloom.extract.dataset.values import stated_texts
from pitloom.extract.remote._card_description import card_description

_log = logging.getLogger(__name__)

# Tags that describe broad model categories - kept in usage.domains (-> ai_domain)
# rather than in extra_lists["hf.tags"].
_DOMAIN_TAGS: frozenset[str] = frozenset(
    {
        # Text / NLP
        "text-generation",
        "text-classification",
        "text2text-generation",
        "question-answering",
        "summarization",
        "translation",
        "conversational",
        "token-classification",
        "fill-mask",
        "sentence-similarity",
        "feature-extraction",
        # Image / vision
        "image-classification",
        "image-feature-extraction",
        "image-segmentation",
        "image-to-image",
        "image-to-text",
        "image-text-to-text",
        "object-detection",
        "text-to-image",
        "depth-estimation",
        "keypoint-detection",
        "zero-shot-image-classification",
        # Document / multimodal
        "document-question-answering",
        "table-question-answering",
        "video-text-to-text",
        "visual-document-retrieval",
        "visual-question-answering",
        # Audio / speech
        "automatic-speech-recognition",
        "audio-classification",
        "audio-to-audio",
        "speaker-diarization",
        "text-to-speech",
        # Specialised
        "any-to-any",
        "code",
        "image-to-3d",
        "reinforcement-learning",
        "robotics",
        "tabular-classification",
        "tabular-regression",
        "text-ranking",
        "text-to-3d",
        "time-series-forecasting",
        "video-classification",
        "voice-activity-detection",
    }
)

#: The prefix of a Hub tag naming a base model: ``base_model:<id>``, or
#: ``base_model:<relation>:<id>`` with a relation of
#: :data:`~pitloom.core.base_model.BASE_MODEL_RELATIONS`.
_BASE_MODEL_TAG = "base_model:"


class _InfoTagData(NamedTuple):
    """Structured data extracted from prefix-encoded Hub API tags."""

    #: Each base model a tag names, (id, relation or ``None``), tag order.
    base_model_tags: list[tuple[str, str | None]]
    arxiv_ids: list[str]
    doi_val: str | None
    info_dataset_ids: list[str]


def _hub_field_provenance(field: str) -> str:
    """``"Source: Hugging Face Hub | Field: <field>"``."""
    return provenance_segment(provenance_source("Hugging Face Hub"), "Field", field)


def _extract_description(
    hf_data: dict[str, Any], provenance: dict[str, str]
) -> str | None:
    """Return prose description from the model card, or ``None``."""
    card_text: str | None = hf_data.get("card_text")
    if not card_text:
        return None
    desc = card_description(card_text)
    if desc:
        provenance["description"] = "Source: Hugging Face Hub | Field: model card"
    return desc


class HubConfig(NamedTuple):
    """What a Hub model's config files state, as model fields."""

    type_of_model: str | None
    architecture: str | None
    hyperparameters: dict[str, Any]
    model_family: str | None


def _parse_config_data(
    hf_data: dict[str, Any],
    provenance: dict[str, str],
) -> HubConfig:
    """Extract model type, architecture, hyperparameters and model family
    from config files
    (:func:`~pitloom.extract.ai_model.hf_config.config_fields`, the mapping a
    local model folder's files go through too)."""
    fields = config_fields(
        hf_data.get("config"), hf_data.get("generation_config"), None
    )
    type_of_model: str | None = None
    architecture: str | None = None
    if fields.type_of_model is not None:
        type_of_model = fields.type_of_model.value
        provenance["type_of_model"] = (
            "Source: Hugging Face Hub | Field: config.json (model_type)"
        )
    model_family = None
    if fields.model_family is not None:
        model_family = fields.model_family.value
        provenance["model_family"] = _hub_field_provenance(
            f"{fields.model_family.file} ({fields.model_family.key})"
        )
    if fields.architecture is not None:
        architecture = fields.architecture.value
        provenance["architecture"] = (
            "Source: Hugging Face Hub | Field: config.json (architectures)"
        )
    hyperparameters = {
        name: stated.value for name, stated in fields.hyperparameters.items()
    }
    # Exact per-key provenance: each hyperparameter is traceable to its own
    # config.json key (``generation.*`` keys come from generation_config.json).
    record_dict_field_provenance(
        provenance, "hyperparameters", hyperparameters, "Source: Hugging Face Hub"
    )
    return HubConfig(type_of_model, architecture, hyperparameters, model_family)


def _base_model_tag(rest: str) -> tuple[str, str | None] | None:
    """The (id, relation) a ``base_model:`` tag's *rest* names; ``None`` for a
    relation the Hub does not define or no id."""
    relation, colon, model_id = rest.partition(":")
    if not colon:
        relation, model_id = "", rest
    elif relation not in BASE_MODEL_RELATIONS:
        return None
    model_id = model_id.strip()
    return (model_id, relation or None) if model_id else None


def _parse_info_tags(info_tags: list[str]) -> _InfoTagData:
    """Parse prefix-encoded metadata from Hub API computed tags."""
    base_model_tags: list[tuple[str, str | None]] = []
    arxiv_ids: list[str] = []
    doi_val: str | None = None
    info_dataset_ids: list[str] = []

    for tag in info_tags:
        if tag.startswith(_BASE_MODEL_TAG):
            named = _base_model_tag(tag.removeprefix(_BASE_MODEL_TAG))
            if named is not None:
                base_model_tags.append(named)
        elif tag.startswith("arxiv:"):
            arxiv_id = tag[6:].strip()
            if arxiv_id:
                arxiv_ids.append(arxiv_id)
        elif tag.startswith("doi:"):
            doi_val = tag[4:].strip() or None
        elif tag.startswith("dataset:"):
            ds_id = tag[8:].strip()
            if ds_id:
                info_dataset_ids.append(ds_id)

    return _InfoTagData(
        base_model_tags=base_model_tags,
        arxiv_ids=arxiv_ids,
        doi_val=doi_val,
        info_dataset_ids=info_dataset_ids,
    )


def _extract_domains(
    hf_data: dict[str, Any],
    provenance: dict[str, str],
) -> list[str]:
    """Return task/capability domains for ``AiModelUsage.domains``."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    usage_domains: list[str] = []
    pipeline_tag = card_data.get("pipeline_tag")
    if pipeline_tag:
        usage_domains.append(str(pipeline_tag))
        provenance["domain"] = (
            "Source: Hugging Face Hub | Field: model card YAML (pipeline_tag)"
        )
    for tag in card_data.get("tags") or []:
        tag_str = str(tag)
        if tag_str in _DOMAIN_TAGS and tag_str not in usage_domains:
            usage_domains.append(tag_str)
    return usage_domains


def _extract_datasets(
    hf_data: dict[str, Any],
    info_dataset_ids: list[str],
    provenance: dict[str, str],
    where: str,
    base_models: list[BaseModelReference] | None = None,
    *,
    field_provenance: Callable[[str], str] | None = None,
) -> list[DatasetReference]:
    """Return a list of training dataset references: each dataset once
    (:func:`~pitloom.core.dataset_names.distinct_dataset_names`), at most
    :data:`~pitloom.core.dataset_names.MAX_CARD_DATASETS` of them, with one
    ``WARNING:`` naming *where* (the model) when more are listed. Each is
    ``finetunedOn`` when one of *base_models* is a ``finetune``
    (:func:`~pitloom.core.base_model.finetune_role_provenance`, its
    provenance ``role``), else ``trainedOn``."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    # A card may state one dataset as a bare string; non-text items are left out.
    card_dataset_ids = stated_texts(
        card_data.get("datasets"), "Hugging Face model card", "datasets", split=False
    )
    if card_dataset_ids:
        names, field = card_dataset_ids, "model card YAML (datasets)"
    elif info_dataset_ids:
        names, field = info_dataset_ids, "model_info tags (dataset:*)"
    else:
        return []
    cap = model_cap(CARD_DATASETS_CAP, "huggingface")
    source = (field_provenance or _hub_field_provenance)(field)
    provenance["datasets"] = source
    role_provenance = finetune_role_provenance(base_models)
    role = "trainedOn" if role_provenance is None else "finetunedOn"
    references = []
    for name in distinct_dataset_names(names, cap, where):
        meta = DatasetMetadata(
            name=name,
            download_url=f"https://huggingface.co/datasets/{name}",
            provenance={"name": source},
        )
        if role_provenance is not None:
            meta.provenance["role"] = role_provenance
        references.append(DatasetReference(role=role, metadata=meta))
    return references


def card_dataset_references(
    card_data: dict[str, Any],
    info_tags: list[str],
    where: str,
    field_provenance: Callable[[str], str],
) -> tuple[list[DatasetReference], str | None]:
    """The datasets a Hub model's card (*card_data*, its frontmatter) states,
    else its ``dataset:`` tags in *info_tags*
    (:func:`_extract_datasets`: each once, capped, ``trainedOn``), with the
    provenance of the field they are read from through *field_provenance*
    (``None`` when it states none). The read of a model other than the one
    the run is about (a base model)."""
    provenance: dict[str, str] = {}
    references = _extract_datasets(
        {"card_data": card_data},
        _parse_info_tags(info_tags).info_dataset_ids,
        provenance,
        where,
        field_provenance=field_provenance,
    )
    return references, provenance.get("datasets")


#: The Hub fields a base model is read from, as the provenance names them.
_CARD_BASE_FIELD = "model card YAML (%s)"
_TAG_BASE_FIELD = "model_info tags (base_model:*)"
_TAG_RELATION_FIELD = "model_info tags (base_model:<relation>:*)"


def _tag_base_model(model_id: str, relation: str | None) -> BaseModelReference:
    """The base model a Hub tag names, with its provenance."""
    reference = BaseModelReference(
        model_id, provenance={"model_id": _hub_field_provenance(_TAG_BASE_FIELD)}
    )
    if relation is not None:
        reference.relation = relation
        reference.provenance["relation"] = _hub_field_provenance(_TAG_RELATION_FIELD)
    return reference


def hub_base_models(
    hf_data: dict[str, Any],
    tag_data: _InfoTagData,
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
        lambda key: _hub_field_provenance(_CARD_BASE_FIELD % key),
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
    provenance["base_models"] = _hub_field_provenance(", ".join(fields))
    return distinct_base_models(fold.base_models or [], where, cap, notice=notice)


def _get_library_name(hf_data: dict[str, Any]) -> str | None:
    """Return the ML framework / library name from the model card YAML."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    lib = card_data.get("library_name")
    return str(lib) if lib else None


#: The provenance of the repository owner, as originator and as supplier.
_OWNER_PROVENANCE = provenance_segment(
    "Source: Hugging Face Hub | Field: model_info author",
    "Method",
    REPOSITORY_OWNER_METHOD,
)


class HubProducer(NamedTuple):
    """A model's producer and parameter count as the Hub states them."""

    originators: list[str]  # the repository owner, or none
    supplier: str | None  # the same owner: the Hub distributes the model
    parameter_count: int | None


def hub_producer_and_count(
    hub_info: Mapping[str, Any], provenance: dict[str, str], where: str
) -> HubProducer:
    """The model's originator, supplier and parameter count as the Hub
    states them.

    The repository owner (``author``), one name, is both the originator and
    the supplier: the repository is where the model is distributed from.
    The count is ``safetensors.total``, else ``gguf.total``, recorded as
    stated: a rejected value (not a non-negative integer, or over the cap)
    leaves no count and logs one ``WARNING:`` naming *where*; ``0`` or
    absent leaves none, silently. Its ``Method`` is the one of a count summed
    from a file (the Hub sums the tensors too), so ``minimal`` provenance
    keeps it. *provenance* is set for each value recorded.
    """
    originators = originator_names(hub_info.get("author"))
    supplier = originators[0] if originators else None
    if originators:
        provenance[ORIGINATORS_PROVENANCE_KEY] = _OWNER_PROVENANCE
        provenance[SUPPLIER_PROVENANCE_KEY] = _OWNER_PROVENANCE
    key, field = (
        ("safetensors_total", "safetensors.total")
        if "safetensors_total" in hub_info
        else ("gguf_total", "gguf.total")
    )
    try:
        count = stated_parameter_count(hub_info.get(key))
    except ParameterCountRejected as exc:
        warn_parameter_count(_log, exc, where, "huggingface")
        return HubProducer(originators, supplier, None)
    if count is not None:
        provenance[PARAMETER_COUNT_PROVENANCE_KEY] = provenance_segment(
            _hub_field_provenance(f"model_info {field}"),
            "Method",
            TENSOR_ELEMENT_SUM_METHOD,
        )
    return HubProducer(originators, supplier, count)


class HubRevision(NamedTuple):
    """What the Hub states of the model revision it served."""

    version: str | None  # the commit hash, when it is one
    release_time: str | None  # the revision's commit time, ISO 8601 as stated


def hub_revision(hub_info: dict[str, Any], provenance: dict[str, str]) -> HubRevision:
    """Read the revision's commit hash and time from *hub_info*, recording
    their provenance. Either is ``None``, silently, when the Hub gave none (the
    time is parsed where it is written, with the other SBOM times)."""
    version = commit_hash(hub_info.get("sha"))
    if version:
        provenance["version"] = "Source: Hugging Face Hub | Field: model_info sha"
    stated = hub_info.get("last_modified")
    release_time = (
        stated.strip() if isinstance(stated, str) and stated.strip() else None
    )
    if release_time:
        provenance["release_time"] = (
            "Source: Hugging Face Hub | Field: model_info last_modified"
        )
    return HubRevision(version, release_time)


def _populate_hub_info(extra_data: dict[str, Any], hub_info: dict[str, Any]) -> None:
    """Populate Hub metadata keys on extra_data."""
    for key in ("author", "sha", "created_at", "last_modified"):
        val = hub_info.get(key)
        if val:
            extra_data[f"hf.{key}"] = str(val)


def _populate_tokenizer_info(
    extra_data: dict[str, Any], tokenizer_config: dict[str, Any] | None
) -> None:
    """Populate tokenizer configuration keys on extra_data
    (:func:`~pitloom.extract.ai_model.hf_config.config_fields`)."""
    for key, stated in config_fields(None, None, tokenizer_config).extra_data.items():
        extra_data[key] = stated.value


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _build_extra_data(
    model_id: str,
    hf_url: str,
    hf_data: dict[str, Any],
    tag_data: _InfoTagData,
    vague_raw_license: str | None,
    provenance: dict[str, str],
) -> dict[str, Any]:
    """Build the ``extra_data`` mapping with HF-specific fields."""
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    hub_info: dict[str, Any] = hf_data.get("hub_info") or {}
    tokenizer_config: dict[str, Any] | None = hf_data.get("tokenizer_config")

    # hf.model_id/hf.url are seeded unconditionally, so extra_data is never
    # empty by the time provenance["extra_data"] is set below.
    extra_data: dict[str, Any] = {"hf.model_id": model_id, "hf.url": hf_url}

    if vague_raw_license:
        extra_data["hf.license_raw"] = vague_raw_license
    _populate_hub_info(extra_data, hub_info)

    library_name = card_data.get("library_name")
    if library_name:
        extra_data["hf.library_name"] = str(library_name)
    license_name = card_data.get("license_name")
    if license_name:
        extra_data["hf.license_name"] = str(license_name)

    _populate_tokenizer_info(extra_data, tokenizer_config)

    model_index = card_data.get("model-index")
    if model_index:
        extra_data["hf.model_index"] = model_index

    if tag_data.doi_val:
        extra_data["hf.doi"] = tag_data.doi_val
        provenance["doi"] = "Source: Hugging Face Hub | Field: model_info tags (doi:*)"
    provenance["extra_data"] = (
        "Source: Hugging Face Hub | Field: hub API / model card / tokenizer_config.json"
    )
    return extra_data


def _build_extra_lists(
    hf_data: dict[str, Any],
    arxiv_ids: list[str],
    provenance: dict[str, str],
) -> dict[str, list[Any]]:
    """Build the ``extra_lists`` mapping with HF-specific list fields."""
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

    if extra_lists:
        provenance["extra_lists"] = (
            "Source: Hugging Face Hub"
            " | Field: model card YAML (language / tags)"
            " / model_info tags (arxiv:*)"
        )
    return extra_lists
