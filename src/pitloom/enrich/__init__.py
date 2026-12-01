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
from collections.abc import Sequence
from pathlib import Path
from typing import TypeVar

from pitloom.core.ai_metadata import AiModelFormatInfo, AiModelMetadata
from pitloom.core.config import PitloomConfig
from pitloom.core.enrich_config import EnrichConfig
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.core.internal_error import InternalError
from pitloom.core.project import project_relative_or_fallback
from pitloom.core.provenance_finding import KitReport
from pitloom.enrich.base import Enricher, EnrichmentResult
from pitloom.enrich.base_datasets import BaseModelDatasetsEnricher
from pitloom.enrich.provenance_kit import (
    KitRunner,
    ProvenanceKitEnricher,
    load_reports,
)
from pitloom.enrich.readme import ReadmeEnricher


def kit_runner(config: EnrichConfig) -> KitRunner | None:
    """The command's Model Provenance Kit runner when *config* asks for a
    scan (``--provenance-scan``), else ``None``: the one mechanism every
    route that can scan uses, made once per command before any model is
    read or any build runs (beside the report files' read), so a kit that
    is not there stops the run before any work, once. A route where the
    scan has no effect makes none.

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
    effect (a Hugging Face model, an sdist archive) passes to
    :func:`run_enrichers` or :func:`run_enrichers_for_models`, which take a
    scan request with no runner for a caller that forgot to make one, and
    what a route reading untrusted remote content (a Git URL's checkout)
    passes to the local generator it delegates to, so no kit is looked for
    or run there."""
    return dataclasses.replace(config, provenance_scan=None)


def _kit_enricher(
    config: EnrichConfig,
    reports: Sequence[KitReport] | None,
    base_dir: Path | None,
    runner: KitRunner | None,
) -> ProvenanceKitEnricher | None:
    """The run's Model Provenance Kit enricher: of *reports* when the caller
    read them already, else of the reports *config* names (read here, a
    relative one against *base_dir*), and running the kit with *runner*
    (:func:`kit_runner`, which the caller made before the read: *config*'s
    ``provenance_scan`` is not read here); ``None`` when neither.

    Raises:
        pitloom.messages.CodedFileNotFoundError: A report is not there
            (``input-not-found``).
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
    if reports is None:
        if not config.provenance_reports and runner is None:
            return None
        reports = load_reports(config.provenance_reports, base_dir)
    return ProvenanceKitEnricher(reports, runner)


def _base_datasets(
    config: EnrichConfig, policy: RemoteFetchPolicy | None
) -> BaseModelDatasetsEnricher | None:
    """The run's enricher of the datasets of each base model's own Hub card:
    only with enrichment on and not offline (by *config* or by *policy*,
    what its downloads may do); one for the whole run, so a base model is
    asked for once."""
    if not config.local or config.offline or (policy is not None and policy.offline):
        return None
    return BaseModelDatasetsEnricher(policy)


def _run(
    model: AiModelMetadata,
    config: EnrichConfig,
    model_dir: Path | None,
    kit: ProvenanceKitEnricher | None,
    base_datasets: BaseModelDatasetsEnricher | None = None,
) -> list[EnrichmentResult]:
    """Every enabled source of *config* against *model*, in a fixed order:
    the card first, so the base models it states are there when their
    datasets are read and the kit's findings are compared with them."""
    sources: list[tuple[bool, Enricher]] = [(config.local, ReadmeEnricher())]
    if base_datasets is not None:
        sources.append((True, base_datasets))
    if kit is not None:
        sources.append((True, kit))
    return [
        enricher.enrich(model, model_dir=model_dir)
        for enabled, enricher in sources
        if enabled
    ]


def run_enrichers(
    model: AiModelMetadata,
    config: EnrichConfig,
    model_dir: Path | None,
    *,
    reports: Sequence[KitReport] | None = None,
    runner: KitRunner | None = None,
    policy: RemoteFetchPolicy | None = None,
) -> list[EnrichmentResult]:
    """Run every enabled enricher, in a fixed order, against *model*.

    Each enricher mutates *model* in place; this returns one
    :class:`~pitloom.enrich.base.EnrichmentResult` per *enabled* source
    (empty ``fields`` when that source found nothing to add). Each source
    says its own read problems (a card it cannot read or parse is one
    ``WARNING:`` and adds nothing), so an exception that escapes one is a
    bug and fails the run; the one exception is the kit's executable the
    system would not start (``provenance-scan-unusable/start``), which
    stops it. *model_dir* is the folder of the model's file
    (``None``: a Hugging Face model, which has none). The Model Provenance
    Kit reports are *reports* when the caller read them already (before the
    model, to fail fast), else those *config* names; a report that binds to
    no model is said once here. The kit runs with *runner*, the caller's
    :func:`kit_runner` (made before the model was read); ``None`` runs it
    not, and is refused (``InternalError``) when *config* asks for a scan:
    a route where it has no effect passes :func:`without_scan`. With
    enrichment on and not offline, the
    datasets each Hub base model's own card states are read too, under
    *policy*: the run's own fetch policy, which every caller that has one
    passes (its cap, ``check_url`` and offline); ``None`` is the default
    cap, online, no ``check_url``.
    """
    kit = _kit_enricher(config, reports, None, runner)
    results = _run(model, config, model_dir, kit, _base_datasets(config, policy))
    if kit is not None:
        kit.finish()
    return results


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
    reports: Sequence[KitReport] | None = None,
    runner: KitRunner | None = None,
    policy: RemoteFetchPolicy | None = None,
) -> list[list[EnrichmentResult]]:
    """Run :func:`run_enrichers`'s sources once per model in *ai_models*.

    Each model's own directory (no ancestor walk-up, as for a single model)
    is resolved from ``format_info.physical_path`` relative to *project_dir*
    (:func:`_resolve_model_search_dir` for the exception). Returns one
    ``list[EnrichmentResult]`` per model, in the order of *ai_models*. The
    project-level callers (``generate_project_sbom()``, the Hatchling build
    hook, ``embed-wheel --project-dir``) share it. The Model Provenance Kit
    reports are read once (*reports*, else those *config* names, a relative
    one against *project_dir*) and shared by every model; one that binds to
    none is said once, after the last. The kit runs with *runner*, as
    :func:`run_enrichers` takes it. A base model two models name is asked
    of the Hub once (:func:`run_enrichers`, *policy*).
    """
    kit = _kit_enricher(config, reports, project_dir, runner)
    base_datasets = _base_datasets(config, policy)
    results = [
        _run(
            ai_model,
            config,
            _resolve_model_search_dir(project_dir, ai_model.format_info),
            kit,
            base_datasets,
        )
        for ai_model in ai_models
    ]
    if kit is not None:
        kit.finish()
    return results


__all__ = [
    "kit_runner",
    "run_enrichers",
    "run_enrichers_for_models",
    "without_scan",
]
