# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Hugging Face Hub I/O and licence resolution helpers.

Downloads and parses raw data from a Hugging Face Hub repository
(``config.json``, the model card, ``model_info()``, and licence files) and
resolves the model's SPDX license identifier. The files are downloaded by
:class:`~pitloom.extract.remote._hub_files.HubFiles` (each capped by its kind:
a JSON file at :data:`~pitloom.extract.remote._hub_files.HUB_JSON_CAP`, the
card at :data:`~pitloom.enrich.readme.MODEL_CARD_CAP`, a licence file at
:data:`~pitloom.extract._license_detect.LICENSE_FILE_CAP`; each redirect
checked, removed after the read) and read within the same caps;
``model_info()`` (which also lists the repository's files) is a
``huggingface_hub`` API request, given a timeout.
With the Hub refused (``HubFiles.asks_hub`` false), nothing is asked of it:
the model keeps its id and URL only.

See also: :mod:`pitloom.extract.remote.huggingface` (public facade) and
:mod:`pitloom.extract.remote.huggingface_field` (field-extraction helpers that
turn this module's raw data into :class:`~pitloom.core.ai_metadata.AiModelMetadata`
fields).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from typing import Any, NamedTuple

from pitloom.core import claim as cm
from pitloom.core import run_settings
from pitloom.core.dataset_metadata import FurtherLicences
from pitloom.core.hub_repo_id import hub_repo_key
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import record_claim
from pitloom.core.quote_source import quote_source
from pitloom.enrich.readme import (
    MODEL_CARD_CAP,
    CardKind,
    read_card,
    say_unread_card_tags,
)
from pitloom.extract._license_detect import LICENSE_FILE_CAP, read_license_file
from pitloom.extract._license_entries import file_origin, matched_claim
from pitloom.extract.card_licence import CARD_LICENSE_POINTER, card_licences
from pitloom.extract.remote._hub_api import (
    hub_named_id,
    is_gated,
    is_repository_not_found,
    model_not_found,
    reads_as_path,
    refuse_unconfirmed,
    repo_page_url,
    say_hub_failure,
)
from pitloom.extract.remote._hub_claims import HubRepo, card_claim
from pitloom.extract.remote._hub_files import (
    HUB_JSON_CAP,
    FileKind,
    HubFiles,
    hub_offline,
    local_reason,
)
from pitloom.extract.remote._hub_outcomes import FAILURE_KEY
from pitloom.logging_config import field_loss_suffix, one_line
from pitloom.messages import emit
from pitloom.messages.network import (
    HUB_ID_CASE,
    HUB_ID_MOVED,
    HUB_REVISION_UNPINNED,
)

log = logging.getLogger(__name__)

# A card YAML licence that is a placeholder (``other``, ``custom``, ...) falls
# back to license-file detection (:func:`is_vague_license_value`).
# Filenames (case-sensitive, root of repo) considered licence candidates.
# Listed in priority order: no extension first, then common suffixes.
_HF_LICENSE_FILENAMES: tuple[str, ...] = (
    "LICENSE",
    "LICENCE",
    "COPYING",
    "NOTICE",
    "LICENSE.txt",
    "LICENSE.md",
    "LICENCE.txt",
    "LICENCE.md",
    "COPYING.txt",
    "COPYING.md",
)

#: The card fields a model card that cannot be read leaves unset.
_CARD_FIELDS_SKIPPED = field_loss_suffix(
    "skipped",
    "license",
    "datasets",
    "tags",
    "base_model",
    "library_name",
    "language",
    "pipeline_tag",
    "model-index",
)

#: What a failed ``model_info()`` leaves unrecorded: what it states, and the
#: licence files, whose names only it gives; and the id the model is named by,
#: which without its ``id`` is the one given, in its letter case
#: (:func:`~pitloom.extract.remote._hub_api.hub_model_name`).
MODEL_INFO_OUTCOME = (
    "author, sha, created_at, last_modified, downloads, tags, "
    "safetensors.total and gguf.total not recorded; licence files not looked "
    "for; the model is named by the id as given"
)
#: The same for an id refused next (``refuse_unconfirmed``).
_UNCONFIRMED_OUTCOME = "no model read"

#: A Hub model card: the model repository's ``README.md``, read as a local
#: one is (within :data:`~pitloom.enrich.readme.MODEL_CARD_MAX_BYTES`).
HUB_MODEL_CARD = CardKind(
    ("README.md",),
    "model card",
    MODEL_CARD_CAP,
    _CARD_FIELDS_SKIPPED,
    use="for the model card",
)


def _safe_load_json(
    hub: HubFiles, model_id: str, filename: str, revision: str | None = None
) -> dict[str, Any] | None:
    """Download *filename* from *model_id* (within :data:`HUB_JSON_CAP`)
    and return the JSON object it holds, or ``None``: silently when the
    repository does not hold it (a model without ``generation_config.json``),
    with one ``WARNING:`` when the download fails or is over the cap
    (:meth:`HubFiles.read`), at ``DEBUG`` when it is not a JSON object."""
    kind = FileKind(HUB_JSON_CAP, f"{filename} not read", cm.KIND_REPOSITORY)
    local_path = hub.read(model_id, filename, revision=revision, kind=kind)
    if local_path is None:
        return None
    try:
        # Bytes, not text: a UTF-8 BOM is accepted, as the format allows.
        data = json.loads(local_path.read_bytes())
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        log.debug(
            "Failed to load %s for %s: %s",
            quote_source(filename),
            model_id,
            one_line(local_reason(exc)),
        )
        return None
    return data if isinstance(data, dict) else None


def _load_model_card(
    hub: HubFiles, model_id: str, revision: str | None = None
) -> tuple[str | None, dict[str, Any]]:
    """The whole model card (front matter included, as the description
    helper expects), within :data:`~pitloom.enrich.readme.MODEL_CARD_MAX_BYTES`
    (:func:`~pitloom.enrich.readme.read_card`, as a local card is read), and
    its YAML frontmatter as a dict, as the file states it (``tags`` as a list
    without repeats, as ``huggingface_hub`` gives it); ``(None, {})``
    silently when the repository has no ``README.md``, with one ``WARNING:``
    when it cannot be fetched or read (:func:`~pitloom.enrich.readme.read_card`
    says each failure it meets itself)."""
    kind = FileKind(MODEL_CARD_CAP, "model card not read", cm.KIND_CARD)
    local_path = hub.read(model_id, "README.md", revision=revision, kind=kind)
    if local_path is None:
        return None, {}
    read = read_card(local_path, HUB_MODEL_CARD, name=model_id)
    if read is None:
        return None, {}
    text, frontmatter = read
    card_data = dict(frontmatter or {})
    if say_unread_card_tags(card_data.get("tags"), model_id):
        del card_data["tags"]
    elif "tags" in card_data:
        card_data["tags"] = _unique_list(card_data["tags"])
    return text or None, card_data


def _unique_list(value: Any) -> Any:
    """*value* as ``huggingface_hub``'s card data gives ``tags``: a string
    as a one-item list, a list without its repeats (first kept, in order);
    anything else unchanged."""
    if isinstance(value, str):
        return [value]
    if not isinstance(value, list):
        return value
    unique: list[Any] = []
    for item in value:
        if item not in unique:
            unique.append(item)
    return unique


def _load_model_info(model_id: str, *, as_id: bool = False) -> dict[str, Any]:
    """Return a subset of ``model_info()`` fields as a plain dict.

    The returned dict may contain:

    * ``author``, ``sha``, ``created_at``, ``last_modified``, ``downloads``
      - standard Hub metadata
    * ``id`` - the id the Hub names the repository by, which is not always
      *model_id* as spelt (another letter case, a renamed or moved model);
      read through :func:`~pitloom.extract.remote._hub_api.hub_named_id`.
    * ``tags`` - the full computed tag list from the Hub API, which includes
      prefix-encoded metadata (``base_model:relation:id``, ``arxiv:*``,
      ``doi:*``, ``dataset:*``) that is not always present in the model card
      YAML ``tags`` field.
    * ``safetensors_total`` - the Hub's stated parameter count
      (``safetensors.total``), kept as the Hub sent it; absent when the
      repository has no Safetensors metadata.
    * ``gguf_total`` - the same from the GGUF metadata (``gguf.total``),
      kept only when there is no Safetensors metadata.
    * ``license_files`` - the licence file names the repository holds
      (:data:`_HF_LICENSE_FILENAMES`), in priority order, read from the
      file list ``model_info()`` sends with the same ``sha``; absent when the
      response has no file list, ``[]`` when it lists none of them.

    When the request fails, said as one ``WARNING:`` naming what is not
    recorded (:func:`~pitloom.extract.remote._hub_api.say_hub_failure`):
    ``{}``, or only ``failure``, the source outcome of the request, when
    that function gives one.

    Raises:
        InternalError: Raised while reading the answer, unchanged.
        pitloom.extract.remote.errors.RemoteSourceError: The Hub knows no
            repository *model_id* this run can read
            (:func:`~pitloom.extract.remote._hub_api.is_repository_not_found`):
            ``huggingface.repository-not-found``, ``input-not-found/hub``,
            whose line also says *model_id* is no local path when *as_id*
            (the target was spelt as an id). Or, for such an id that reads
            as a path, the request failed and does not say that there is
            such a model
            (:func:`~pitloom.extract.remote._hub_api.refuse_unconfirmed`).
    """
    try:
        # pylint: disable-next=import-outside-toplevel
        from huggingface_hub import model_info

        info = model_info(model_id, timeout=run_settings.SOCKET_TIMEOUT_SECONDS)
        result: dict[str, Any] = {}
        named = getattr(info, "id", None)
        if isinstance(named, str):
            result["id"] = named
        if info.author:
            result["author"] = str(info.author)
        if info.sha:
            result["sha"] = str(info.sha)
        if info.created_at:
            result["created_at"] = info.created_at.isoformat()
        if info.last_modified:
            result["last_modified"] = info.last_modified.isoformat()
        if getattr(info, "downloads", None) is not None:
            result["downloads"] = info.downloads
        if info.tags:
            result["tags"] = list(info.tags)
        siblings = getattr(info, "siblings", None)
        if siblings is not None:
            result["license_files"] = _license_files_in(
                str(sibling.rfilename) for sibling in siblings
            )
        result.update(_stated_total(info))
        return result
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        return _model_info_failure(exc, model_id, as_id=as_id)


def _model_info_failure(
    exc: Exception, model_id: str, *, as_id: bool
) -> dict[str, Any]:
    """What :func:`_load_model_info` returns, or raises, when *exc* stopped
    its request."""
    if is_repository_not_found(exc):
        # No such model: nothing of it is read, and no SBOM is written.
        raise model_not_found(model_id, as_id=as_id) from exc
    refused = as_id and reads_as_path(model_id) and not is_gated(exc)
    failure = say_hub_failure(
        log,
        exc,
        url=repo_page_url(model_id),
        outcome=_UNCONFIRMED_OUTCOME if refused else MODEL_INFO_OUTCOME,
        seconds=run_settings.SOCKET_TIMEOUT_SECONDS,
    )
    if refused:
        refuse_unconfirmed(model_id)
    return {} if failure is None else {FAILURE_KEY: failure}


def _stated_total(info: Any) -> dict[str, Any]:
    """The parameter count ``model_info()`` (*info*) states, as the Hub sent
    it: ``safetensors_total``, else ``gguf_total``, else nothing."""
    if info.safetensors is not None:
        return {"safetensors_total": info.safetensors.total}
    gguf = getattr(info, "gguf", None)  # a plain dict, as the Hub sent it
    if isinstance(gguf, Mapping) and "total" in gguf:
        return {"gguf_total": gguf["total"]}
    return {}


def _license_files_in(files: Iterable[str]) -> list[str]:
    """Return the subset of :data:`_HF_LICENSE_FILENAMES` that *files* holds,
    in priority order."""
    existing = set(files)
    return [name for name in _HF_LICENSE_FILENAMES if name in existing]


def _detect_license_from_hf_files(
    hub: HubFiles,
    model_id: str,
    revision: str | None = None,
    *,
    license_files: Sequence[str] | None,
) -> tuple[str | None, str | None]:
    """Try to detect an SPDX license ID from licence files in a HF repository.

    Downloads each of *license_files* (the names ``model_info()`` showed the
    repository holds, in priority order; ``None`` when it showed no file
    list) and runs
    :func:`~pitloom.extract._license_text_match.read_license_text`
    on the content, stopping at a file that holds the texts of several
    licences (no licence, and a later file names only one of them). That
    file, or one that is only a notice, which gives no licence (nothing is
    stated here), is said
    (:func:`~pitloom.extract._license_text_match.say_reading`).

    Returns ``(spdx_id, file name)`` when a match is found above the
    default threshold, or ``(None, None)`` otherwise (at once, asking
    nothing, with the Hub refused: :attr:`HubFiles.asks_hub`, or with no
    file to read). Each file is
    downloaded and read within
    :data:`~pitloom.extract._license_detect.LICENSE_FILE_CAP`, as every
    licence file Pitloom reads is. Requires the ``licenseid`` package and
    its database (``licenseid update --source packaged``).
    """
    if not hub.asks_hub or not license_files:
        return None, None
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract._license_text_match import (
        read_license_text,
        say_reading,
    )

    kind = FileKind(LICENSE_FILE_CAP, "license file not read")
    for filename in license_files:
        local_path = hub.read(model_id, filename, revision=revision, kind=kind)
        if local_path is None:
            continue
        shown = f"{model_id}/{filename}"
        raw = read_license_file(local_path, shown=shown)
        if raw is None:
            continue
        text = raw.decode("utf-8", errors="replace").strip()
        if not text:
            continue

        reading = read_license_text(text)
        say_reading(reading, text, shown)
        if reading.several_texts:
            break
        if reading.expression:
            return reading.expression, filename

    return None, None


def _say_hub_named(typed: str, named: str) -> None:
    """The one line for a model asked for as *typed* that the Hub names
    *named*, another spelling: in another letter case, an ``INFO:``
    (``url-moved/hub-id-case``) saying the model is named as the Hub spells
    it (:func:`~pitloom.extract.remote._hub_api.hub_model_name`); by another
    id, which the model keeps, a ``WARNING:`` (``url-moved/hub-id``)."""
    url, target = repo_page_url(typed), repo_page_url(named)
    if hub_repo_key(named) != hub_repo_key(typed):
        emit(log, HUB_ID_MOVED, logging.WARNING, url=url, target=target)
        return
    emit(log, HUB_ID_CASE, logging.INFO, url=url, target=target)


def _fetch_all_hf_data(
    hub: HubFiles, model_id: str, *, as_id: bool = False
) -> dict[str, Any]:
    """Fetch all remote HF data sources and return them as a single dict;
    each file at the revision ``model_info()`` states, else at the default
    branch, said once per model (``hub-revision-unpinned``; not under
    ``HF_HUB_OFFLINE``, which reads no file), from the repository as the
    Hub names it (:func:`~pitloom.extract.remote._hub_api.hub_named_id`),
    said when that is not *model_id* as spelt (:func:`_say_hub_named`).
    With the Hub refused (:attr:`HubFiles.asks_hub`), nothing is asked of
    it: every source is absent, said by nothing more (the refusal was said
    once). A model the Hub knows no repository for raises before any file
    is fetched (:func:`_load_model_info`, *as_id* as there); so does an id
    that reads as a path, when the Hub gave no usable
    answer
    (:func:`~pitloom.extract.remote._hub_api.refuse_unconfirmed`)."""
    if not hub.asks_hub:
        if as_id:
            refuse_unconfirmed(model_id)
        return {
            "config": None,
            "tokenizer_config": None,
            "generation_config": None,
            "card_text": None,
            "card_data": {},
            "hub_info": {},
        }
    hub_info = _load_model_info(model_id, as_id=as_id)
    typed, model_id = model_id, hub_named_id(model_id, hub_info)
    if model_id != typed:
        _say_hub_named(typed, model_id)
    raw_revision = hub_info.get("sha")
    revision = str(raw_revision) if raw_revision else None
    if revision is None and not hub_offline():
        emit(
            log,
            HUB_REVISION_UNPINNED,
            logging.WARNING,
            url=repo_page_url(model_id),
        )
    card_text, card_data = _load_model_card(hub, model_id, revision)
    return {
        "config": _safe_load_json(hub, model_id, "config.json", revision=revision),
        "tokenizer_config": _safe_load_json(
            hub, model_id, "tokenizer_config.json", revision=revision
        ),
        "generation_config": _safe_load_json(
            hub, model_id, "generation_config.json", revision=revision
        ),
        "card_text": card_text,
        "card_data": card_data,
        "hub_info": hub_info,
    }


class HubLicence(NamedTuple):
    """The licence of a Hub model."""

    text: str | None
    #: The licences the card lists after *text*.
    further: FurtherLicences | None = None
    #: The card's value that names no licence (``other``), as written, for
    #: ``extra_data["hf.license_raw"]``.
    vague: str | None = None


def _resolve_license(
    hub: HubFiles,
    hf_data: dict[str, Any],
    model_id: str,
    provenance: dict[str, str],
    repo: HubRepo,
) -> HubLicence:
    """The licence of the model *model_id*: those its card names
    (:func:`~pitloom.extract.card_licence.card_licences`). With none, or a
    vague value, the one its licence files hold; ``unknown`` that they cannot
    improve is returned as stated (a ``NOASSERTION``). Its claim, in
    *provenance*, is of the card or of the licence file of *repo*, the text
    matched being the repository's own.
    """
    card_data: dict[str, Any] = hf_data.get("card_data") or {}
    hub_info: dict[str, Any] = hf_data.get("hub_info") or {}
    raw_revision = hub_info.get("sha")
    revision = str(raw_revision) if raw_revision else None
    stated = card_licences(card_data.get("license"), repo_page_url(model_id))
    from_card = card_claim(cm.LICENSE_FIELD, CARD_LICENSE_POINTER, repo)
    if stated.texts:
        record_claim(provenance, from_card)
        return HubLicence(stated.texts[0], stated.further, stated.vague)

    detected_id, file = _detect_license_from_hf_files(
        hub, model_id, revision=revision, license_files=hub_info.get("license_files")
    )
    if detected_id and file:
        matched = matched_claim(file_origin(file, repo.url))
        record_claim(provenance, replace(matched, rule=repo.rule))
        return HubLicence(detected_id, vague=stated.vague)
    if stated.vague and stated.vague.lower() == "unknown":
        # Nothing detected: the card itself says it does not know, which is a
        # statement (``NOASSERTION``), unlike ``other``/``custom``.
        record_claim(provenance, from_card)
        return HubLicence(stated.vague, vague=stated.vague)
    return HubLicence(None, vague=stated.vague)
