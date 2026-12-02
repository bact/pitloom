# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Enrichment of a model's base models with the datasets each base model's
own Hugging Face card states
(:attr:`pitloom.core.base_model.BaseModelReference.datasets`).

Runs after the card enricher, so the base models a local card adds are
there, for every route that enriches (a local model, a project's models,
the build hook, a Hub model): the one source of the fact. Only with
enrichment on and not offline
(:func:`~pitloom.enrich.run_enrichers`); the Hub is asked once per base
model per run (:mod:`pitloom.extract.remote.huggingface_base`).

See also: :mod:`pitloom.assemble.spdx3._ai_lineage_datasets` (the SBOM's
relationships from the base model's package to those datasets).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model import ENRICHED_DATASETS_PREFIX, hub_model_id
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.core.internal_error import reraise_internal
from pitloom.core.optional_libraries import HUB, import_failed, not_installed
from pitloom.enrich.base import EnrichedField, EnrichmentResult
from pitloom.messages import emit
from pitloom.messages.models import LIBRARY_MISSING, LIBRARY_MISSING_WARNING_LINE

if TYPE_CHECKING:
    from pitloom.extract.remote.huggingface_base import BaseCardCache

log = logging.getLogger(__name__)

__all__ = ["BaseModelDatasetsEnricher"]


# pylint: disable-next=too-few-public-methods
class BaseModelDatasetsEnricher:
    """Reads the datasets of each base model of a model known by a Hub id
    from its Hub card, once per base model for the life of the instance (a
    run). Gap-filling only: a reference that holds datasets already is not
    asked again. *policy* is what the downloads may do (default: the
    default cap, online)."""

    name: ClassVar[str] = "base-model-datasets"

    def __init__(self, policy: RemoteFetchPolicy | None = None) -> None:
        self._policy = policy or RemoteFetchPolicy()
        self._cache: BaseCardCache = {}
        self._said_missing = False

    def _hub_is_usable(self) -> bool:
        """Whether the Hub client imports; ``False`` with one ``WARNING:``
        (``library-missing``) when it is not installed.

        Raises:
            pitloom.messages.CodedImportError: It is installed but fails to
                import (``library-unusable``).
        """
        try:
            __import__(HUB.module)
        # pylint: disable-next=broad-exception-caught
        except Exception as exc:  # a broken install raises more than ImportError
            reraise_internal(exc)
            if not not_installed(HUB, exc):
                raise import_failed(HUB, exc) from exc
            if not self._said_missing:
                self._said_missing = True
                emit(
                    log,
                    LIBRARY_MISSING,
                    logging.WARNING,
                    line=LIBRARY_MISSING_WARNING_LINE,
                    module=HUB.module,
                    requirement=HUB.spec,
                )
            return False
        return True

    def enrich(
        self, model: AiModelMetadata, *, model_dir: Path | None
    ) -> EnrichmentResult:
        """Set the datasets of each base model of *model* its Hub card
        states; one field per base model that stated some."""
        _ = model_dir  # the Hub, not a folder
        asked = [
            reference
            for reference in model.base_models or []
            if reference.datasets is None and hub_model_id(reference) is not None
        ]
        if not asked or not self._hub_is_usable():
            return EnrichmentResult(source_name=self.name)
        # Imported here: pitloom.extract.dataset.card imports this package,
        # and the Hub readers import that one.
        # pylint: disable-next=import-outside-toplevel
        from pitloom.extract.remote import hub_files

        # pylint: disable-next=import-outside-toplevel
        from pitloom.extract.remote.huggingface_base import add_base_model_datasets

        # pylint: enable=import-outside-toplevel
        where = model.format_info.shown_path or model.url or model.resolve_name()[0]
        with hub_files(self._policy) as hub:
            changed = add_base_model_datasets(
                model.base_models,
                where,
                hub,
                own_datasets=model.datasets,
                cache=self._cache,
            )
        return EnrichmentResult(
            source_name=self.name,
            fields=[
                EnrichedField(
                    field=f"{ENRICHED_DATASETS_PREFIX}{reference.model_id}",
                    before=None,
                    after=", ".join(ref.metadata.name for ref in reference.datasets),
                    role="declared",  # the base model's own card
                    source=reference.provenance.get("datasets", ""),
                )
                for reference in changed
                if reference.datasets
            ],
        )
