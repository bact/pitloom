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

See also: this module is a thin facade. Fetching raw Hugging Face Hub data
and resolving the licence lives in
:mod:`pitloom.extract.remote.huggingface_fetch`; mapping that raw data onto
:class:`~pitloom.core.ai_metadata.AiModelMetadata` fields lives in
:mod:`pitloom.extract.remote.huggingface_field`.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Final
from urllib.parse import unquote

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    AiModelUsage,
)
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.core.hub_areas import HUB_GIT_AREAS
from pitloom.core.hub_repo_id import is_hub_repo_id
from pitloom.core.internal_error import reraise_internal
from pitloom.core.optional_libraries import HUB, import_failed
from pitloom.core.url_masking import sanitize_url
from pitloom.extract.ai_model.limits import settle_read_text
from pitloom.extract.remote._http_errors import remote_error, shown_url
from pitloom.extract.remote._hub_api import hub_model_name, hub_named_id
from pitloom.extract.remote._hub_files import ROUTE, HubFiles, hub_files
from pitloom.extract.remote.git_url import HUB_HOST_PATTERN, is_hub_model_url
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
from pitloom.messages import CodedValueError, emit, url_text
from pitloom.messages.network import (
    HUB_REVISION_UNPINNED_URL,
    OFFLINE_LINE,
    OFFLINE_UNUSABLE,
)
from pitloom.messages.targets import (
    HF_URL_INVALID,
    HUB_MODEL_NOT_PROJECT_LINES,
    TARGET_AMBIGUOUS_HF_URL,
    TARGET_WRONG_FORMAT,
)

log = logging.getLogger(__name__)

__all__ = [
    "is_hub_model_target",
    "is_huggingface_source",
    "log_hf_url_rewrite",
    "parse_hf_model_id",
    "read_huggingface",
    "refuse_hub_model_target",
    "require_hf_model_id",
]

# Match full HF model URLs: https://huggingface.co/owner/name[/anything], also
# as http, www.huggingface.co or hf.co, in any case of the scheme and host. A
# Space, a dataset or a kernel (``HUB_GIT_AREAS``) is a Git repository, not a
# model.
_HF_URL_RE = re.compile(
    rf"https?://{HUB_HOST_PATTERN}/"
    rf"(?!(?:{'|'.join(sorted(map(re.escape, HUB_GIT_AREAS)))})/)"
    r"([^/?#]+/[^/?#]+?)(?:[/?#].*)?$",
    re.IGNORECASE,
)
_CANONICAL_PREFIX = "https://huggingface.co/"

#: The first part of a model page's path after the model id
#: (``<id>/tree/main``, ``<id>/blob/main/README.md``): the Hub's page kinds.
_PAGE_SEGMENTS: Final = frozenset(
    {
        "blame",
        "blob",
        "commit",
        "commits",
        "discussions",
        "edit",
        "raw",
        "resolve",
        "settings",
        "tree",
    }
)
#: The path segment that starts the rest of a Hub URL after ``owner/name``.
_NEXT_SEGMENT_RE: Final = re.compile(r"/([^/?#]+)")
#: The page kinds whose next segment is a revision (a branch, tag or
#: commit): ``<id>/tree/<rev>``, ``<id>/blob/<rev>/<file>``,
#: ``<id>/commit/<sha>``.
_REVISION_PAGES: Final = _PAGE_SEGMENTS - {"discussions", "settings"}
#: The spellings of the Hub's default branch: a URL naming one asks for what
#: is read anyway.
_DEFAULT_BRANCH_NAMES: Final = frozenset({"main", "refs/heads/main"})


def log_hf_url_rewrite(source: str, model_id: str) -> None:
    """One ``INFO:`` when *source* is a Hub URL spelt other than
    ``https://huggingface.co/<id>`` (``hf.co``, ``www.``, ``http://``, a
    mixed-case host), naming the URL it is read as; credentials and query
    tokens are masked. Every route says it through :func:`read_huggingface`,
    before anything is fetched (offline too)."""
    source = source.strip()
    if _HF_URL_RE.match(source) and not source.startswith(_CANONICAL_PREFIX):
        emit(
            log,
            TARGET_AMBIGUOUS_HF_URL,
            logging.INFO,
            url=shown_url(source),
            target=f"{_CANONICAL_PREFIX}{model_id}",
        )


def parse_hf_model_id(source: str) -> str | None:
    """Return the HF model ID (``owner/name``) from a URL or direct ID.

    Returns ``None`` when *source* does not look like a Hugging Face reference.
    The check is intentionally conservative: the ``owner/name`` pattern is
    only accepted when nothing is at that path on the local file system (not
    even a dangling symbolic link), to avoid misidentifying relative project
    paths like ``models/my_model``.
    Surrounding white space is no part of it, as
    :func:`~pitloom.extract.remote.git_url.is_hub_model_url` and
    ``generate()``'s classification take it.

    A page of a model with a one-part id (one the Hub keeps for a model it
    moved: ``https://huggingface.co/gpt2/tree/main``) names that id
    (:func:`_legacy_page_id`). One with no part after the page kind is read
    as the two parts (``https://huggingface.co/gpt2/settings``, a page that
    needs a login; the Hub itself answers ``gpt2/tree`` with a 401).

    An id no Hub repository can have (``a/b--c``, ``a/b.git``, a name over
    96 characters: :func:`~pitloom.core.hub_repo_id.is_hub_repo_id`) is
    none: a URL holding one is refused (``hf-url-invalid``), a bare one is a
    path.
    """
    source = source.strip()
    url_match = _HF_URL_RE.match(source)
    if url_match:
        model_id = _legacy_page_id(url_match) or url_match.group(1)
        return model_id if is_hub_repo_id(model_id) else None

    # Accept bare owner/name that has no local counterpart
    if (
        source.count("/") == 1
        and is_hub_repo_id(source)
        and not os.path.lexists(source)
    ):
        return source

    return None


def url_revision(source: str) -> str | None:
    """The revision a Hub model URL names after a page kind
    (``<id>/tree/<rev>``, ``<id>/blob/<rev>/<file>``, ``<id>/commit/<sha>``,
    a one-part id's ``gpt2/tree/<rev>`` too), as written; a Hub ref
    ``refs/<kind>/<name>`` (``refs/pr/1``) is three segments. ``None`` when it
    names none, or ``main`` or ``refs/heads/main`` (percent-decoded), the
    Hub's default branch."""
    url_match = _HF_URL_RE.match(source.strip())
    if url_match is None:
        return None
    rest = re.split(r"[?#]", url_match.string[url_match.end(1) :], maxsplit=1)[0]
    segments = [part for part in rest.split("/") if part]
    if _legacy_page_id(url_match) is not None:
        segments = [url_match.group(1).split("/")[1], *segments]
    if len(segments) < 2 or segments[0] not in _REVISION_PAGES:
        return None
    width = 3 if segments[1] == "refs" and len(segments) >= 4 else 1
    revision = "/".join(segments[1 : 1 + width])
    return None if unquote(revision) in _DEFAULT_BRANCH_NAMES else revision


def log_hf_url_revision(source: str) -> None:
    """One ``WARNING:`` when the Hub model URL *source* names a revision
    (:func:`url_revision`): its files are read at the default branch, not
    at that revision. Said by :func:`read_huggingface` before anything is
    fetched (offline too)."""
    revision = url_revision(source)
    if revision is not None:
        emit(
            log,
            HUB_REVISION_UNPINNED_URL,
            logging.WARNING,
            url=shown_url(source.strip()),
            ref=revision,
        )


def _legacy_page_id(url_match: re.Match[str]) -> str | None:
    """The one-part model id a Hub URL matched by :data:`_HF_URL_RE` names,
    or ``None``: its path is ``<id>/<page>/<part>`` where ``<page>`` is
    one of :data:`_PAGE_SEGMENTS` and ``<part>`` is not (a revision, a
    commit). ``<owner>/tree/tree/main`` is a page of the model
    ``<owner>/tree``: the part after a page is never a page itself."""
    first, second = url_match.group(1).split("/")
    rest = url_match.string[url_match.end(1) :]
    part = _NEXT_SEGMENT_RE.match(rest)
    if second not in _PAGE_SEGMENTS or part is None:
        return None
    return None if part.group(1) in _PAGE_SEGMENTS else first


def is_huggingface_source(source: str) -> bool:
    """Return ``True`` when *source* is a Hugging Face model ID, or a URL on
    the Hub that is no Git repository
    (:func:`~pitloom.extract.remote.git_url.is_hub_model_url`): every route
    then refuses one :func:`parse_hf_model_id` reads no ID from
    (``hf-url-invalid``) instead of taking it for a local path."""
    return parse_hf_model_id(source) is not None or is_hub_model_url(source)


def require_hf_model_id(source: str) -> str:
    """The model id of the Hugging Face target *source*
    (:func:`parse_hf_model_id`): the one check every route that takes a
    Hub URL (``loom model``, ``loom project``'s refusal of a model,
    :func:`read_huggingface`) makes, so a malformed URL says so at once.

    Raises:
        pitloom.messages.CodedValueError: It names no model
            (``hf-url-invalid``), named with its credentials masked.
    """
    model_id = parse_hf_model_id(source)
    if model_id is None:
        raise CodedValueError(HF_URL_INVALID, url=sanitize_url(source.strip()))
    return model_id


def is_hub_model_target(text: str) -> bool:
    """Whether *text* is the ``http`` or ``https`` URL of a Hugging Face
    model, well-formed or not (:func:`is_huggingface_source`): a target a
    project route refuses (:func:`refuse_hub_model_target`). A bare model
    id is not one: it may name a local directory."""
    stripped = text.strip()
    return stripped.lower().startswith(("http://", "https://")) and (
        is_huggingface_source(stripped)
    )


def refuse_hub_model_target(target: object) -> None:
    """Refuse *target*, given where a project is read, when it is a Hugging
    Face model URL (:func:`is_hub_model_target`): the one classification
    ``loom project`` and the library's project entry points
    (:func:`~pitloom.assemble.generate_project_sbom`,
    :func:`~pitloom.assemble.generate_git_project_sbom`) make. Anything else,
    a path object included, passes.

    Raises:
        pitloom.messages.CodedValueError: It names no model
            (``hf-url-invalid``, :func:`require_hf_model_id`), else it is a
            model (``target-wrong-format``, naming ``loom model`` on the
            CLI and ``generate_model_sbom()`` from the library); the URL is
            named with its credentials masked.
    """
    if not isinstance(target, str) or not is_hub_model_target(target):
        return
    require_hf_model_id(target)
    raise CodedValueError(
        TARGET_WRONG_FORMAT,
        line=HUB_MODEL_NOT_PROJECT_LINES,
        url=sanitize_url(target.strip()),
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
        ValueError: If *source* is not a valid Hugging Face URL or model ID.
        pitloom.extract.remote.errors.RemoteSourceError: The policy is
            offline (``huggingface.offline``, ``offline-unusable``), or the
            Hub knows no model by that id that this run can read
            (``huggingface.repository-not-found``, ``input-not-found/hub``;
            a private model asked for without a token is answered so too),
            before any of its files is fetched.
        Exception: Whatever the policy's ``check_url`` raises, unchanged.
    """
    try:
        __import__(HUB.module)
    except Exception as exc:  # a broken install raises more than ImportError
        reraise_internal(exc)
        raise import_failed(HUB, exc) from exc

    model_id = require_hf_model_id(source)
    hf_url = f"{_CANONICAL_PREFIX}{model_id}"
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
    hf_url = f"{_CANONICAL_PREFIX}{model_id}"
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
