# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The models of one document built in two batches, so that a model of a
format Pitloom recognises but does not read moves no other element's id.

Ids are minted from per-document counters (``Relationship-N``,
``Annotation-N``, ``AIPackage-<name>-N``), in build order. A model of a
format Pitloom reads is built where it always was
(:func:`~pitloom.assemble.spdx3.ai.add_ai_models`, every phase of it: its
lineage, datasets and findings); the models recognised, not read
(:data:`~pitloom.extract.ai_model.sidecar_only.SIDECAR_ONLY_FORMATS`, a
model directory of :data:`~pitloom.extract.ai_model.directory_formats.
DIRECTORY_FORMATS`) after every other element of the document, as the
archive's acquisition record is, so each of theirs takes the next number of
its series and every element the read models and the rest of the document
had keeps its id. Each batch has its own lineage: a base model a model of
the other batch states is not linked to that model's package.

See also: :mod:`pitloom.assemble.spdx3.document` (where each batch is built).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Final

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.enrich.base import EnrichmentResult
from pitloom.extract.ai_model.directory_formats import DIRECTORY_FORMATS
from pitloom.extract.ai_model.sidecar_only import SIDECAR_ONLY_FORMATS

__all__ = ["RECOGNISED_ONLY_FORMATS", "AddModels", "ModelBatches", "is_recognised_only"]

#: The formats Pitloom recognises but does not read: built last.
RECOGNISED_ONLY_FORMATS: Final = SIDECAR_ONLY_FORMATS | DIRECTORY_FORMATS

#: :func:`~pitloom.assemble.spdx3.ai.add_ai_models` with every argument but
#: the models, their registry hits and their enrichment results bound.
AddModels = Callable[
    [list[AiModelMetadata], list[str | None], list[list[EnrichmentResult]] | None],
    list[str],
]


def is_recognised_only(ai_model: AiModelMetadata) -> bool:
    """Whether *ai_model* is of a format Pitloom recognises but does not
    read."""
    return ai_model.format_info.model_format in RECOGNISED_ONLY_FORMATS


@dataclass
class ModelBatches:
    """One document's models (*models*, with their registry *hits* and
    *enrichment* results, same order), built by *add* in two batches.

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
            if is_recognised_only(model) == later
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

    def add_recognised(self) -> None:
        """Build the models recognised, not read: after every other element
        of the document."""
        self._build(later=True)

    def all_ids(self) -> list[str]:
        """Every model's ``spdxId``, in *models* order (both batches
        built)."""
        return [self.ids[index] for index in range(len(self.models))]
