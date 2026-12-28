# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences a local model card adds to a model: all of them where the
model states none or a placeholder (``unknown``); where the model file states
another, those it does not state, held beside its own for the conflict record,
with one ``WARNING:`` (``license-conflict/license-file``).

See also: :mod:`pitloom.enrich.readme` (the enricher),
:mod:`pitloom.extract.card_licence` (what a card states) and
:mod:`pitloom.extract._model_licence_conflict` (when two licences differ).
"""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import NamedTuple

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.beside_licences import BesideLicences
from pitloom.core.claim import (
    KIND_CARD,
    LICENSE_FIELD,
    SBOM_AUTHOR,
    SourceRef,
)
from pitloom.core.legacy_entry import record_claim
from pitloom.core.licence_claims import licence_claims
from pitloom.enrich._readme_claims import card_claim
from pitloom.enrich.base import EnrichedField
from pitloom.extract._license import stating_file
from pitloom.extract._license_ungraded import ungraded_card
from pitloom.extract._model_licence_conflict import (
    differing_licences,
    names_no_licence_value,
)
from pitloom.extract.card_licence import (
    CARD_LICENSE_LISTER,
    CARD_LICENSE_POINTER,
    CardLicences,
)
from pitloom.logging_config import once_path
from pitloom.messages import emit
from pitloom.messages.licence_conflicts import FILE_DIFFERS_LINE, LICENSE_FILE_CONFLICT

__all__ = ["CardLicenceText", "add_card_licences", "keeps_own_licence"]

log = logging.getLogger(__name__)


class CardLicenceText(NamedTuple):
    """The licences *texts* of the card *name*, at *path* as given, with the
    values *left_out* of its list."""

    texts: tuple[str, ...]
    left_out: str | None
    name: str
    path: str


def keeps_own_licence(model: AiModelMetadata) -> bool:
    """Whether no card is asked for the licence of *model*: a library caller
    gave it (a licence with no claim of a source is the caller's)."""
    if not model.license:
        return False
    claims = licence_claims(model.provenance.get(LICENSE_FIELD, ""), LICENSE_FIELD)
    return any(one.asserter == SBOM_AUTHOR for one in claims)


def add_card_licences(
    model: AiModelMetadata, card: CardLicenceText
) -> list[EnrichedField]:
    """Add the licences of *card* to *model*; return those added. None when
    each agrees with one the model states, or both state a placeholder."""
    named = not all(names_no_licence_value(one) for one in card.texts)
    if not card.texts or (model.license and not named):
        return []
    claim = card_claim(card.name, CARD_LICENSE_POINTER, LICENSE_FIELD)
    if card.left_out:
        claim = replace(claim, note=f"names no licence, left out: {card.left_out}")
    if not model.license or names_no_licence_value(model.license):
        stated = CardLicences(card.texts)
        model.license, model.further_licenses = stated.texts[0], stated.further
        record_claim(model.provenance, claim)
        return [EnrichedField.of(claim.field, claim, text) for text in card.texts]
    further = model.further_licenses.texts if model.further_licenses else ()
    own = (model.license, *further)
    differing = differing_licences(own, card.texts)
    if not differing:
        return []
    model.beside_licences = BesideLicences(
        card.texts, differing, claim, CARD_LICENSE_LISTER
    )
    source = stating_file(model.provenance[LICENSE_FIELD])
    values = ", ".join(own), ", ".join(differing)
    emit(
        log,
        LICENSE_FILE_CONFLICT,
        logging.WARNING,
        line=FILE_DIFFERS_LINE,
        once="|".join(("model-card-licence", once_path(card.path), source, *values)),
        file=card.path,
        field=LICENSE_FIELD,
        source=source,
        license=values[0],
        file_license=values[1],
    )
    shown = SourceRef(label=card.name, kind=KIND_CARD)
    model.source_outcome += ungraded_card((*own, *differing), shown, card.path)
    return [EnrichedField.of(claim.field, claim, text) for text in differing]
