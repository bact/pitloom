# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Configuration dataclass for AI-model metadata enrichment."""

from __future__ import annotations

from dataclasses import dataclass

from pitloom.core.bool_arguments import check_bool_fields
from pitloom.core.provenance_scan_options import ProvenanceScanOptions


@dataclass(frozen=True)
class EnrichConfig:
    """Configuration settings for ``[tool.pitloom] enrich``.

    Attributes:
        local: Whether to run local, no-network enrichment (README/model-card
            YAML frontmatter). Off by default -- enrichment is still
            immature (single source, frontmatter-only); opt in explicitly
            until more sources land.
        provenance_scan: Run the Model Provenance Kit on each local AI model
            folder (``--provenance-scan``), whatever *local* says; ``None``
            runs it not. Never from ``[tool.pitloom]``
            (:mod:`pitloom.core.provenance_scan_options`).
        offline: The run's resolved offline mode (``--offline``, else the
            config's ``offline``): a scan then tells the kit to fetch
            nothing. A compare runs from the local Hugging Face cache only,
            offline too; an ``HF_ENDPOINT`` Pitloom refuses blocks it.

    New sources (``openssf_scorecard``, ``huggingface``, ``pypi``, ...) each
    get their own field here when they're actually built -- not
    pre-declared ahead of the enricher that would use them.
    """

    local: bool = False
    provenance_scan: ProvenanceScanOptions | None = None
    offline: bool = False

    def __post_init__(self) -> None:
        """Refuse a ``bool`` field given another type.

        Raises:
            pitloom.messages.CodedTypeError: ``option-invalid``.
        """
        check_bool_fields(self)
