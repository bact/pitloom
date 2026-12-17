# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Enrichment: fill AI-model metadata gaps from sources beyond the model
file itself.

Distinct from the AI-agent ``sbom-enrich`` Skill (``skills/sbom-enrich/``),
which has an agent read prose and contribute a fragment -- this
subpackage is deterministic, non-agent, in-process code, dispatched
automatically as part of SBOM generation. See
``working-docs/design/sbom-enrichment.md``.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import TypeVar

from pitloom.core.ai_metadata import AiModelFormatInfo, AiModelMetadata
from pitloom.core.config import PitloomConfig
from pitloom.core.enrich_config import EnrichConfig
from pitloom.core.internal_error import InternalError
from pitloom.core.project import project_relative_or_fallback
from pitloom.enrich.base import Enricher, EnrichmentResult
from pitloom.enrich.provenance_kit import KitRunner, ProvenanceKitEnricher
from pitloom.enrich.readme import ReadmeEnricher


def kit_runner(config: EnrichConfig) -> KitRunner | None:
    """The command's Model Provenance Kit runner when *config* asks for a
    scan (``--provenance-scan``), else ``None``: the one mechanism every
    route that can scan uses, made once per command before any model is
    read or any build runs, so a kit that is not there stops the command
    before any work, once. A route where the scan has no effect makes none.

    Raises:
        pitloom.messages.CodedFileNotFoundError: No kit is on ``PATH``
            (``provenance-kit-missing``), or the command *config* names is
            not there (``input-not-found``).
        pitloom.messages.CodedValueError: The kit's executable is a file
            not run (``provenance-scan-unusable/kit-command``).
        pitloom.messages.CodedRuntimeError: The system would not start the
            kit's executable (``provenance-scan-unusable/start``).
    """
    if config.provenance_scan is None:
        return None
    return KitRunner.create(config.provenance_scan, offline=config.offline)


#: A config that can ask for a scan: a run's settings, or their enrichment.
_ScanConfig = TypeVar("_ScanConfig", EnrichConfig, PitloomConfig)


def without_scan(config: _ScanConfig) -> _ScanConfig:
    """*config* with no scan asked for: what a route where the scan has no
    effect (a wheel, an sdist archive) passes to :func:`run_enrichers` or
    :func:`run_enrichers_for_models`, which take a scan request with no
    runner for a caller that forgot to make one, and what a route reading
    untrusted remote content (a Git URL's checkout) passes to the local
    generator it delegates to, so no kit is looked for or run there,
    whatever a library caller's own config asks."""
    return dataclasses.replace(config, provenance_scan=None)


def _sources(
    config: EnrichConfig, runner: KitRunner | None
) -> list[tuple[bool, Enricher]]:
    """Every source of *config* with whether it is enabled, in a fixed
    order: the card first, so the base model it states is there when the
    kit's findings are compared with it.

    Raises:
        pitloom.core.internal_error.InternalError: *config* asks for a
            scan and *runner* is ``None``: the caller forgot
            :func:`kit_runner` (a route where the scan has no effect passes
            :func:`without_scan`), and no scan would run, silently.
    """
    if config.provenance_scan is not None and runner is None:
        raise InternalError(
            "a provenance scan is asked for and no kit runner was given: "
            "make one with kit_runner(), or pass without_scan(config) where "
            "the scan has no effect"
        )
    sources: list[tuple[bool, Enricher]] = [(config.local, ReadmeEnricher())]
    if runner is not None:
        sources.append((True, ProvenanceKitEnricher(runner)))
    return sources


def run_enrichers(
    model: AiModelMetadata,
    config: EnrichConfig,
    model_dir: Path,
    *,
    runner: KitRunner | None = None,
) -> list[EnrichmentResult]:
    """Run every enabled enricher, in a fixed order, against *model*.

    Each enricher mutates *model* in place; this returns one
    :class:`~pitloom.enrich.base.EnrichmentResult` per *enabled* source
    (empty ``fields`` when that source found nothing to add). Each source
    says its own read problems (a card it cannot read or parse is one
    ``WARNING:`` and adds nothing), so an exception that escapes one is a
    bug and fails the run; the one exception is a Model Provenance Kit the
    system would not start (``provenance-scan-unusable/start``), which
    stops the command.

    *runner* (:func:`kit_runner`, made before the model was read) runs the
    kit on *model_dir*, whatever ``config.local`` says; ``None`` runs it
    not.

    Raises:
        pitloom.core.internal_error.InternalError: *config* asks for a
            scan and *runner* is ``None``.
    """
    return [
        enricher.enrich(model, model_dir=model_dir)
        for enabled, enricher in _sources(config, runner)
        if enabled
    ]


def run_model_enrichers(
    model: AiModelMetadata,
    config: EnrichConfig,
    folder: Path | None,
    runner: KitRunner | None,
) -> list[EnrichmentResult]:
    """:func:`run_enrichers` for one model read on its own, whose card lies
    in *folder*; with no folder (a Git URL's clone root, whose parent is no
    part of the repository) nothing is enriched."""
    if folder is None:
        return []
    return run_enrichers(model, config, folder, runner=runner)


def _resolve_model_search_dir(
    project_dir: Path, format_info: AiModelFormatInfo
) -> Path:
    """Resolve the directory to search for one model's enrichment sources.

    ``format_info.physical_path`` is project-root-relative for a scanned
    model. Joining an absolute one onto *project_dir* would silently
    discard *project_dir* (`pathlib`'s join semantics), so, defensively for
    a hand-built ``AiModelFormatInfo``, fall back to ``file_path_relative``
    (the file's wheel-distribution path, project_dir-relative) in that case.
    """
    physical_path = project_relative_or_fallback(
        format_info.physical_path or "", format_info.file_path_relative or ""
    )
    return project_dir / Path(physical_path).parent


def run_enrichers_for_models(
    ai_models: list[AiModelMetadata],
    config: EnrichConfig,
    project_dir: Path,
    *,
    runner: KitRunner | None = None,
) -> list[list[EnrichmentResult]]:
    """Run :func:`run_enrichers` once per model in *ai_models*.

    Each model's own directory (no ancestor walk-up, as for a single model)
    is resolved from ``format_info.physical_path`` relative to *project_dir*
    (:func:`_resolve_model_search_dir` for the exception). Returns one
    ``list[EnrichmentResult]`` per model, in the order of *ai_models*. The
    project-level callers (``generate_project_sbom()``, the Hatchling build
    hook) share it. *runner* as :func:`run_enrichers` takes it: one runner
    for every model, so a folder two models share is scanned once.
    """
    return [
        run_enrichers(
            ai_model,
            config,
            _resolve_model_search_dir(project_dir, ai_model.format_info),
            runner=runner,
        )
        for ai_model in ai_models
    ]


__all__ = [
    "kit_runner",
    "run_enrichers",
    "run_enrichers_for_models",
    "run_model_enrichers",
    "without_scan",
]
