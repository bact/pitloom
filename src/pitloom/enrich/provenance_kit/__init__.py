# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Cisco's Model Provenance Kit as an enrichment source: behind the
explicit opt-in ``--provenance-scan`` (the ``provenance_scan`` argument;
no ``[tool.pitloom]`` key), Pitloom runs the kit as a bounded subprocess
on a local model folder (:class:`KitRunner`) and writes what it found as
claims (:class:`ProvenanceKitEnricher`).

The kit is third-party and optional: Pitloom does not depend on it and
does not install it. Asked for and not there, the command fails.

See also: :mod:`pitloom.core.kit_report` (what a run reported),
:mod:`pitloom.enrich.provenance_kit._runner` (running the kit),
:mod:`pitloom.enrich.provenance_kit._report` (the reader) and
:mod:`pitloom.enrich.provenance_kit._enricher` (the claims).
"""

from __future__ import annotations

from pitloom.enrich.provenance_kit._enricher import (
    BASE_FIELD,
    MATCH_FIELD,
    ProvenanceKitEnricher,
)
from pitloom.enrich.provenance_kit._runner import KitRunner

__all__ = ["BASE_FIELD", "MATCH_FIELD", "KitRunner", "ProvenanceKitEnricher"]
