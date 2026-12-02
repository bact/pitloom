# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The datasets a base model's own Hugging Face card states, read for the
base model of a model (:attr:`pitloom.core.base_model.BaseModelReference.datasets`).

A base model known by a Hub id
(:func:`~pitloom.core.base_model.hub_model_id`) is looked up once per run:
``model_info()`` (its revision and tags) and its card, through the same
:class:`~pitloom.extract.remote._hub_files.HubFiles` and readers a Hub model
is read through, so the card is capped, pinned to the revision and cached in
the run's temporary folder alike. Its ``datasets:`` (else its ``dataset:``
tags, as for a model) are the **base model's** datasets, recorded as such
with the base model's card as their source, evidence level ``declared``;
the scanned model is not said to have been trained on them. Only that one
level is read: the base's own base models are not followed.

Each dataset the scanned model does not list itself is then looked up like a
model's own (:mod:`pitloom.extract.remote.huggingface_dataset`); one it
lists is not asked for again.

Absent data is silent: a base with no card, or a card that lists no dataset,
is ``datasets == []``. A failed request is one coded ``WARNING:`` naming the
base model's page (:func:`~pitloom.extract.remote._hub_api.say_hub_failure`)
and ``datasets`` stays ``None``; so does a card that is there but was not
read (its download failed or was over the cap, or it could not be parsed:
said by the card reader). A one-part name the Hub knows no repository for
(``llama-2``) was only guessed to be a Hub id: silent (``DEBUG``), ``None``.
A two-part id or a Hub page address the Hub knows none for is one
``input-not-found/hub`` ``WARNING:``. Each failure is cached for the run, so
said once. With the Hub refused
(:attr:`~pitloom.extract.remote._hub_files.HubFiles.asks_hub`) nothing is
asked, said by nothing more.

The provenance of the datasets names the base model's card field and the
revision read (``Value: model_info sha <hash>``, the field the model's own
Hub route records its version from).

See also: :mod:`pitloom.enrich.base_datasets` (the enricher that calls it for
every route) and :mod:`pitloom.assemble.spdx3._ai_lineage_datasets` (how the
SBOM writes them).
"""

from __future__ import annotations

import copy
import logging
from collections.abc import Callable, Iterable
from typing import Final, NamedTuple

from pitloom.core.base_model import (
    BaseModelReference,
    base_model_key,
    hub_model_id,
    hub_model_page_id,
)
from pitloom.core.dataset_metadata import DatasetReference
from pitloom.core.dataset_names import dataset_key
from pitloom.core.evidence import DECLARED, evidence_segment
from pitloom.core.internal_error import reraise_internal
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.core.purl import commit_hash
from pitloom.extract.remote._http_fetch import SOCKET_TIMEOUT_SECONDS
from pitloom.extract.remote._hub_api import (
    is_repository_not_found,
    repo_page_url,
    say_hub_failure,
)
from pitloom.extract.remote._hub_files import HubFiles
from pitloom.extract.remote.huggingface_dataset import add_hub_dataset_metadata
from pitloom.extract.remote.huggingface_fetch import read_base_card
from pitloom.extract.remote.huggingface_field import card_dataset_references
from pitloom.messages import emit
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.targets import INPUT_NOT_FOUND_HUB

log = logging.getLogger(__name__)

__all__ = [
    "BASE_INFO_OUTCOME",
    "MAX_HUB_BASE_LOOKUPS",
    "BaseCardCache",
    "add_base_model_datasets",
]

#: The most base models of one model looked up on the Hub: each costs a
#: ``model_info()``, a card download and a lookup of each of its datasets.
MAX_HUB_BASE_LOOKUPS: Final = 10
_LOOKUP_CAP: Final = Cap(MAX_HUB_BASE_LOOKUPS, "item", "Hub-base-model-lookup")

#: What a failed ``model_info()`` of a base model leaves unrecorded.
BASE_INFO_OUTCOME: Final = "datasets of the base model not recorded"

_SOURCE: Final = "Hugging Face Hub"


class _BaseRead(NamedTuple):
    """What one base model's card stated."""

    datasets: list[DatasetReference]
    provenance: str | None  # of the ``datasets`` field; ``None`` when none


#: The base models read so far in one run: the key of its Hub id
#: (:func:`~pitloom.core.base_model.base_model_key`) -> what its card
#: stated, ``None`` for one that could not be read (not asked again).
BaseCardCache = dict[str, "_BaseRead | None"]


class _HubBase(NamedTuple):
    """A base model to look up: its Hub id, and whether that id was only
    guessed (a one-part name, no Hub page stated)."""

    hub_id: str
    guessed: bool


def _is_guess(reference: BaseModelReference, hub_id: str) -> bool:
    """Whether *hub_id*, :func:`~pitloom.core.base_model.hub_model_id` of
    *reference*, is a one-part name taken for a Hub id: no two-part id and
    no Hub page address (its own or its repository's) stated it."""
    stated = (reference.model_id.strip(), (reference.repo_url or "").strip())
    return "/" not in hub_id and all(hub_model_page_id(s) is None for s in stated)


def _say_not_found(base: _HubBase) -> None:
    """Say that the Hub knows no repository *base*: ``DEBUG`` for a guessed
    one-part name (absent data: the card named no Hub model), else one
    ``input-not-found/hub`` ``WARNING:`` naming its page."""
    url = repo_page_url(base.hub_id)
    if base.guessed:
        log.debug("The Hub knows no model %s; the base model name is no Hub id", url)
        return
    emit(log, INPUT_NOT_FOUND_HUB, logging.WARNING, url=url, outcome=BASE_INFO_OUTCOME)


def _base_info(base: _HubBase) -> dict[str, object] | None:
    """The ``sha`` and ``tags`` ``model_info()`` states of *base* (as the
    Hub sent them: the readers check their types); ``None`` when the
    request fails, with one ``WARNING:``
    (:func:`~pitloom.extract.remote._hub_api.say_hub_failure`), or when the
    Hub knows no such repository (:func:`_say_not_found`).

    Raises:
        InternalError: Raised by the request, unchanged.
    """
    hub_id = base.hub_id
    try:
        # pylint: disable-next=import-outside-toplevel
        from huggingface_hub import model_info

        info = model_info(hub_id, timeout=SOCKET_TIMEOUT_SECONDS)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        if is_repository_not_found(exc):
            _say_not_found(base)
            return None
        say_hub_failure(
            log,
            exc,
            url=repo_page_url(hub_id),
            outcome=BASE_INFO_OUTCOME,
            seconds=SOCKET_TIMEOUT_SECONDS,
        )
        return None
    return {"sha": info.sha, "tags": list(info.tags or [])}


def _field_provenance(hub_id: str, revision: str | None) -> Callable[[str], str]:
    """The provenance of a field of the card of the base model *hub_id* at
    *revision* (its commit hash, ``None`` when the Hub stated none): the
    Hub, the base model's card named in the field, the revision read (as
    ``model_info sha``, the field it is stated in), evidence ``declared``
    (its own statement of its datasets, never measured)."""

    def provenance(field: str) -> str:
        source = provenance_segment(
            provenance_source(_SOURCE), "Field", f"base model {hub_id} {field}"
        )
        if revision is not None:
            source = provenance_segment(source, "Value", f"model_info sha {revision}")
        return f"{source} | {evidence_segment(DECLARED)}"

    return provenance


def _read_base(hub: HubFiles, base: _HubBase) -> _BaseRead | None:
    """What the card of *base* states of its datasets; ``None`` when its
    ``model_info()`` fails or its card is there but was not read (each
    said). A card the repository lacks is a model that states none, but
    for its ``dataset:`` tags. Cap warnings name the base model's page."""
    info = _base_info(base)
    if info is None:
        return None
    sha = info.get("sha")
    revision = sha if isinstance(sha, str) and sha else None
    card = read_base_card(hub, base.hub_id, revision)
    if card is None:
        return None
    tags = info.get("tags")
    datasets, provenance = card_dataset_references(
        card,
        [t for t in tags if isinstance(t, str)] if isinstance(tags, list) else [],
        repo_page_url(base.hub_id),
        _field_provenance(base.hub_id, commit_hash(revision)),
    )
    return _BaseRead(datasets, provenance)


def _look_up_datasets(
    datasets: list[DatasetReference], own: set[str], where: str, hub: HubFiles
) -> None:
    """Fill each of *datasets* the scanned model does not list itself (its
    names in *own*) from its Hub repository; *where* names the base model
    in a cap warning."""
    add_hub_dataset_metadata(
        [ref for ref in datasets if dataset_key(ref.metadata.name) not in own],
        where,
        hub,
    )


def _hub_bases(
    references: Iterable[BaseModelReference], where: str
) -> list[tuple[str, _HubBase]]:
    """Each base model known by a Hub id, once (its
    :func:`~pitloom.core.base_model.base_model_key` and Hub id, the first
    spelling; guessed only when every spelling is a guess), the first
    :data:`MAX_HUB_BASE_LOOKUPS` of them, with one ``WARNING:`` naming
    *where* (the model) when more are stated."""
    found: dict[str, _HubBase] = {}
    for reference in references:
        hub_id = hub_model_id(reference)
        if hub_id is None or reference.datasets is not None:
            continue
        key = base_model_key(hub_id)
        guessed = _is_guess(reference, hub_id)
        held = found.get(key)
        found[key] = (
            _HubBase(hub_id, guessed)
            if held is None
            else held._replace(guessed=held.guessed and guessed)
        )
    kept = list(found.items())
    if len(kept) > MAX_HUB_BASE_LOOKUPS:
        skipped = len(kept) - MAX_HUB_BASE_LOOKUPS
        outcome = f"the first {MAX_HUB_BASE_LOOKUPS} looked up, {skipped} not"
        warn_over_cap(log, _LOOKUP_CAP, where, outcome)
    return kept[:MAX_HUB_BASE_LOOKUPS]


def _key_of(reference: BaseModelReference) -> str | None:
    """The base model key of *reference*'s Hub id; ``None`` without one."""
    hub_id = hub_model_id(reference)
    return None if hub_id is None else base_model_key(hub_id)


def _set_datasets(
    references: list[BaseModelReference], key: str, found: _BaseRead
) -> list[BaseModelReference]:
    """Give each of *references* that names the base model *key* and holds
    no datasets a copy of *found*; return those set."""
    changed = []
    for target in references:
        if target.datasets is None and _key_of(target) == key:
            target.datasets = copy.deepcopy(found.datasets)
            if found.provenance is not None:
                target.provenance["datasets"] = found.provenance
            changed.append(target)
    return changed


def add_base_model_datasets(
    references: list[BaseModelReference] | None,
    where: str,
    hub: HubFiles,
    *,
    own_datasets: Iterable[DatasetReference] = (),
    cache: BaseCardCache | None = None,
) -> list[BaseModelReference]:
    """Set :attr:`~pitloom.core.base_model.BaseModelReference.datasets` (and
    ``provenance["datasets"]``) of each of *references* known by a Hub id,
    from its card: every reference naming one base model gets its datasets
    (a copy), unless it holds some already. *where* names the model in the
    cap warning; *own_datasets* are the scanned model's own (a dataset of
    one is not looked up again). *cache* holds the bases read so far in the
    run, so a base two models name is asked for once (a failed read too; a
    dataset of one of them listed by the first model alone is then looked up
    only if that model did not list it). Return the references set, in
    order. With the Hub refused, nothing is asked. A cap warning of one
    base's datasets names that base's page, so two bases over a cap are two
    distinct lines."""
    if not hub.asks_hub or not references:
        return []
    cache = {} if cache is None else cache
    own = {dataset_key(ref.metadata.name) for ref in own_datasets}
    changed: list[BaseModelReference] = []
    for key, base in _hub_bases(references, where):
        if key not in cache:
            read = _read_base(hub, base)
            if read is not None:
                _look_up_datasets(read.datasets, own, repo_page_url(base.hub_id), hub)
            cache[key] = read
        found = cache[key]
        if found is not None:
            changed += _set_datasets(references, key, found)
    return changed
