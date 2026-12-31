# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Hugging Face model repository metadata extractor.

Fetches model metadata from a Hugging Face Hub repository URL or model ID
and maps it to :class:`~pitloom.core.ai_metadata.AiModelMetadata`.

Sources used (all optional - missing files are silently skipped):

* ``config.json`` - architecture, model type, core hyperparameters
* ``tokenizer_config.json`` - tokenizer class and related settings
* ``generation_config.json`` - generation-time hyperparameters
* Model card (``README.md``) YAML frontmatter - license, language, tags,
  pipeline tag, library name, base model, and linked datasets
* ``model_info()`` Hub API response - author, sha, dates, computed tags
  (``base_model:relation:id``, ``arxiv:*``, ``doi:*``, ``dataset:*`` prefixes)
  and the stated parameter count (``safetensors.total``, else ``gguf.total``)
* License files (``LICENSE``, ``LICENCE``, ``COPYING``, etc.) at the top of
  the repository - always read, kept in ``licence_files``
  (:mod:`pitloom.extract.remote._hub_licence`)

Standard fields populated:

* ``name``, ``description`` - from the model ID (as the Hub spells it when
  it differs from the one given in letter case only; a model the Hub has moved
  keeps the ID given) and the model card
* ``license`` - as the model card states it, also a value that names no
  licence (``other``); no file fills it. The card and the files are compared
  when the SBOM is built (:mod:`pitloom.assemble.spdx3._model_licences`)
* ``originators``, ``supplier`` - the repository owner (``model_info()``
  ``author``)
* ``parameter_count`` - ``safetensors.total``, else ``gguf.total``
* ``type_of_model``, ``architecture`` - from ``config.json``
* ``hyperparameters`` - selected numeric/type fields from ``config.json``
  and ``generation_config.json``
* ``usage.domains`` - pipeline tag and broad category tags (-> SPDX ``ai_domain``)
* ``datasets`` - from model card ``datasets:`` list; falls back to
  ``dataset:*`` prefix tags in ``model_info()`` when no card datasets exist
  (-> SPDX ``trainedOn``; ``finetunedOn`` for a fine-tune or an adapter
  of a base model, :mod:`pitloom.core.dataset_roles`); each one's licence,
  description, keywords, version and owner from its own Hub dataset repository
  (:mod:`pitloom.extract.remote.huggingface_dataset`)

Extension slots populated:

* ``extra_data`` - hub provenance (author, sha, dates, URL), tokenizer class,
  library name, secondary license name, raw evaluation results (``model-index``),
  the card's licence value that names no licence, as written
  (``hf.license_raw``), the base model IDs the card states, as a list
  (``hf.base_model``), base model relationship type
  (``hf.base_model_relation``: ``finetune`` / ``quantized`` / ``merge`` /
  ``adapter``; the card's, else the first relation tag's), and DOI
  (``hf.doi``)
* ``extra_lists`` - language codes (``hf.language``), model-specific tags
  (``hf.tags``), arXiv paper IDs (``hf.arxiv``)

Requires ``huggingface_hub`` (``pip install pitloom[huggingface_hub]``).
The licence files are matched, when the SBOM is built, by LicenseID (a core
dependency) with its database (``licenseid update --source packaged``).

Which model a target names, and the refusal of one that names none, is
:mod:`pitloom.extract.remote._hub_url` (re-exported here).

See also: this module is a thin facade. Fetching raw Hugging Face Hub data
lives in :mod:`pitloom.extract.remote.huggingface_fetch`; mapping that raw data onto
:class:`~pitloom.core.ai_metadata.AiModelMetadata` fields lives in
:mod:`pitloom.extract.remote.huggingface_field` and
:mod:`pitloom.extract.remote.huggingface_hub_info`.
"""

from __future__ import annotations

import logging
from typing import Any

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    AiModelUsage,
)
from pitloom.core.base_model_caller import mark_read
from pitloom.core.base_models import leaves_no_tag
from pitloom.core.dataset_roles import imply_dataset_roles
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.core.internal_error import reraise_internal
from pitloom.core.optional_libraries import HUB, import_failed
from pitloom.extract.ai_model.limits import settle_read_text
from pitloom.extract.remote._http_errors import remote_error, shown_url
from pitloom.extract.remote._hub_api import hub_model_name, hub_named_id
from pitloom.extract.remote._hub_base_models import (
    card_relation,
    card_relation_statements,
    card_relations_at,
    extract_base_models,
    say_tag_relation_conflicts,
    tag_statements,
    unapplied_relation,
)
from pitloom.extract.remote._hub_claims import HubRepo, name_entry
from pitloom.extract.remote._hub_config_fields import parse_config_data
from pitloom.extract.remote._hub_files import ROUTE, HubFiles, hub_files
from pitloom.extract.remote._hub_licence import card_licence, read_licence_files
from pitloom.extract.remote._hub_outcomes import FAILURE_KEY
from pitloom.extract.remote._hub_url import (
    CANONICAL_PREFIX,
    is_hub_model_target,
    is_huggingface_source,
    log_hf_url_revision,
    log_hf_url_rewrite,
    names_hub_model,
    parse_hf_model_id,
    refuse_hub_enrich_source,
    refuse_hub_model_target,
    require_hf_model_id,
)
from pitloom.extract.remote.huggingface_dataset import add_hub_dataset_metadata
from pitloom.extract.remote.huggingface_fetch import (
    _fetch_all_hf_data,
)
from pitloom.extract.remote.huggingface_field import (
    _build_extra_data,
    _build_extra_lists,
    _extract_datasets,
    _extract_description,
    _extract_domains,
    _get_library_name,
    _parse_info_tags,
)
from pitloom.extract.remote.huggingface_hub_info import (
    hub_producer_and_count,
    hub_revision,
)
from pitloom.messages import url_text
from pitloom.messages.network import OFFLINE_LINE, OFFLINE_UNUSABLE

log = logging.getLogger(__name__)

__all__ = [
    "is_hub_model_target",
    "is_huggingface_source",
    "log_hf_url_rewrite",
    "names_hub_model",
    "parse_hf_model_id",
    "read_huggingface",
    "refuse_hub_enrich_source",
    "refuse_hub_model_target",
    "require_hf_model_id",
]


def read_huggingface(
    source: str, *, policy: RemoteFetchPolicy = RemoteFetchPolicy()
) -> AiModelMetadata:
    """Extract metadata from a Hugging Face model repository.

    Args:
        source: Full HF URL
            (e.g. ``https://huggingface.co/mistralai/Mistral-7B-v0.1``) or
            bare model ID (e.g. ``Qwen/Qwen3-235B-A22B`` or
            ``openthaigpt/openthaigpt-r1-32b-instruct``).
        policy: What the downloads may do
            (:func:`~pitloom.core.config_cascade.resolve_fetch_policy`): each
            metadata file is capped at the smaller of its ``max_bytes`` and
            the file's own cap
            (:func:`~pitloom.extract.remote._hub_files.file_cap`) and
            passed, with each redirect target, to its ``check_url``; with
            ``offline`` nothing is fetched. The ``model_info()`` and
            ``dataset_info()`` requests are ``huggingface_hub``'s own and pass
            through neither. With
            ``HF_ENDPOINT`` refused (not https, or holding credentials),
            nothing at all is asked of the Hub: the model keeps its id and
            URL only, with one ``WARNING:``.

    Returns:
        :class:`~pitloom.core.ai_metadata.AiModelMetadata` populated from all
        available HF sources.  Standard fields are filled where possible;
        HF-specific data that has no standard mapping goes into
        ``extra_data`` and ``extra_lists``.

    Raises:
        ImportError: If ``huggingface_hub`` is not installed, or fails to
            import: a :class:`~pitloom.messages.CodedImportError`,
            ``library-missing`` (``library-unusable`` when installed).
        ValueError: If *source* is not a valid Hugging Face URL or model ID
            (``hf-url-invalid``), said before ``huggingface_hub`` is
            imported.
        pitloom.extract.remote.errors.RemoteSourceError: The policy is
            offline (``huggingface.offline``, ``offline-unusable``), or the
            Hub knows no model by that id that this run can read
            (``huggingface.repository-not-found``, ``input-not-found/hub``;
            a private model asked for without a token is answered so too), or
            gave no usable answer about an id that reads as a path
            (``huggingface.target-unconfirmed``, the same code),
            before any of its files is fetched.
        Exception: Whatever the policy's ``check_url`` raises, unchanged.
    """
    # Refused before the import: a target that names no model needs no
    # library to say so.
    model_id = require_hf_model_id(source)
    try:
        __import__(HUB.module)
    except Exception as exc:  # a broken install raises more than ImportError
        reraise_internal(exc)
        raise import_failed(HUB, exc) from exc

    hf_url = f"{CANONICAL_PREFIX}{model_id}"
    log_hf_url_rewrite(source, model_id)
    log_hf_url_revision(source)
    if policy.offline:
        raise remote_error(
            f"{ROUTE}.offline", OFFLINE_UNUSABLE, OFFLINE_LINE, url=shown_url(hf_url)
        )
    # An id is no local path either (parse_hf_model_id): a refusal says so.
    as_id = not source.strip().lower().startswith(("http://", "https://"))
    with hub_files(policy) as hub:
        return _read_repository(hub, model_id, as_id=as_id)


# pylint: disable-next=too-many-locals
def _read_repository(hub: HubFiles, model_id: str, *, as_id: bool) -> AiModelMetadata:
    """:func:`read_huggingface` of *model_id*, its files downloaded by
    *hub* from the repository the Hub names
    (:func:`~pitloom.extract.remote._hub_api.hub_named_id`); *as_id*: the
    target was spelt as a model id. The model is named, and its URL
    written, by :func:`~pitloom.extract.remote._hub_api.hub_model_name`:
    the Hub's spelling of an ``owner/name`` id typed in another letter
    case, else the id given (a model the Hub has moved, whose URL given
    still reaches it). Its ID registry key never depends
    on whether the Hub answered, nor do its name and URL but for an
    ``owner/name`` id's letter case; its document id, spdxIds and PURL
    ``@<commit>`` follow the commit the Hub answers with."""
    hf_data = _fetch_all_hf_data(hub, model_id, as_id=as_id)
    hub_info: dict[str, Any] = hf_data.get("hub_info") or {}
    repo_id = hub_named_id(model_id, hub_info)
    model_id = hub_model_name(model_id, repo_id)
    hf_url = f"{CANONICAL_PREFIX}{model_id}"
    # The files were read at the commit the Hub states, else at the default
    # branch (_fetch_all_hf_data).
    repo = HubRepo(hf_url, unpinned=not hub_info.get("sha"))
    provenance: dict[str, str] = {}
    # The name is the Hub's when its answer spells the id so; else the
    # target as the user gave it (name_entry).
    provenance["name"] = name_entry(model_id, hub_info)
    description = _extract_description(hf_data, provenance, repo)
    licence = card_licence(hf_data.get("card_data") or {}, repo_id, provenance, repo)
    licence_files = read_licence_files(
        hub, repo_id, hub_info.get("license_files"), repo, hub_info.get("sha")
    )
    type_of_model, architecture, hyperparameters = parse_config_data(
        hf_data, provenance, repo
    )
    tag_data = _parse_info_tags([str(t) for t in hub_info.get("tags", [])], hf_url)
    usage_domains = _extract_domains(hf_data, provenance, repo)
    datasets = _extract_datasets(hf_data, tag_data, provenance, repo)
    add_hub_dataset_metadata(datasets, hf_url, hub)
    base_models = extract_base_models(hf_data, provenance, repo, card=repo_id)
    extra_data = _build_extra_data(
        model_id,
        repo,
        hf_data,
        tag_data,
        licence.vague,
        base_models,
        provenance,
    )
    extra_lists = _build_extra_lists(hf_data, tag_data.arxiv_ids, provenance, repo)
    library_name = _get_library_name(hf_data)
    producer = hub_producer_and_count(hub_info, provenance, url_text(hf_url))
    revision = hub_revision(hub_info, provenance)
    # The sources that gave nothing, in the order tried: the API, the files.
    outcomes: list[cm.SourceOutcome] = []
    if FAILURE_KEY in hub_info:
        outcomes.append(hub_info[FAILURE_KEY])
    outcomes += hub.outcomes_of(repo_id, hf_url)

    say_tag_relation_conflicts(
        tag_data.relation_tags,
        base_models,
        any(
            leaves_no_tag(word)
            for words in card_relations_at(hf_data, base_models).values()
            for word in words
        ),
        hf_url,
    )

    meta = AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name=None,
            model_format=AiModelFormat.UNKNOWN,
            framework=library_name or type_of_model,
        ),
        name=model_id,
        version=revision.version,
        release_time=revision.release_time,
        description=description,
        license=licence.text,
        further_licenses=licence.further,
        licence_files=licence_files,
        card_unread=(
            f"{repo_id}/README.md"
            if hub.outcomes.is_unread(("model", repo_id), "README.md")
            else None
        ),
        originators=producer.originators,
        supplier=producer.supplier,
        parameter_count=producer.parameter_count,
        doi=tag_data.doi_val,
        arxiv_ids=tag_data.arxiv_ids,
        url=hf_url,
        base_models=base_models,
        base_model_relation=tag_data.base_model_relation,
        base_model_relations=(
            None if tag_data.relations is None else dict(tag_data.relations)
        ),
        base_model_relations_at=card_relations_at(hf_data, base_models),
        base_model_tag_relations=tag_statements(tag_data.relation_tags),
        base_model_relation_statements=card_relation_statements(
            card_relation(hf_data), base_models, repo
        ),
        type_of_model=type_of_model,
        architecture=architecture,
        hyperparameters=hyperparameters,
        usage=AiModelUsage(domains=usage_domains),
        datasets=datasets,
        provenance=provenance,
        source_outcome=outcomes,
        extra_data=extra_data,
        extra_lists=extra_lists,
    )
    # A fine-tune's (or an adapter's) card datasets are its fine-tuning data.
    imply_dataset_roles(
        meta,
        meta.datasets,
        tag_data.relation_pointers,
        unapplied_relation(hf_data, base_models, hf_url),
    )
    settle_read_text(meta, "huggingface", url_text(hf_url), lone=licence.lone)
    mark_read(meta)
    return meta
