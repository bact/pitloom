# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Shared types every enrichment source implements.

An :class:`Enricher` mutates an :class:`~pitloom.core.ai_metadata.AiModelMetadata`
in place, as every extractor does, and
returns an :class:`EnrichmentResult` describing exactly what it changed.
That return value, not a post-hoc diff of the whole object, is what the
assemble layer uses to build a per-enrichment ``CreationInfo`` (N3) and
the ``enrichment`` Annotation (E1/E2); see
``working-docs/implementation/provenance/annotation-provenance.md``.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Protocol

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import Claim


@dataclass(frozen=True)
class EnrichedField:
    """One value an enrichment run added.

    Attributes:
        field: The key of the value in the enrichment record: the provenance
            key of the field it is of (``"license"``, ``"base_model"``: a
            field of several values has one entry each), or, for a new
            dataset, :data:`~pitloom.core.model_keys.ENRICHED_DATASET_PREFIX`
            and its name (``"dataset.squad"``), by which the assemble layer
            finds the element the run created (N3).
        claim: The claim of the value: the one the element's own entry
            states, with the value as its ``value`` (``""``: the source
            states there is none).
    """

    field: str
    claim: Claim

    @classmethod
    def of(cls, field: str, claim: Claim, value: str) -> EnrichedField:
        """*value*, added under the key *field*, by *claim*."""
        return cls(field, dataclasses.replace(claim, value=value))


@dataclass(frozen=True)
class EnrichmentResult:
    """What one enricher did on one run.

    Attributes:
        source_name: Short, stable identity for this source
            (``"readme"``, ``"openssf_scorecard"``, ...) -- becomes part
            of the ``Tool`` name in N3's enrichment ``CreationInfo``.
        fields: Every value this run added. Empty means a genuine no-op
            (e.g. no README found, or every candidate field was already
            populated) -- callers should not emit a ``CreationInfo`` or
            Annotation for an empty result.
        filled_datasets: The names of datasets the model already had whose
            unset fields this run filled in place: a run's SBOM records
            them, an enrichment fragment cannot.
        held_bases: How many base models the model stated before this run
            added its own after them (each at a later index of
            ``base_models``, a spelling of one held too): an enrichment
            fragment draws the base models only the run's name, and says
            what they call for. ``None``: the run added none to the list.
        related_held: The relation this run stated of each base model the
            model stated before it, by its index (a card states its
            ``base_model_relation`` of one it names as the model does, or,
            naming none, of the model file's): an enrichment fragment
            restates the relationship with it.
    """

    source_name: str
    fields: list[EnrichedField] = dataclasses.field(default_factory=list)
    filled_datasets: list[str] = dataclasses.field(default_factory=list)
    held_bases: int | None = None
    related_held: dict[int, str] = dataclasses.field(default_factory=dict)


# pylint: disable-next=too-few-public-methods
class Enricher(Protocol):
    """A single enrichment data source.

    Implement this and add one line to :func:`~pitloom.enrich.run_enrichers`'s
    fixed dispatch order and one :class:`~pitloom.core.enrich_config.EnrichConfig`
    key -- no other framework change needed to add a new source.
    """

    name: ClassVar[str]

    def enrich(self, model: AiModelMetadata, *, model_dir: Path) -> EnrichmentResult:
        """Mutate *model* in place with whatever this source can add, and
        report exactly what changed. Must never raise for a missing/absent
        source (no README, no network, etc.) -- return an empty result
        instead; :func:`~pitloom.enrich.run_enrichers` treats an actual
        exception as this source failing, not as "nothing to add"."""
        raise NotImplementedError


__all__ = ["EnrichedField", "EnrichmentResult", "Enricher"]
