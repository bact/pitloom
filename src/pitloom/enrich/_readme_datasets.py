# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The datasets a local model card adds to a model.

See also: :mod:`pitloom.enrich.readme` (the enricher) and
:mod:`pitloom.core.hub_dataset_id` (reading a card's ``datasets``).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from pathlib import Path
from typing import Final

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import Claim
from pitloom.core.dataset_merge import dataset_model, merge_dataset_into
from pitloom.core.dataset_metadata import DatasetReference
from pitloom.core.dataset_names import CARD_DATASETS_CAP, dataset_key
from pitloom.core.dataset_roles import (
    CARD_DATASET_ROLE,
    implied_dataset_role,
    imply_dataset_roles,
)
from pitloom.core.hub_dataset_id import (
    CARD_DATASETS_FIELD,
    HUB_DATASET_ID_METHOD,
    CardDatasetSource,
    card_dataset_pointers,
    hub_card_datasets,
    hub_dataset_page,
)
from pitloom.core.legacy_entry import LegacyForm, legacy_claim_entry
from pitloom.core.model_keys import ENRICHED_DATASET_PREFIX
from pitloom.enrich._readme_claims import CARD_ENTRY, card_claim
from pitloom.enrich.base import EnrichedField
from pitloom.messages import emit
from pitloom.messages.model_fields import MODEL_FIELD_CONFLICT_CARD_DATASET_ROLE

__all__ = ["add_card_datasets"]

log = logging.getLogger(__name__)

#: How the name a dataset page's URL gives is written on its element.
_PAGE_ID_ENTRY: Final = LegacyForm(
    method=HUB_DATASET_ID_METHOD, field=CARD_DATASETS_FIELD
)


# pylint: disable-next=too-few-public-methods
class _DatasetClaims:
    """The claims of the fields of the datasets the card *card_name* lists
    under ``datasets`` (*texts*): :meth:`entry`, a
    :attr:`~pitloom.core.hub_dataset_id.CardDatasetSource.claims`, writes
    each as its element's entry of today's form; :attr:`of_name` keeps the
    first claim of each name."""

    def __init__(self, card_name: str, texts: Iterable[str | None]) -> None:
        self._card_name = card_name
        self._where = card_dataset_pointers(texts)
        self.of_name: dict[str, Claim] = {}

    def entry(self, field: str, text: str, page_id: bool) -> str:
        """The entry of *field* read from the list entry *text*; *page_id*:
        the value is the id a page URL names."""
        claim = card_claim(self._card_name, self._where[text], field, from_page=page_id)
        if field == "name":
            self.of_name.setdefault(hub_dataset_page(text) or text, claim)
        return legacy_claim_entry(claim, _PAGE_ID_ENTRY if page_id else CARD_ENTRY)


def add_card_datasets(
    model: AiModelMetadata,
    texts: list[str | None],
    card_path: Path,
    unapplied: str | None = None,
) -> tuple[list[EnrichedField], list[str]]:
    """Add the datasets the local card's ``datasets`` entries *texts* name
    (``None``: an entry that is no text, which keeps its place) to *model*,
    each as a new ``trainedOn`` reference (or the role the model's relation
    to its base models implies:
    :func:`~pitloom.core.dataset_roles.imply_dataset_roles`; *unapplied*:
    the card's relation recorded of no base model), or filling the unset
    location of the reference already naming it, whose role stays; return
    the new ones as added fields, and the names of those whose location it
    filled.

    Named as a Hub model card's are, so a dataset page and its id are one
    dataset on every route, but a bare id is not located: a local card's
    name may be any dataset's
    (:class:`~pitloom.core.hub_dataset_id.CardDatasetSource`)."""
    claims = _DatasetClaims(card_path.name, texts)
    card = CardDatasetSource(
        stated="", from_page="", locate_ids=False, claims=claims.entry
    )
    named = [text for text in texts if text is not None]
    existing = {dataset_key(ref.metadata.name): ref for ref in model.datasets}
    # A conflict is said of the model, by its file as its reader's are.
    said_of = dataset_model(model)
    changed: list[EnrichedField] = []
    filled: list[str] = []
    added: list[DatasetReference] = []
    kept: dict[int, DatasetReference] = {}
    for meta in hub_card_datasets(named, card, CARD_DATASETS_CAP, str(card_path)):
        reference = existing.get(dataset_key(meta.name))
        if reference is not None:
            # Filled in place only: an enrichment fragment would mint the
            # dataset a second id, which a fragment merge cannot unify.
            known = reference.metadata
            was = known.download_url
            merge_dataset_into(known, meta, set(), said_of)
            if known.download_url != was:
                filled.append(known.name)
            kept[id(reference)] = reference
            continue
        changed.append(
            EnrichedField.of(
                ENRICHED_DATASET_PREFIX + meta.name,
                claims.of_name[meta.name],
                meta.name,
            )
        )
        added.append(
            DatasetReference(relationship_type=CARD_DATASET_ROLE, metadata=meta)
        )
    imply_dataset_roles(model, added, unapplied=unapplied)
    _say_kept_roles(model, kept.values(), card_path, unapplied)
    model.datasets += added
    return changed, filled


def _say_kept_roles(
    model: AiModelMetadata,
    kept: Iterable[DatasetReference],
    card_path: Path,
    unapplied: str | None,
) -> None:
    """Say (``INFO:``, once per dataset) each of *kept*, the datasets the
    model file names that the card at *card_path* lists, whose role stands
    where the model's relation (or the card's *unapplied* one) implies
    another for the card's datasets."""
    implied = implied_dataset_role(model, unapplied=unapplied)
    if implied is None:
        return
    for reference in kept:
        if reference.relationship_type != implied[0]:
            emit(
                log,
                MODEL_FIELD_CONFLICT_CARD_DATASET_ROLE,
                logging.INFO,
                file=str(card_path),
                dataset=reference.metadata.name,
                kept=reference.relationship_type,
            )
