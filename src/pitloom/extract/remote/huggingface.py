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
* License files (``LICENSE``, ``LICENCE``, ``COPYING``, etc.) - used when
  the model card has no licence or a vague value such as ``"other"``

Standard fields populated:

* ``name``, ``description``, ``license`` - from the model ID (as the Hub
  spells it when it differs from the one given in letter case only; a model
  the Hub has moved keeps the ID given), model card, and license-file
  detection via the LicenseID library
* ``originators``, ``supplier`` - the repository owner (``model_info()``
  ``author``)
* ``parameter_count`` - ``safetensors.total``, else ``gguf.total``
* ``type_of_model``, ``architecture`` - from ``config.json``
* ``hyperparameters`` - selected numeric/type fields from ``config.json``
  and ``generation_config.json``
* ``usage.domains`` - pipeline tag and broad category tags (-> SPDX ``ai_domain``)
* ``datasets`` - from model card ``datasets:`` list; falls back to
  ``dataset:*`` prefix tags in ``model_info()`` when no card datasets exist
  (-> SPDX ``trainedOn``); each one's licence, description, keywords,
  version and owner from its own Hub dataset repository
  (:mod:`pitloom.extract.remote.huggingface_dataset`)

Extension slots populated:

* ``extra_data`` - hub provenance (author, sha, dates, URL), tokenizer class,
  library name, secondary license name, raw evaluation results (``model-index``),
  the raw card YAML licence value when it is overridden by file detection
  (``hf.license_raw``), base model ID (``hf.base_model``), base model
  relationship type (``hf.base_model_relation``: ``finetune`` / ``quantized``
  / ``merge`` / ``adapter``), and DOI (``hf.doi``)
* ``extra_lists`` - language codes (``hf.language``), model-specific tags
  (``hf.tags``), arXiv paper IDs (``hf.arxiv``)

Requires ``huggingface_hub`` (``pip install pitloom[huggingface_hub]``).
License detection uses LicenseID (a core dependency) with an up-to-date
database (``licenseid update --source packaged``).

Which model a target names, and the refusal of one that names none, is
:mod:`pitloom.extract.remote._hub_url` (re-exported here).

See also: this module is a thin facade. Fetching raw Hugging Face Hub data
and resolving the licence lives in
:mod:`pitloom.extract.remote.huggingface_fetch`; mapping that raw data onto
:class:`~pitloom.core.ai_metadata.AiModelMetadata` fields lives in
:mod:`pitloom.extract.remote.huggingface_field`.
"""

from __future__ import annotations

import logging

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    AiModelUsage,
)
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.core.internal_error import reraise_internal
from pitloom.core.optional_libraries import HUB, import_failed
from pitloom.core.url_masking import sanitize_url
from pitloom.extract.ai_model.limits import settle_read_text
from pitloom.extract.remote._http_errors import remote_error, shown_url
from pitloom.extract.remote._hub_api import hub_model_name, hub_named_id
from pitloom.extract.remote._hub_files import ROUTE, HubFiles, hub_files
from pitloom.extract.remote._hub_url import (
    CANONICAL_PREFIX,
    is_huggingface_source,
    log_hf_url_revision,
    log_hf_url_rewrite,
    names_hub_model,
    parse_hf_model_id,
    require_hf_model_id,
)
from pitloom.extract.remote.huggingface_dataset import add_hub_dataset_metadata
from pitloom.extract.remote.huggingface_fetch import (
    _fetch_all_hf_data,
    _resolve_license,
)
from pitloom.extract.remote.huggingface_field import (
    _build_extra_data,
    _build_extra_lists,
    _extract_datasets,
    _extract_description,
    _extract_domains,
    _get_library_name,
    _parse_config_data,
    _parse_info_tags,
    _resolve_base_model_id,
    hub_producer_and_count,
    hub_revision,
)
from pitloom.messages import CodedValueError, Line, Twins, url_text
from pitloom.messages.network import OFFLINE_LINE, OFFLINE_UNUSABLE
from pitloom.messages.targets import HUB_MODEL_NOT_PROJECT_LINES, TARGET_WRONG_FORMAT

log = logging.getLogger(__name__)

__all__ = [
    "is_hub_model_target",
    "is_huggingface_source",
    "log_hf_url_rewrite",
    "names_hub_model",
    "parse_hf_model_id",
    "read_huggingface",
    "refuse_hub_model_target",
    "require_hf_model_id",
]


def is_hub_model_target(text: str) -> bool:
    """Whether *text* is the ``http`` or ``https`` URL of a Hugging Face
    model, well-formed or not (:func:`is_huggingface_source`): a target a
    project route refuses (:func:`refuse_hub_model_target`). A bare model
    id is not one: it may name a local directory."""
    stripped = text.strip()
    return stripped.lower().startswith(("http://", "https://")) and (
        is_huggingface_source(stripped)
    )


def refuse_hub_model_target(
    target: object, *, line: Line | Twins[Line] = HUB_MODEL_NOT_PROJECT_LINES
) -> None:
    """Refuse *target*, given where a project or a Git repository is read,
    when it is a Hugging Face model URL (:func:`is_hub_model_target`): the
    one classification ``loom project`` and the library's project and Git
    entry points (:func:`~pitloom.assemble.generate_project_sbom`,
    :func:`~pitloom.assemble.generate_git_project_sbom`,
    :func:`~pitloom.assemble.generate_git_sbom`) make. Anything else, a path
    object included, passes. *line* says what the model is not (a
    project, by default).

    Raises:
        pitloom.messages.CodedValueError: It names no model
            (``hf-url-invalid``, :func:`require_hf_model_id`), else it is a
            model (``target-wrong-format``, *line*: naming ``loom model``
            on the CLI and ``generate_model_sbom()`` from the library); the
            URL is named with its credentials masked.
    """
    if not isinstance(target, str) or not is_hub_model_target(target):
        return
    require_hf_model_id(target)
    raise CodedValueError(
        TARGET_WRONG_FORMAT, line=line, url=sanitize_url(target.strip())
    )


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
            a private model asked for without a token is answered so too),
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
    case, else the id given (a one-part id; a model the Hub has moved,
    whose URL given still reaches it). Its ID registry key never depends
    on whether the Hub answered, nor do its name and URL but for an
    ``owner/name`` id's letter case; its document id, spdxIds and PURL
    ``@<commit>`` follow the commit the Hub answers with."""
    provenance: dict[str, str] = {"name": "Source: Hugging Face Hub | Field: model_id"}

    hf_data = _fetch_all_hf_data(hub, model_id, as_id=as_id)
    repo_id = hub_named_id(model_id, hf_data.get("hub_info") or {})
    model_id = hub_model_name(model_id, repo_id)
    hf_url = f"{CANONICAL_PREFIX}{model_id}"
    description = _extract_description(hf_data, provenance)
    license_val, vague_raw_license = _resolve_license(hub, hf_data, repo_id, provenance)
    type_of_model, architecture, hyperparameters = _parse_config_data(
        hf_data, provenance
    )
    tag_data = _parse_info_tags(
        [str(t) for t in (hf_data.get("hub_info") or {}).get("tags", [])]
    )
    usage_domains = _extract_domains(hf_data, provenance)
    datasets = _extract_datasets(hf_data, tag_data.info_dataset_ids, provenance, hf_url)
    add_hub_dataset_metadata(datasets, hf_url, hub)
    base_model_id = _resolve_base_model_id(hf_data)
    extra_data = _build_extra_data(
        model_id,
        hf_url,
        hf_data,
        tag_data,
        vague_raw_license,
        base_model_id,
        provenance,
    )
    extra_lists = _build_extra_lists(hf_data, tag_data.arxiv_ids, provenance)
    library_name = _get_library_name(hf_data)
    producer = hub_producer_and_count(
        hf_data.get("hub_info") or {}, provenance, url_text(hf_url)
    )
    revision = hub_revision(hf_data.get("hub_info") or {}, provenance)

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
        license=license_val,
        originators=producer.originators,
        supplier=producer.supplier,
        parameter_count=producer.parameter_count,
        doi=tag_data.doi_val,
        arxiv_ids=tag_data.arxiv_ids,
        url=hf_url,
        base_model=base_model_id,
        base_model_relation=tag_data.base_model_relation,
        type_of_model=type_of_model,
        architecture=architecture,
        hyperparameters=hyperparameters,
        usage=AiModelUsage(domains=usage_domains),
        datasets=datasets,
        provenance=provenance,
        extra_data=extra_data,
        extra_lists=extra_lists,
    )
    settle_read_text(meta, "huggingface", url_text(hf_url))
    return meta
