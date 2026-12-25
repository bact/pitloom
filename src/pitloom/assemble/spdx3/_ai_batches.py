# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The models of one document built in two batches, so that a model of a
format Pitloom has no reader for moves no other element's id.

Ids are minted from per-document counters (``Relationship-N``,
``Annotation-<kind>-N``, ``AIPackage-<name>-N``), in build order. A model of a
format Pitloom reads is built first
(:func:`~pitloom.assemble.spdx3.ai.add_ai_models`, every phase of it); the
models of a format with no reader
(:data:`~pitloom.extract.ai_model.format_roles.LATE_BATCH_FORMATS`: a file
or a model directory) after every other element of the document, as the
archive's acquisition record is, so each of theirs takes the next number of
its series and every other element keeps its id. Each batch has its own
lineage: a base model a model of the other batch states is not linked to
that model's package.

See also: :mod:`pitloom.assemble.spdx3.document` (where each batch is built).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from pitloom.assemble.spdx3._ai_package import mint_model_id
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.enrich.base import EnrichmentResult
from pitloom.extract.ai_model.format_roles import built_late

__all__ = ["AddModels", "ModelBatches", "is_unread", "settled_model_ids"]

#: :func:`~pitloom.assemble.spdx3.ai.add_ai_models` with every argument but
#: the models, their registry hits and their enrichment results bound.
AddModels = Callable[
    [list[AiModelMetadata], list[str | None], list[list[EnrichmentResult]] | None],
    list[str],
]


def is_unread(ai_model: AiModelMetadata) -> bool:
    """Whether *ai_model* is of a format Pitloom has no reader for, so
    built in the later batch
    (:func:`~pitloom.extract.ai_model.format_roles.built_late`)."""
    return built_late(ai_model.format_info.model_format)


def settled_model_ids(
    models: Sequence[AiModelMetadata],
    hits: Sequence[str | None],
    doc_name: str,
    doc_uuid: str,
) -> list[str | None]:
    """The ``spdxId`` of each of *models*, its registry hit of *hits* or a
    minted one, the later batch's last: before the first batch, so that no
    base model it names takes the first id of a name a model of the later
    one has."""
    ids = list(hits)
    for index in sorted(range(len(models)), key=lambda at: is_unread(models[at])):
        ids[index] = ids[index] or mint_model_id(models[index], doc_name, doc_uuid)
    return ids


@dataclass
class ModelBatches:
    """One document's models (*models*, with their settled ids or registry
    *hits* and *enrichment* results, same order), built by *add* in two batches.

    Attributes:
        ids: Each built model's ``spdxId``, by its index in *models*.
    """

    models: Sequence[AiModelMetadata]
    hits: Sequence[str | None]
    enrichment: Sequence[list[EnrichmentResult]] | None
    add: AddModels
    ids: dict[int, str] = field(default_factory=dict)

    def _build(self, later: bool) -> None:
        indices = [
            index
            for index, model in enumerate(self.models)
            if is_unread(model) == later
        ]
        if not indices:
            return
        hits = [self.hits[i] if i < len(self.hits) else None for i in indices]
        enrichment = None
        if self.enrichment:
            enrichment = [
                self.enrichment[i] if i < len(self.enrichment) else [] for i in indices
            ]
        built = self.add([self.models[i] for i in indices], hits, enrichment)
        self.ids.update(zip(indices, built, strict=True))

    def add_read(self) -> None:
        """Build the models of a format Pitloom reads."""
        self._build(later=False)

    def add_unread(self) -> None:
        """Build the models of a format with no reader: after every other
        element of the document."""
        self._build(later=True)

    def all_ids(self) -> list[str]:
        """Every model's ``spdxId``, in *models* order (both batches
        built)."""
        return [self.ids[index] for index in range(len(self.models))]
