# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's Model Provenance Kit findings in SPDX 3.0.1, for every
assembler (:func:`add_kit_findings`).

Each confirmed finding (``weights_agree`` and ``Confirmed Match``), under
the creation info of the kit's enrichment run, whose ``createdUsing`` names
the ``Tool`` "Model Provenance Kit":

- the other model is a declared base model: a second ``descendantOf`` to
  that base model's package (the declared edge stays as it is);
- it is no declared base model: a relationship ``other`` whose comment
  starts ``shares-weights-with`` (the kit proves shared weights, not their
  direction: ledger FG-22), to the package of the other model, a stub made
  by the same identity rule as a declared base model's
  (:func:`~pitloom.assemble.spdx3._ai_lineage.package_for`);
- it is the model itself, or a local path names it: no relationship.

The comment carries the verification, the decision, the match kinds and
each score in a fixed order (:data:`~pitloom.core.provenance_finding.SCORE_KEYS`),
each number as the report spells it (scores are confidence values: FG-13).
One relationship per target package and type: of two findings about one
pair, the one whose report has the lower SHA-256.

Each report bound to the model with something to say of the model itself
(a ``scan``'s ``arch_hash``, ``family_hash``, ``param_bucket`` and
``has_weight_signals`` as ``mpk.*``, its ``config_inconsistent`` entries)
is one ``application/json`` annotation on the model package. Nothing binds
the report to the weights' bytes: it states no digest of them (FG-23).

See also: :mod:`pitloom.core.provenance_finding` (the record and the
lineage rule) and :mod:`pitloom.assemble.spdx3._ai_lineage`.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_lineage import LineageContext, package_for
from pitloom.assemble.spdx3._display_text import BASE_MODEL_RELATIONSHIP
from pitloom.assemble.spdx3.provenance import EnrichedFieldEntry, build_json_annotation
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model import BaseModelReference
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.core.provenance_finding import (
    SCORE_KEYS,
    KitCandidate,
    KitFinding,
    KitLineage,
    KitReport,
    candidate_lineage,
    own_hub_id,
)
from pitloom.enrich.provenance_kit import FINDING_FIELD_PREFIX

__all__ = [
    "KIT_ANNOTATION_SCHEMA_URL",
    "SHARES_WEIGHTS_PREFIX",
    "WEIGHTS_AGREE_PREFIX",
    "add_kit_findings",
    "kit_comment",
    "kit_creation_info",
]

#: Statement-schema URL of a model's Model Provenance Kit annotation.
KIT_ANNOTATION_SCHEMA_URL: Final = (
    "https://pitloom.dev/provenance/model-provenance-kit/1"
)
#: The comment of an ``other`` relationship to a model the weights share.
SHARES_WEIGHTS_PREFIX: Final = "shares-weights-with"
#: The comment of the ``descendantOf`` a confirmed finding adds to a
#: declared base model.
WEIGHTS_AGREE_PREFIX: Final = "weights-agree-with-declared-base"

Labelled = list[tuple[str, spdx3.Element]]


def kit_creation_info(
    groups: Iterable[tuple[spdx3.CreationInfo, list[EnrichedFieldEntry]]],
) -> spdx3.CreationInfo | None:
    """The creation info of the kit's enrichment run among *groups* (the
    group with a :data:`~pitloom.enrich.provenance_kit.FINDING_FIELD_PREFIX`
    entry), ``None`` when it bound no report."""
    for creation_info, changes in groups:
        if any(e["field"].startswith(FINDING_FIELD_PREFIX) for e in changes):
            return creation_info
    return None


def _value(text: str | None) -> str:
    """*text* for a comment: ``null`` for none; a ``;`` (the separator)
    written ``,``."""
    return "null" if text is None else text.replace(";", ",")


def kit_comment(prefix: str, candidate: KitCandidate) -> str:
    """The comment of *candidate*'s relationship: *prefix*, then
    ``key=value`` pairs in a fixed order, each number as the report spells
    it."""
    pairs = [
        ("verification", candidate.verification),
        ("decision", candidate.decision),
        ("match_type", candidate.match_type),
        ("mfi_match", candidate.mfi_match),
    ]
    stated: list[tuple[str, str | None]] = [
        (key, value) for key, value in pairs if value is not None
    ]
    stated += [
        (key, candidate.scores[key]) for key in SCORE_KEYS if key in candidate.scores
    ]
    return "; ".join([prefix, *(f"{key}={_value(value)}" for key, value in stated)])


def _target(
    lineage: KitLineage,
    candidate: KitCandidate,
    finding: KitFinding,
    where: tuple[AiModelMetadata, LineageContext, spdx3.CreationInfo],
    created: Labelled,
) -> tuple[str, str, str] | None:
    """The (package, relationship type, comment prefix) *lineage* draws to,
    the package made when needed; ``None`` for none."""
    ai_model, ctx, creation_info = where
    if lineage.kind == "corroborates" and lineage.base is not None:
        to_id = package_for(lineage.base, ctx, ai_model, creation_info, created)
        return to_id, spdx3.RelationshipType.descendantOf, WEIGHTS_AGREE_PREFIX
    if lineage.kind != "shares":
        return None
    named = candidate.other.model_id.strip()
    reference = BaseModelReference(named, provenance={"model_id": finding.provenance})
    to_id = package_for(
        reference, ctx, ai_model, creation_info, created, hub_page="/" in named
    )
    return to_id, spdx3.RelationshipType.other, SHARES_WEIGHTS_PREFIX


def _edges(
    from_id: str,
    ai_model: AiModelMetadata,
    ctx: LineageContext,
    creation_info: spdx3.CreationInfo,
) -> Labelled:
    """One relationship per package a confirmed finding of *ai_model* draws
    to, and type; the packages made for them."""
    created: Labelled = []
    drawn: set[tuple[str, str]] = set()
    where = (ai_model, ctx, creation_info)
    for finding in ai_model.provenance_findings:  # sorted by report SHA-256
        for candidate in finding.confirmed:
            lineage = candidate_lineage(
                candidate, ai_model.base_models, own_hub_id(ai_model)
            )
            target = _target(lineage, candidate, finding, where, created)
            if target is None or target[0] == from_id or target[:2] in drawn:
                continue
            drawn.add(target[:2])
            rel = build_relationship(
                from_id=from_id,
                to_ids=[target[0]],
                rel_type=target[1],
                doc_name=ctx.doc_name,
                doc_uuid=ctx.doc_uuid,
                creation_info=creation_info,
                id_suffix="Relationship-lineage",
                comment=kit_comment(target[2], candidate),
            )
            if rel is not None:
                ctx.exporter.add_relationship(rel)
                created.append((BASE_MODEL_RELATIONSHIP, rel))
    return created


def _report_statement(report: KitReport) -> dict[str, str]:
    """What the annotation says of *report* itself: its kind and SHA-256,
    and the file it is (its name), or the run that wrote it (as stated) and
    the kit's version when known."""
    stated = {"kind": report.kind, "sha256": report.sha256}
    if report.command is None:
        return {**stated, "file": report.name}
    if report.tool_version is not None:
        stated["toolVersion"] = report.tool_version
    return {**stated, "command": report.command}


def _statement(finding: KitFinding) -> dict[str, Any] | None:
    """The annotation statement of *finding*: what its report states of the
    model itself; ``None`` when nothing."""
    report = finding.report
    statement: dict[str, Any] = {}
    info = report.model_info
    if info is not None:
        facts = {
            "mpk.arch_hash": info.arch_hash,
            "mpk.family_hash": info.family_hash,
            "mpk.param_bucket": info.param_bucket,
            "mpk.has_weight_signals": info.has_weight_signals,
        }
        statement.update({k: v for k, v in facts.items() if v is not None})
    entries = [
        {"field": e.field, "declared": e.declared, "observed": list(e.observed)}
        for e in report.config_inconsistent
        if e.model is None or e.model == finding.subject
    ]
    if entries:
        statement["configInconsistent"] = entries
    if not statement:
        return None
    statement.update(
        schema=KIT_ANNOTATION_SCHEMA_URL,
        kind="model-provenance-kit",
        report=_report_statement(report),
    )
    return statement


def add_kit_findings(
    from_id: str,
    ai_model: AiModelMetadata,
    ctx: LineageContext,
    groups: Iterable[tuple[spdx3.CreationInfo, list[EnrichedFieldEntry]]],
) -> Labelled:
    """*ai_model*'s Model Provenance Kit findings, from its package
    *from_id*, in the document of *ctx*, under the kit run's creation info
    among *groups* (nothing when it bound no report): its relationships, the
    packages made for them (labelled, for
    :func:`~pitloom.assemble.spdx3._ai_package.finish_ai_package`) and one
    annotation per report with something to say of the model. The one step
    of every assembler, after the model's declared lineage is drawn."""
    creation_info = kit_creation_info(groups)
    if creation_info is None or not ai_model.provenance_findings:
        return []
    created = _edges(from_id, ai_model, ctx, creation_info)
    for finding in ai_model.provenance_findings:
        statement = _statement(finding)
        if statement is not None:
            ctx.exporter.add_annotation(
                build_json_annotation(
                    from_id,
                    statement,
                    creation_info,
                    generate_spdx_id(
                        "Annotation", doc_name=ctx.doc_name, doc_uuid=ctx.doc_uuid
                    ),
                )
            )
    return created
