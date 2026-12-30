# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Write what the Model Provenance Kit's runs found of a model as claims,
source outcomes and a conflict record.

A model the weights confirm (a ``scan`` match, or the declared base model
of a ``compare``: ``weights_agree`` and ``Confirmed Match``) is a claim
under the field key :data:`MATCH_FIELD`: the tool's (``sbom-tool``),
``matched``, ``detected``, ``Tool`` the kit and its version, the model's
own file as its source (``artifact-content``), the model's name as
``Value``, its scores in ``Note`` and what identifies the reference set in
``Reference``. A ``scan`` match is by ``weight-comparison``, and by
``architecture-comparison`` too when the stated configuration is the
reference model's. A ``compare`` names no best match of a set: its claim
has no technique and no ``Reference``, carries ``Agrees``, pointing at the
card's claim of the base model it compares with, and names the one
compared as ``Value`` (the Hub id it names), however many the model
declares: one claim shape. With several, a ``scan`` claim that agrees
with one names that one too (``Value``, the Hub id it names), not the
reference set's name of it.

Beside the base models the model declares (the claims of ``base_model``,
which stand), a ``scan`` match that is one of them carries ``Agrees``
too, pointing at that one's claim; one that is none of them is added
to :attr:`~pitloom.core.ai_metadata.AiModelMetadata.weight_matches` (a
relationship of its own) with a conflict record of ``base_model``, the
declared base model a compare runs with first; one that cannot be told
from them is added with neither.

A claim's ``Note`` holds the scores of its own technique only
(:data:`TECHNIQUE_SCORES`): the weight scores on the weight comparison,
the metadata-fingerprint score on the architecture comparison; a
``compare`` claim, of no technique, holds them all.

Runs that gave no claim leave one source outcome: ``failed`` when a run
gave no report, reason ``tool-failed`` when it did not finish properly,
``tool-incompatible`` when its output is no report Pitloom reads; else
``inconclusive``, reason ``no-weight-signals`` for a report of no weight
signals, ``no-reference`` when a scan had no reference to compare the
weights with (:func:`~._kit_inconclusive.no_claim_reason`), else ``no-match``,
unless a confirmed match was left unrecorded (one named by no Hub id, or by
the model's own name: each said by its line):
the runs did match, so nothing says they did not. Its ``Note`` names the
runs in fixed words; beside a claim, only the runs that failed, as
``failed``. A run not started leaves one more, ``refused``, beside any
claim: reason ``not-cached`` (a compare whose base model is not in the
local Hugging Face cache), ``address-refused`` (a compare, its
``HF_ENDPOINT`` not used), else ``tool-not-applicable`` (a model not
scanned, a base model not compared). A run made and not tied to the
model's file leaves none.

See also: :mod:`pitloom.core.kit_report` (what a run reported),
:mod:`pitloom.enrich.provenance_kit._runner` (the runs) and
:mod:`pitloom.assemble.spdx3._ai_weight_match` (assembly).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar, Final

from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_agrees
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_caller import settle_caller_bases
from pitloom.core.base_model_display import statement_hub_id
from pitloom.core.base_model_key import hub_model_of
from pitloom.core.base_model_statements import BaseStatement, settled_claims
from pitloom.core.base_models import stated_base_models
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.claim.outcome_names import REASON_TOOL_FAILED
from pitloom.core.claim.technique_names import (
    TECHNIQUE_ARCHITECTURE_COMPARISON,
    TECHNIQUE_WEIGHT_COMPARISON,
)
from pitloom.core.claim_entry import claims_entry
from pitloom.core.field_conflict import agreeing_of
from pitloom.core.hub_repo_id import hub_repo_key, is_hub_repo_id
from pitloom.core.installed_tool import versioned_tool
from pitloom.core.kit_report import (
    KIT_TOOL,
    SCORE_KEYS,
    KitCandidate,
    KitReport,
    reference_verdict,
)
from pitloom.enrich.base import EnrichedField, EnrichmentResult
from pitloom.enrich.provenance_kit._kit_bases import (
    compared_base,
    declared_bases,
    declared_statements,
)
from pitloom.enrich.provenance_kit._kit_executable import KIT_PROGRAM
from pitloom.enrich.provenance_kit._kit_inconclusive import no_claim_reason
from pitloom.enrich.provenance_kit._runner import FAILED_NO_SIGNALS as NO_SIGNALS
from pitloom.enrich.provenance_kit._runner import UNFINISHED, KitRunner, RunResult
from pitloom.extract._format_only import source_outcome
from pitloom.messages.provenance_match import (
    say_own_name,
    say_unconfirmed,
    warn_config_conflict,
    warn_not_matched,
    warn_short_name,
    warn_unattributed,
    warn_undeclared,
    warn_unnamed,
)

__all__ = [
    "BASE_FIELD",
    "MATCH_FIELD",
    "TECHNIQUE_SCORES",
    "UNSUPPORTED_NOTE",
    "ProvenanceKitEnricher",
]

log = logging.getLogger(__name__)

#: The field key of the kit's claims: the model the weights match.
MATCH_FIELD: Final = "base_model_match"
#: The field key of the card's claim of the base model, and the field of
#: the conflict record.
BASE_FIELD: Final = "base_model"
#: What a claim's ``Note`` says of a kit outside the supported versions.
UNSUPPORTED_NOTE: Final = "kit version not a supported one"
#: The scores a claim of each technique states, of
#: :data:`~pitloom.core.kit_report.SCORE_KEYS`: the kit's decision score and
#: its weight-identity score for the weights, its metadata-fingerprint
#: (MFI) score for the stated configuration.
TECHNIQUE_SCORES: Final = {
    TECHNIQUE_WEIGHT_COMPARISON: ("pipeline_score", "identity_score"),
    TECHNIQUE_ARCHITECTURE_COMPARISON: ("mfi_score",),
}


@dataclass
class _Found:
    """What the runs for one model found, as it is gathered."""

    #: Each claim of a confirmed match, in the order found.
    claims: list[cm.Claim] = field(default_factory=list)
    #: The key of each model a scan's claims name (named once).
    named: set[str] = field(default_factory=set)
    #: The models to link with a relationship of their own.
    linked: list[str] = field(default_factory=list)
    #: The first match that differs from the declared base model.
    differing: cm.Claim | None = None
    #: How many candidates the weights do not confirm.
    unconfirmed: int = 0
    #: Whether a confirmed match was left unrecorded (said by its line).
    unrecorded: bool = False


def _note(
    candidate: KitCandidate,
    technique: str | None,
    unsupported: bool,
    value: str,
) -> str | None:
    """The ``Note`` of *candidate*'s claim by *technique* (``None``: a
    compare's) of *value*: each score of that technique the report holds, as
    it spells the number, then the kit's own name of the match when *value*
    is another (the Hub id of the declared base model it agrees with), then
    that the kit is of no supported version."""
    keys = SCORE_KEYS if technique is None else TECHNIQUE_SCORES[technique]
    parts = [
        f"{key} {number}"
        for key, number in candidate.scores.items()
        if key in keys and number is not None
    ]
    named = candidate.model_id.strip()
    # A compare's candidate is named as the run was given it, not by the kit.
    if technique is not None and named != value:
        parts.append(f"the kit names it {named}")
    if unsupported:
        parts.append(UNSUPPORTED_NOTE)
    return "; ".join(parts) or None


def _inconsistency_text(report: KitReport) -> str:
    """The ``config_inconsistent`` entries of *report*, as a line says them."""
    return ", ".join(
        f"{e.field} declared {e.declared or 'null'} observed "
        f"{'/'.join(e.observed) or 'nothing'}"
        for e in report.config_inconsistent
    )


# pylint: disable-next=too-few-public-methods
class ProvenanceKitEnricher:
    """Runs the kit for each model it enriches (*runner*) and writes what
    the runs found. One per command: a project's models share it, and each
    folder is scanned once."""

    name: ClassVar[str] = "provenance_kit"

    def __init__(self, runner: KitRunner) -> None:
        self._runner = runner

    def _tool(self) -> str:
        """The ``Tool`` of every claim: the kit, with its version when it
        could be read."""
        version = self._runner.version
        return KIT_TOOL if version is None else versioned_tool(KIT_TOOL, version)

    def _claim(
        self,
        model: AiModelMetadata,
        candidate: KitCandidate,
        technique: str | None,
        agrees: tuple[cm.Agreeing, ...],
        agreed: str = "",
    ) -> cm.Claim:
        """The claim that the weights of *model* match *candidate*'s model:
        of a scan by *technique*, with the model's name as the reference
        set names it; of a compare (no technique) with the base model it
        ran with, where it agrees with the card's claim (*agrees*) of it
        (*agreed*, the Hub id it names). With several base models, a scan
        claim that agrees with one names it (*agreed*) too."""
        info = model.format_info
        compared = technique is None
        sole = len(declared_bases(model)) == 1
        named = bool(agrees and agreed) and (compared or not sole)
        value = agreed if named else candidate.model_id.strip()
        claim = cm.Claim(
            field=MATCH_FIELD,
            source=cm.SourceRef(
                label=model.source_name,
                kind=cm.KIND_ARTIFACT_CONTENT,
                container=info.container,
                listed=info.source_listed,
            ),
            asserter=cm.SBOM_TOOL,
            method=cm.MATCHED,
            technique=technique,
            tool=self._tool(),
            reference=None if compared else self._runner.reference,
            basis=cm.DETECTED,
            agrees=agrees,
            value=value,
            note=_note(candidate, technique, self._runner.unsupported, value),
        )
        # The card's claim may be a library caller's own.
        return kept_agrees(claim, model.shown_source)

    def _compared(
        self, model: AiModelMetadata, candidate: KitCandidate, found: _Found
    ) -> None:
        """Add to *found* that a compare confirms the declared base model
        of *model*: one claim that agrees with the card's, and no link (the
        card's own stands)."""
        base = compared_base(model)
        agrees = _card_agreeing(model, base)
        agreed = hub_model_of(base) or ""
        found.claims.append(self._claim(model, candidate, None, agrees, agreed))

    def _confirmed(
        self, model: AiModelMetadata, candidate: KitCandidate, found: _Found
    ) -> None:
        """Add what a scan's confirmed *candidate* says of *model* to
        *found*, with the line it calls for: a claim by the weights, and
        one by the stated configuration when that is the reference
        model's."""
        shown, name = model.shown_source, model.resolve_name()[0]
        stated = candidate.model_id.strip()
        if not is_hub_repo_id(stated):
            warn_unnamed(log, shown, name)
            found.unrecorded = True
            return
        key = hub_repo_key(stated)
        if key in found.named:
            return  # the report lists it twice: recorded already
        if key == hub_repo_key(name):
            # The model's own name: a relationship would link it to itself.
            say_own_name(log, shown, name, stated)
            found.unrecorded = True
            return
        verdict, base = _verdict(candidate, model)
        agrees = _card_agreeing(model, base) if verdict == "same" else ()
        agreed = hub_model_of(base) or ""
        techniques = [TECHNIQUE_WEIGHT_COMPARISON]
        if candidate.same_architecture:
            techniques.append(TECHNIQUE_ARCHITECTURE_COMPARISON)
        claims = [self._claim(model, candidate, t, agrees, agreed) for t in techniques]
        found.named.add(key)
        found.claims += claims
        if verdict == "same":
            return
        found.linked.append(stated)
        if verdict == "undecided":
            warn_short_name(log, shown, stated, base)
        elif verdict == "different":
            warn_undeclared(log, shown, name, stated, base)
            if found.differing is None:
                found.differing = claims[0]

    def _read(self, model: AiModelMetadata, result: RunResult, found: _Found) -> None:
        """Add what the report of *result* says of *model* to *found*."""
        report = result.report
        if report is None:
            return
        shown, name = model.shown_source, model.resolve_name()[0]
        if report.config_inconsistent:
            warn_config_conflict(log, shown, name, _inconsistency_text(report))
        for candidate in report.candidates:
            if candidate.confirmed and report.kind == "scan":
                self._confirmed(model, candidate, found)
                continue
            if candidate.confirmed:
                self._compared(model, candidate, found)
                continue
            found.unconfirmed += 1
            if report.kind == "compare" and candidate.not_matched:
                warn_not_matched(log, shown, name, candidate.model_id)

    def enrich(
        self, model: AiModelMetadata, *, model_dir: Path | None
    ) -> EnrichmentResult:
        """Run the kit for *model* (its file in *model_dir*) and record
        what the runs found: claims, the models to link, a conflict with
        the declared base model, the outcome of runs that gave no claim,
        and, beside a claim, that of each run that failed.

        Raises:
            pitloom.messages.CodedRuntimeError: The system would not start
                the kit's executable (``provenance-scan-unusable/start``).
        """
        settle_caller_bases(model)
        results = self._runner.results_for(model, model_dir)
        for result in results:
            if result.unattributed is not None:
                why = f"{result.unattributed} ({KIT_PROGRAM} {result.kind})"
                warn_unattributed(log, model.shown_source, why)
        ran = [r for r in results if r.not_run is None and r.unattributed is None]
        not_run = [
            _not_run_outcome(model, result)
            for result in results
            if result.not_run is not None
        ]
        if not ran:
            model.source_outcome += not_run
            return EnrichmentResult(self.name)
        found = _Found()
        for result in ran:
            self._read(model, result, found)
        if found.unconfirmed:
            say_unconfirmed(
                log, model.shown_source, model.resolve_name()[0], found.unconfirmed
            )
        failed = [r for r in ran if r.failure is not None]
        given = failed if found.claims else ran
        if given:
            outcome = _outcome(
                model,
                given,
                matched=found.unrecorded,
                fingerprints=self._runner.holds_fingerprints,
            )
            model.source_outcome += () if outcome is None else (outcome,)
        model.source_outcome += not_run
        if not found.claims:
            return EnrichmentResult(self.name)
        entry = claims_entry(*found.claims)
        model.provenance[MATCH_FIELD] = entry
        model.weight_matches = [*model.weight_matches, *found.linked]
        if found.differing is not None:
            _record_conflict(model, found.differing)
        return EnrichmentResult(
            self.name,
            [EnrichedField(claim.field, claim) for claim in found.claims],
        )


def _verdict(candidate: KitCandidate, model: AiModelMetadata) -> tuple[str, str]:
    """Whether the model *candidate* names is a base model *model* declares
    (:func:`~pitloom.core.kit_report.reference_verdict`, a Hub URL by the
    id it names: :func:`~pitloom.core.base_model_display.statement_hub_id`;
    a GGUF display name names no id, so it may be any: ``undecided``), and
    which, as stated: ``same`` and the first it is; else ``undecided`` and
    the first it may be; else ``different`` and the one a compare runs
    with (:func:`~pitloom.enrich.provenance_kit._kit_bases.compared_base`);
    ``none`` (and ``""``) when the model declares none."""
    verdicts = [
        (
            "undecided"
            if detail is not None and detail.display
            else reference_verdict(candidate, statement_hub_id(base, detail) or base),
            base,
        )
        for base, detail in declared_statements(model)
    ]
    for wanted in ("same", "undecided"):
        found = next((v for v in verdicts if v[0] == wanted), None)
        if found is not None:
            return found
    return ("different", compared_base(model)) if verdicts else ("none", "")


def _card_claim(model: AiModelMetadata, base: str) -> cm.Claim | None:
    """The claim of the declared base model *base* of *model*, when its
    entry keeps one claim per base model (in the order of
    :func:`~pitloom.core.base_models.stated_base_models`); the first claim
    of the base stated more than once."""
    entry = model.provenance.get(BASE_FIELD)
    bases = [stated.strip() for stated in stated_base_models(model)]
    if not isinstance(entry, ClaimEntry) or len(entry.claims) != len(bases):
        return None
    # Reversed, so that the first claim of a base stated twice is the one kept.
    claims = zip(reversed(bases), reversed(entry.claims), strict=True)
    return dict(claims).get(base)


def _card_agreeing(model: AiModelMetadata, base: str) -> tuple[cm.Agreeing, ...]:
    """The card's claim of the base model *base*, as what a match agrees
    with; none when the model's entry keeps no claim of it."""
    claim = _card_claim(model, base)
    return () if claim is None else agreeing_of(claim)


def _record_conflict(model: AiModelMetadata, differing: cm.Claim) -> None:
    """Hold the statements of the conflict of ``base_model`` between the
    declared value and the model *differing* names, which the weights match:
    the declared first, the base model a compare runs with
    (:func:`~pitloom.enrich.provenance_kit._kit_bases.compared_base`) with its
    claim."""
    base = compared_base(model)
    texts = [text.strip() for text in stated_base_models(model)]
    claims = settled_claims(model.provenance.get(BASE_FIELD, ""), len(texts))
    claim = claims[texts.index(base)]
    detail = next((d for text, d in declared_statements(model) if text == base), None)
    model.base_model_conflicts += (
        BaseStatement(base, claim, detail),
        BaseStatement(differing.value or "", differing),
    )


def _not_run_outcome(model: AiModelMetadata, result: RunResult) -> cm.SourceOutcome:
    """The outcome of the run *result* of *model* that was not started:
    ``refused``, with its reason
    (:attr:`~._runner.RunResult.reason`); its note names the run and why, in
    fixed words (:attr:`~._runner.RunResult.not_run`)."""
    info = model.format_info
    return source_outcome(
        model.source_name,
        cm.OUTCOME_REFUSED,
        result.reason,
        info.container,
        f"{KIT_TOOL} {result.kind}: {result.not_run}",
        listed=info.source_listed,
    )


def _outcome(
    model: AiModelMetadata,
    results: list[RunResult],
    *,
    matched: bool,
    fingerprints: Callable[[], bool | None],
) -> cm.SourceOutcome | None:
    """The outcome of the kit's runs for *model* that gave no claim:
    ``failed`` when one gave no report, reason ``tool-failed`` when the
    first that failed did not finish properly
    (:data:`~._runner.UNFINISHED`), else ``tool-incompatible``; else
    ``inconclusive``, its reason by
    :func:`~._kit_inconclusive.no_claim_reason` (*fingerprints* tells
    whether the kit's database holds any); its note names each run and, for one that
    gave nothing, why, in fixed words. ``None`` when no run failed and a
    confirmed match was left unrecorded (*matched*): no outcome says that
    truly."""
    info = model.format_info
    told = [r.failure for r in results if r.failure is not None]
    failures = [f for f in told if f != NO_SIGNALS]
    if matched and not told:
        return None
    if not failures:
        reason = no_claim_reason(results, fingerprints)
    elif failures[0] in UNFINISHED:
        reason = REASON_TOOL_FAILED
    else:
        reason = cm.REASON_TOOL_INCOMPATIBLE
    note = "; ".join(
        f"{KIT_TOOL} {result.kind}"
        + ("" if result.failure is None else f": {result.failure}")
        for result in results
    )
    return source_outcome(
        model.source_name,
        cm.OUTCOME_FAILED if failures else cm.OUTCOME_INCONCLUSIVE,
        reason,
        info.container,
        note,
        listed=info.source_listed,
    )
