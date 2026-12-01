# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Model Provenance Kit enricher: binds each report to the models it is
about and records what it states of them.

For each model a report binds to (:func:`~._binding.bind_report`), the
:class:`~pitloom.core.provenance_finding.KitFinding` is kept in full
(:func:`~pitloom.core.provenance_finding.attach_finding`), and:

- the ``model_info`` of a ``scan`` fills only fields still absent (the
  model file's own statement and the folder's config win): ``model_type``,
  the first ``architectures`` entry, the size hyperparameters,
  ``hidden_act`` and ``num_parameters`` (a count the kit states, never
  measured), each ``declared`` with the kit and the report as its source;
- a confirmed match's ``family_name`` is the model family when none is
  stated (never a candidate the weights do not confirm);
- ``config_inconsistent`` is one ``model-config-conflict`` ``WARNING:``;
- a confirmed match that is no declared base model, while some are
  declared, or a ``compare`` against a declared base model that is ``Not
  Matched``, is one ``base-model-conflict`` ``WARNING:``; a match that cannot
  be told from a declared base model, ``base-model-ambiguous``. The
  declared records stay as they are, and the exit status does not change;
- the candidates not confirmed are one ``INFO:`` count.

Reports are taken in the order of their SHA-256, so the order they are
given in never changes the SBOM. A report that binds to no model is one
``provenance-report-no-effect`` ``WARNING:`` (:meth:`ProvenanceKitEnricher.finish`).

See also: :mod:`pitloom.core.provenance_finding` (the record and the
lineage rule) and :mod:`pitloom.assemble.spdx3._ai_provenance_kit`.
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, ClassVar, Final

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.evidence import DECLARED, Fact, evidence_segment, record_fact
from pitloom.core.provenance import provenance_segment
from pitloom.core.provenance_finding import (
    KIT_NAME,
    KitCandidate,
    KitFinding,
    KitReport,
    attach_finding,
    candidate_lineage,
    own_hub_id,
    reference_verdict,
)
from pitloom.enrich.base import EnrichedField, EnrichmentResult, NamedTool, OtherTool
from pitloom.enrich.provenance_kit._binding import bind_report
from pitloom.enrich.provenance_kit._kit_version import KIT_DISTRIBUTION
from pitloom.enrich.provenance_kit._runner import KitRunner
from pitloom.messages.provenance_kit import (
    say_unconfirmed,
    warn_config_conflict,
    warn_local_other,
    warn_not_matched,
    warn_report_unbound,
    warn_short_name,
    warn_undeclared,
)

__all__ = ["FINDING_FIELD_PREFIX", "ProvenanceKitEnricher"]

log = logging.getLogger(__name__)

#: The enrichment field of a report bound to a model,
#: ``provenance_kit:<report SHA-256>``.
FINDING_FIELD_PREFIX: Final = "provenance_kit:"
#: The role of every fact the kit states: another tool's report.
_ROLE: Final = "externalReported"
#: ``model_info`` keys filled as hyperparameters of the same name.
_HYPERPARAMETERS: Final = (
    "hidden_size",
    "num_hidden_layers",
    "num_attention_heads",
    "num_key_value_heads",
    "head_dim",
    "intermediate_size",
    "vocab_size",
    "hidden_act",
)


def _entry(finding: KitFinding, key: str) -> str:
    """The provenance of the report's *key*, ``declared``."""
    located = provenance_segment(finding.provenance, "Field", key)
    return f"{located} | {evidence_segment(DECLARED)}"


def _fill(
    model: AiModelMetadata,
    field: str,
    value: Any,
    set_value: Callable[[Any], object],
    source: tuple[KitFinding, str],
) -> list[EnrichedField]:
    """Record *value* as *model*'s *field*, declared by the report's key
    (*source*: the finding and its key), when the caller found it absent;
    the enrichment field it adds."""
    if value is None:
        return []
    entry = _entry(*source)
    record_fact(
        model.provenance, field, Fact.declared(value, KIT_NAME), set_value, entry=entry
    )
    if model.provenance.get(field) != entry:
        return []  # an entry of a higher level is there
    return [EnrichedField(field, None, value, _ROLE, entry)]


def _fill_model_info(
    model: AiModelMetadata, finding: KitFinding
) -> list[EnrichedField]:
    """Fill what *finding*'s ``model_info`` states and *model* leaves absent."""
    info = finding.report.model_info
    if info is None:
        return []
    changed: list[EnrichedField] = []
    if model.type_of_model is None:
        setter = functools.partial(setattr, model, "type_of_model")
        source = (finding, "model_info.model_type")
        changed += _fill(model, "type_of_model", info.model_type, setter, source)
    if model.architecture is None and info.architectures:
        setter = functools.partial(setattr, model, "architecture")
        source = (finding, "model_info.architectures")
        changed += _fill(model, "architecture", info.architectures[0], setter, source)
    for key in _HYPERPARAMETERS:
        if key not in model.hyperparameters:
            setter = functools.partial(model.hyperparameters.__setitem__, key)
            value = getattr(info, key)
            source = (finding, f"model_info.{key}")
            changed += _fill(model, f"hyperparameters.{key}", value, setter, source)
    if model.parameter_count is None:
        setter = functools.partial(setattr, model, "parameter_count")
        source = (finding, "model_info.num_parameters")
        changed += _fill(model, "parameter_count", info.num_parameters, setter, source)
    return changed


def _fill_family(model: AiModelMetadata, finding: KitFinding) -> list[EnrichedField]:
    """The model family from the first confirmed match that names one, when
    *model* states none."""
    if model.model_family is not None:
        return []
    for index, candidate in enumerate(finding.candidates):
        if candidate.confirmed and candidate.other.family_name:
            key = f"matches[{index}].family_name"  # a scan's: a compare has none
            setter = functools.partial(setattr, model, "model_family")
            family = candidate.other.family_name
            return _fill(model, "model_family", family, setter, (finding, key))
    return []


def _say_config(finding: KitFinding, name: str) -> None:
    """The ``model-config-conflict`` line for the entries about the model
    named *name* (those naming no model, or its subject)."""
    entries = [
        entry
        for entry in finding.report.config_inconsistent
        if entry.model is None or entry.model == finding.subject
    ]
    if entries:
        text = ", ".join(
            f"{e.field} declared {e.declared or 'null'} observed "
            f"{'/'.join(e.observed) or 'nothing'}"
            for e in entries
        )
        warn_config_conflict(log, finding.report.shown, name, text)


def _say_lineage(
    model: AiModelMetadata, finding: KitFinding, candidate: KitCandidate, name: str
) -> None:
    """The lines for what *candidate* says of *model*'s declared lineage."""
    shown = finding.report.shown
    if candidate.confirmed:
        lineage = candidate_lineage(candidate, model.base_models, own_hub_id(model))
        if lineage.kind == "local":
            warn_local_other(log, shown, name)
        elif lineage.kind == "shares" and lineage.base is not None:
            warn_short_name(log, shown, candidate.other.model_id, lineage.base.model_id)
        elif lineage.kind == "shares" and model.base_models:
            warn_undeclared(log, shown, name, candidate.other.model_id)
        return
    if finding.report.kind == "compare" and candidate.not_matched:
        for base in model.base_models or []:
            if reference_verdict(candidate.other, base.model_id) == "same":
                warn_not_matched(log, shown, name, base.model_id)
                return


def _apply(model: AiModelMetadata, finding: KitFinding) -> list[EnrichedField]:
    """Record *finding* on *model* and say what it finds; the enrichment
    fields it adds."""
    attach_finding(model, finding)
    name = model.resolve_name()[0]
    changed = [
        EnrichedField(
            f"{FINDING_FIELD_PREFIX}{finding.report.sha256}",
            None,
            finding.report.kind,
            _ROLE,
            finding.provenance,
        )
    ]
    changed += _fill_model_info(model, finding)
    changed += _fill_family(model, finding)
    _say_config(finding, name)
    for candidate in finding.candidates:
        _say_lineage(model, finding, candidate, name)
    unconfirmed = sum(not c.confirmed for c in finding.candidates)
    if unconfirmed:
        say_unconfirmed(log, finding.report.shown, name, unconfirmed)
    return changed


def _tools(findings: Sequence[KitFinding]) -> tuple[OtherTool, ...]:
    """The kit as the ``Tool`` of *findings*: named only for a report file
    or a run whose version is not known, with its version as the summary
    for a run whose version was read; each once, in that order."""
    tools: list[OtherTool] = []
    for finding in findings:
        version = finding.report.tool_version
        tool: OtherTool = KIT_NAME
        if version is not None:
            tool = NamedTool(KIT_NAME, f"{KIT_DISTRIBUTION} {version}")
        if tool not in tools:
            tools.append(tool)
    plain = [tool for tool in tools if not isinstance(tool, NamedTool)]
    named = sorted(tool for tool in tools if isinstance(tool, NamedTool))
    return (*plain, *named)


# pylint: disable-next=too-few-public-methods
class ProvenanceKitEnricher:
    """Applies a run's reports to each model it enriches; :meth:`finish`
    says the reports no model took. One per run: a project's models share
    it. With a *runner* (``--provenance-scan``), the reports of the kit's
    runs for each model join the reports given, before the model is bound:
    a report from a file and one from a run go through the same binding,
    in the same SHA-256 order."""

    name: ClassVar[str] = "provenance_kit"

    def __init__(
        self, reports: Sequence[KitReport], runner: KitRunner | None = None
    ) -> None:
        self._reports: list[KitReport] = sorted(reports, key=lambda r: r.sha256)
        #: The ``id()`` of each report a model took.
        self._bound: set[int] = set()
        self._runner = runner

    def _add(self, reports: Sequence[KitReport]) -> None:
        """Add *reports* not held yet, keeping the SHA-256 order."""
        known = {id(report) for report in self._reports}
        added = [report for report in reports if id(report) not in known]
        self._reports = sorted([*self._reports, *added], key=lambda r: r.sha256)

    def enrich(
        self, model: AiModelMetadata, *, model_dir: Path | None
    ) -> EnrichmentResult:
        """Bind each report to *model* (its Hub id, or its file's folder
        *model_dir*) and record those that bind: the reports given, and
        those of the kit's runs for *model* when it runs."""
        if self._runner is not None:
            self._add(self._runner.reports_for(model, model_dir))
        changed: list[EnrichedField] = []
        findings: list[KitFinding] = []
        hub_id = own_hub_id(model)
        for report in self._reports:
            finding = bind_report(report, hub_id, model_dir)
            if finding is not None:
                self._bound.add(id(report))
                findings.append(finding)
                changed += _apply(model, finding)
        return EnrichmentResult(self.name, changed, tools=_tools(findings))

    def finish(self) -> None:
        """One ``WARNING:`` per report no model took, by SHA-256 order."""
        for report in self._reports:
            if id(report) not in self._bound:
                subjects = ", ".join(report.subjects)
                warn_report_unbound(log, report.shown, subjects)
