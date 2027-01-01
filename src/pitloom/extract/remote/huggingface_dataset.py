# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Hub dataset repository of each dataset a Hugging Face model card
lists: what its own card and ``dataset_info()`` state, onto the dataset's
:class:`~pitloom.core.dataset_metadata.DatasetMetadata`.

Read, each 1:1 and only when stated:

* licence: the card's ``license`` (with ``license_name`` and
  ``license_link`` for ``other``), through
  :func:`~pitloom.extract.dataset.licence.dataset_licence`;
* description: the card's first prose paragraph, as for a model
  (:func:`~pitloom.extract.remote._card_description.card_description`);
* keywords: the card's ``tags``;
* version: the revision's commit hash (``dataset_info()`` ``sha``), as for
  a model;
* creator: the repository owner (``dataset_info()`` ``author``), recorded
  as a model's owner is.

Called by :func:`~pitloom.extract.remote.huggingface.read_huggingface`
only, so a dataset is looked up exactly when its model is (and, with the
Hub refused, never: :attr:`~pitloom.extract.remote._hub_files.HubFiles.asks_hub`).
A failed request is one ``WARNING:`` and the dataset keeps its name and
download URL; a field the dataset does not state is left unset, silently.

See also: :mod:`pitloom.extract.remote.huggingface_fetch` (the model's own
Hub requests) and :mod:`pitloom.extract.dataset.card` (a local dataset card).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from pitloom.core import claim as cm
from pitloom.core import run_settings
from pitloom.core.dataset_metadata import (
    DATASET_CREATOR_KEY,
    DatasetMetadata,
    DatasetReference,
)
from pitloom.core.dataset_names import dataset_key
from pitloom.core.field_origin import json_pointer, located
from pitloom.core.hub_dataset_id import HUB_DATASETS_PREFIX, is_hub_dataset_id
from pitloom.core.internal_error import reraise_internal
from pitloom.core.model_originators import originator_names
from pitloom.core.purl import commit_hash
from pitloom.core.source_metadata import model_cap
from pitloom.enrich.readme import MODEL_CARD_MAX_BYTES, CardKind, read_card
from pitloom.extract._license_outcomes import Unread
from pitloom.extract.dataset.card import card_tags
from pitloom.extract.dataset.licence import (
    HUB_CARD,
    LICENSE_FIELD,
    LICENSE_LINK_FIELD,
    LICENSE_NAME_FIELD,
    apply_dataset_licence,
    dataset_licence,
)
from pitloom.extract.remote._card_description import CardParagraph, card_paragraph
from pitloom.extract.remote._hub_api import (
    repo_page_url,
    said_downgrade,
    say_hub_failure,
)
from pitloom.extract.remote._hub_claims import (
    HubRepo,
    api_claim,
    card_claim,
    hub_entry,
    owner_claim,
)
from pitloom.extract.remote._hub_files import FileKind, HubFiles
from pitloom.extract.remote._hub_outcomes import FAILURE_KEY, limit_outcome
from pitloom.logging_config import field_loss_suffix
from pitloom.messages.files import (
    Cap,
    warn_over_cap,
)

log = logging.getLogger(__name__)

__all__ = ["MAX_HUB_DATASET_LOOKUPS", "add_hub_dataset_metadata"]

#: The most datasets of one model looked up on the Hub: one model card can
#: list any number, and each costs two requests.
MAX_HUB_DATASET_LOOKUPS = 20
_LOOKUP_CAP = Cap(MAX_HUB_DATASET_LOOKUPS, "dataset", "Hub-dataset-lookup")

_FIELDS_SKIPPED = ("license", "description", "keywords")

#: What a failed ``dataset_info()`` leaves unrecorded: the card is not read
#: either, as its revision is not known.
DATASET_INFO_OUTCOME = (
    "licence, description, keywords, version and creator not recorded"
)

#: A Hub dataset card: the dataset repository's ``README.md``.
HUB_DATASET_CARD = CardKind(
    ("README.md",),
    "Hugging Face dataset card",
    Cap(MODEL_CARD_MAX_BYTES, "byte", "dataset-card"),
    field_loss_suffix("skipped", *_FIELDS_SKIPPED),
    use="for the Hugging Face dataset card",
)
#: How a Hub dataset card is downloaded: within its own cap.
_CARD_FILE = FileKind(HUB_DATASET_CARD.cap, "dataset card not read", cm.KIND_CARD)


def _load_dataset_info(dataset_id: str) -> dict[str, Any] | None:
    """The ``author`` and ``sha`` that ``dataset_info()`` states (``None``
    when not given). When the request fails, with one ``WARNING:`` naming
    what is not recorded
    (:func:`~pitloom.extract.remote._hub_api.say_hub_failure`): only
    ``failure``, the source outcome of the request, when that function
    gives one, else ``None``.

    Raises:
        InternalError: Raised by the request, unchanged.
    """
    try:
        # pylint: disable-next=import-outside-toplevel
        from huggingface_hub import dataset_info

        with said_downgrade(log):
            info = dataset_info(dataset_id, timeout=run_settings.SOCKET_TIMEOUT_SECONDS)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        failure = say_hub_failure(
            log,
            exc,
            url=repo_page_url(dataset_id, "dataset"),
            outcome=DATASET_INFO_OUTCOME,
            seconds=run_settings.SOCKET_TIMEOUT_SECONDS,
        )
        if failure is None:
            return None
        return {FAILURE_KEY: failure}
    # As the Hub sent them: the readers of each check its type.
    return {"author": info.author, "sha": info.sha}


def _load_dataset_card(
    hub: HubFiles, dataset_id: str, revision: str | None
) -> tuple[str | None, dict[str, Any]]:
    """The card text and frontmatter of *dataset_id* at *revision*, the
    card downloaded and read within :data:`MODEL_CARD_MAX_BYTES`;
    ``(None, {})`` when the repository has no card (silently) or it cannot
    be fetched or read (one ``WARNING:``, from :meth:`HubFiles.read` or
    :func:`~pitloom.enrich.readme.read_card`)."""
    local_path = hub.read(
        dataset_id,
        "README.md",
        revision=revision,
        kind=_CARD_FILE,
        repo_type="dataset",
    )
    if local_path is None:
        return None, {}
    unread: list[Unread] = []
    read = read_card(Path(local_path), HUB_DATASET_CARD, name=dataset_id, unread=unread)
    hub.outcomes.keep_card(("dataset", dataset_id), unread)
    if read is None:
        return None, {}
    return read.text, read.frontmatter or {}


def _apply_card(
    meta: DatasetMetadata, text: str | None, card: dict[str, Any], repo: HubRepo
) -> None:
    """Set on *meta* the licence, description and keywords *card* (the
    frontmatter) and *text* (the whole card) state. The card's claims have
    the dataset's page (*repo*) as container."""
    where = f"Hugging Face dataset {meta.name}"
    licence = dataset_licence(
        card.get(LICENSE_FIELD),
        name=card.get(LICENSE_NAME_FIELD),
        link=card.get(LICENSE_LINK_FIELD),
        where=where,
        lister=HUB_CARD,
    )
    apply_dataset_licence(
        meta,
        licence,
        lambda fields: card_claim(
            LICENSE_FIELD, located(f"#{json_pointer(field)}" for field in fields), repo
        ),
    )
    found: CardParagraph | None = None
    if text:
        found = card_paragraph(text)
    if found is not None and found.text:
        meta.description = found.text
        meta.provenance["description"] = hub_entry(
            card_claim(
                "description",
                None,
                repo,
                parsed=cm.TECHNIQUE_FIRST_PARAGRAPH,
                cut=found.cut,
            )
        )
    keywords = card_tags(card.get("tags"), where)
    if keywords:
        # No SBOM property holds them, so they have no entry (step 4, Q8).
        meta.keywords = keywords


def _apply_info(meta: DatasetMetadata, info: dict[str, Any]) -> None:
    """Set on *meta* the version and creator *info* states."""
    version = commit_hash(info.get("sha"))
    if version:
        meta.version = version
        meta.provenance["version"] = hub_entry(
            api_claim("version", "#/sha", cm.ORIGINATOR, rule=cm.RULE_DEFAULT_BRANCH)
        )
    owners = originator_names(info.get("author"))
    if owners:
        meta.creator = owners[0]
        meta.provenance[DATASET_CREATOR_KEY] = hub_entry(
            owner_claim(DATASET_CREATOR_KEY)
        )


def _look_up(hub: HubFiles, meta: DatasetMetadata) -> None:
    """Fill *meta* from the Hub dataset repository its name is the id of;
    a request or a card's download that failed is kept as a source outcome
    of the dataset."""
    dataset_id = meta.name
    info = _load_dataset_info(dataset_id)
    if info is None:
        return
    failure = info.get(FAILURE_KEY)
    if failure is not None:
        meta.source_outcome.append(failure)
        return
    _apply_info(meta, info)
    sha = info.get("sha")
    revision = sha if isinstance(sha, str) and sha else None
    text, card = _load_dataset_card(hub, dataset_id, revision)
    repo = HubRepo(HUB_DATASETS_PREFIX + dataset_id, unpinned=revision is None)
    meta.source_outcome += hub.outcomes_of(dataset_id, repo.url, repo_type="dataset")
    _apply_card(meta, text, card, repo)


def add_hub_dataset_metadata(
    datasets: list[DatasetReference], where: str, hub: HubFiles
) -> None:
    """Fill each of *datasets* (named by its Hub dataset id, as a model card
    gives it) from its Hub repository, in card order. A name that is not a
    dataset id (:func:`~pitloom.core.hub_dataset_id.is_hub_dataset_id`) is
    not looked up; past :data:`MAX_HUB_DATASET_LOOKUPS`
    ids, the rest are not either, with one ``WARNING:`` naming *where* (the
    model). A repeat of a dataset (:func:`~pitloom.core.dataset_names.dataset_key`)
    is not looked up again: the caller lists each dataset once
    (:func:`~pitloom.core.dataset_names.distinct_dataset_names`). Each card
    is downloaded by *hub*. With the Hub refused (:attr:`HubFiles.asks_hub`),
    none is looked up, said by nothing more (the refusal was said once)."""
    if not hub.asks_hub:
        return
    ids = list(dict.fromkeys(dataset_key(r.metadata.name) for r in datasets))
    ids = [i for i in ids if is_hub_dataset_id(i)]
    if len(ids) > MAX_HUB_DATASET_LOOKUPS:
        skipped = len(ids) - MAX_HUB_DATASET_LOOKUPS
        outcome = f"the first {MAX_HUB_DATASET_LOOKUPS} looked up, {skipped} not"
        warn_over_cap(log, model_cap(_LOOKUP_CAP, "huggingface"), where, outcome)
    allowed = set(ids[:MAX_HUB_DATASET_LOOKUPS])
    past = set(ids[MAX_HUB_DATASET_LOOKUPS:])
    for ref in datasets:
        key = dataset_key(ref.metadata.name)
        if key in allowed:
            _look_up(hub, ref.metadata)
        elif key in past:
            ref.metadata.source_outcome.append(limit_outcome(_LOOKUP_CAP))
