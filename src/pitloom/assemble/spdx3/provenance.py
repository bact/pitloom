# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Build SPDX 3 Core/Annotation elements recording metadata provenance.

Ids such as A1, E1, G2, N3 and P1 in comments are use cases of
``working-docs/implementation/provenance/use-case-catalog.md``.

See Also:
    :mod:`pitloom.assemble.spdx3._provenance_encoders` for schema encoders
    and value parsing; :mod:`pitloom.assemble.spdx3._provenance_comment`
    for the ``comment`` form;
    :mod:`pitloom.assemble.spdx3._provenance_artifact_metadata` for the
    verbatim artifact-metadata Annotation (P1).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping, Sequence
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3._provenance_comment import (
    PROVENANCE_COMMENT_PREFIX,
    build_provenance_comment,
    provenance_comment_line,
    provenance_comment_parts,
)
from pitloom.assemble.spdx3._provenance_encoders import (
    DEFAULT_SCHEMA_ID,
    DEPLOYED_PACKAGE_SOURCE,
    INSTALLED_DEPENDENCY_SOURCE,
    PitloomV2Encoder,
    ProvenanceEncoder,
    claim_entry_record,
    display_claims,
    display_statement,
    encode_display,
    resolve_encoder,
    write_provenance_comment,
)
from pitloom.assemble.spdx3._provenance_fields_read import (
    FieldsAnnotation,
    fields_annotation,
)
from pitloom.assemble.spdx3._provenance_minimal import (
    TRANSPARENT_SOURCES,
    filter_high_signal,
    is_dataset,
    is_license_concluded,
)
from pitloom.core.agrees_left_out import kept_agrees
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import (
    SCHEMA_BASE,
    ClaimText,
    ConflictRecord,
    SourceOutcome,
    outcome_problems,
    parse_claim_string,
)
from pitloom.core.claim.conflict import conflict_statement, record_escaped
from pitloom.core.claim.entry import ClaimEntry, joined_records
from pitloom.core.claim.text_edit import classed_claim_text
from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.core.models import generate_spdx_id
from pitloom.core.project import ConflictCandidate
from pitloom.core.provenance import (
    VALID_PROVENANCE_DETAIL,
    VALID_PROVENANCE_FORMATS,
    ProvenanceConfig,
    parse_provenance_value,
)
from pitloom.core.untrusted_text import (
    escape_display_controls,
    escape_lone_surrogates,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.messages import emit
from pitloom.messages.claims import (
    CLAIM_INVALID_REASON_CLASS,
    CLAIM_INVALID_SOURCE_OUTCOME,
)

#: Statement-schema URL for a preserved verbatim artifact-metadata blob (P1).
#: A scalar is its :func:`~pitloom.core.scalar_text.scalar_text`;
#: ``value_type`` names the type of each non-string scalar.
ARTIFACT_METADATA_SCHEMA_URL = SCHEMA_BASE + "artifact-metadata/3"

#: Statement-schema URL for a fragment-unification process Annotation (A1).
UNIFICATION_SCHEMA_URL = SCHEMA_BASE + "unification/2"

#: Statement-schema URL for a multi-source field-value disagreement (G2) of a
#: licence, or one whose sources have no typed claim; any other is
#: :data:`pitloom.core.claim.CONFLICT_SCHEMA`.
CONFLICT_SCHEMA_URL = SCHEMA_BASE + "conflict/1"
#: What the id of a ``conflict/2`` record is made of
#: (:func:`~pitloom.core.models.generate_spdx_id`): a count of its own.
CONFLICT_ID_PREFIX = "Annotation-conflict"

#: Statement-schema URL for what an enrichment run added (E1/E2).
ENRICHMENT_SCHEMA_URL = SCHEMA_BASE + "enrichment/2"

__all__ = [
    "ARTIFACT_METADATA_SCHEMA_URL",
    "CONFLICT_ID_PREFIX",
    "CONFLICT_SCHEMA_URL",
    "DEFAULT_SCHEMA_ID",
    "DEPLOYED_PACKAGE_SOURCE",
    "ENRICHMENT_SCHEMA_URL",
    "INSTALLED_DEPENDENCY_SOURCE",
    "PROVENANCE_COMMENT_PREFIX",
    "TRANSPARENT_SOURCES",
    "UNIFICATION_SCHEMA_URL",
    "VALID_PROVENANCE_DETAIL",
    "VALID_PROVENANCE_FORMATS",
    "ConflictCandidate",
    "PitloomV2Encoder",
    "ProvenanceEncoder",
    "annotation_fields_statement",
    "build_conflict_annotation",
    "build_conflict_record_annotation",
    "build_enrichment_annotation",
    "build_json_annotation",
    "build_provenance_annotation",
    "build_provenance_comment",
    "build_unification_annotation",
    "emit_provenance",
    "filter_high_signal",
    "is_license_concluded",
    "parse_provenance_value",
    "provenance_comment_line",
    "provenance_comment_parts",
    "resolve_encoder",
]

log = logging.getLogger(__name__)


def build_json_annotation(
    subject_spdx_id: str,
    statement: str,
    creation_info: spdx3.CreationInfo,
    annotation_spdx_id: str,
) -> spdx3.Annotation:
    """Build an ``application/json`` Annotation with the given id."""
    return spdx3.Annotation(
        spdxId=annotation_spdx_id,
        creationInfo=creation_info,
        annotationType=spdx3.AnnotationType.other,
        contentType="application/json",
        subject=subject_spdx_id,
        statement=statement,
    )


def build_unification_annotation(
    subject_spdx_id: str,
    criterion: str,
    unified_ids: list[str],
    fragments: list[str],
    creation_info: spdx3.CreationInfo,
    annotation_spdx_id: str,
) -> spdx3.Annotation:
    """Return an Annotation recording why fragment elements were unified (A1).

    The statement's key ``fragment`` holds the sorted list *fragments*: a
    statement key is singular even when it holds a list.
    """
    statement = {
        "schema": UNIFICATION_SCHEMA_URL,
        "kind": "unification",
        "criterion": criterion,
        # Canonical: RFC 8785 (JCS) canonicalizes JSON *object* member
        # order but not *array* order, so these sorts are load-bearing
        # for output determinism, not redundant with canonical_json().
        "unified": sorted(unified_ids),
        "fragment": sorted(fragments),
    }
    return build_json_annotation(
        subject_spdx_id, canonical_json(statement), creation_info, annotation_spdx_id
    )


def build_conflict_annotation(
    subject_spdx_id: str,
    field: str,
    candidates: list[ConflictCandidate],
    creation_info: spdx3.CreationInfo,
    annotation_spdx_id: str,
    *,
    escapes: StatementEscapes | None = None,
) -> spdx3.Annotation:
    """Return an Annotation recording multi-source disagreement (G2),
    display-escaped (a candidate's value and source are text read from the
    project, a distribution or a lock file) and noted in *escapes*."""
    statement = {
        "schema": CONFLICT_SCHEMA_URL,
        "kind": "conflict",
        "field": field,
        "candidates": candidates,
    }
    return build_json_annotation(
        subject_spdx_id,
        display_statement(statement).note_into(escapes, subject_spdx_id),
        creation_info,
        annotation_spdx_id,
    )


def build_conflict_record_annotation(
    subject_spdx_id: str,
    record: ConflictRecord,
    creation_info: spdx3.CreationInfo,
    annotation_spdx_id: str,
    *,
    escapes: StatementEscapes | None = None,
) -> spdx3.Annotation:
    """Return an Annotation holding *record* as its ``conflict/2`` statement
    (:func:`~pitloom.core.claim.conflict.conflict_statement`, which
    display-escapes each string, noted in *escapes*), in the order *record*
    has."""
    if escapes is not None and record_escaped(record):
        escapes.note(subject_spdx_id)
    return build_json_annotation(
        subject_spdx_id,
        canonical_json(conflict_statement(record)),
        creation_info,
        annotation_spdx_id,
    )


def build_enrichment_annotation(
    subject_spdx_id: str,
    added: Mapping[str, ClaimEntry],
    creation_info: spdx3.CreationInfo,
    annotation_spdx_id: str,
    *,
    escapes: StatementEscapes | None = None,
) -> spdx3.Annotation:
    """Return an Annotation recording what an enrichment run added (E1/E2),
    the claims of each field *added*, each with its value, as a ``fields``
    statement writes them (a list for several); display-escaped (text from
    a model card) and noted in *escapes*. Two fields shown alike once
    escaped are one, a list of the claims of both."""
    first: dict[str, str] = {}
    records: list[tuple[str, Any]] = []
    for field, entry in added.items():
        shown = escape_display_controls(escape_lone_surrogates(field))
        key = first.setdefault(shown, field)
        records.append((key, claim_entry_record(field, entry)))
    statement = {
        "schema": ENRICHMENT_SCHEMA_URL,
        "kind": "enrichment",
        "field": joined_records(records),
    }
    return build_json_annotation(
        subject_spdx_id,
        display_claims(statement, dict(added)).note_into(escapes, subject_spdx_id),
        creation_info,
        annotation_spdx_id,
    )


def _say_bad_outcomes(source_outcome: Sequence[SourceOutcome]) -> None:
    """One ``WARNING:`` for each source outcome that breaks a rule, said
    once: a library caller can put one in the public field, and it is
    written as given. The tests hold Pitloom's own writers to the rules."""
    for outcome in source_outcome:
        problems = outcome_problems(outcome)
        if problems:
            named = outcome.source.label or "-"
            rules = ", ".join(sorted({p.code for p in problems}))
            emit(
                log,
                CLAIM_INVALID_SOURCE_OUTCOME,
                logging.WARNING,
                once=f"source-outcome|{named}|{rules}",
                file=named,
                broken_rules=rules,
            )


# pylint: disable-next=too-many-arguments
def build_provenance_annotation(
    subject_spdx_id: str,
    provenance: dict[str, str],
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    encoder: ProvenanceEncoder | None = None,
    *,
    annotation_spdx_id: str | None = None,
    escapes: StatementEscapes | None = None,
    source_outcome: Sequence[SourceOutcome] = (),
) -> spdx3.Annotation | None:
    """Return an Annotation recording where each metadata field came from,
    and what happened at each source in *source_outcome*, with
    *annotation_spdx_id* (default: minted now); a display escape is noted
    in *escapes*, the collector of *subject_spdx_id*'s model. ``None`` with
    neither."""
    if not provenance and not source_outcome:
        return None

    _say_bad_outcomes(source_outcome)
    enc = encoder or resolve_encoder()

    try:
        return spdx3.Annotation(
            spdxId=annotation_spdx_id
            or generate_spdx_id("Annotation", doc_name=doc_name, doc_uuid=doc_uuid),
            creationInfo=creation_info,
            annotationType=spdx3.AnnotationType.other,
            contentType=enc.content_type,
            subject=subject_spdx_id,
            statement=encode_display(enc, provenance, source_outcome).note_into(
                escapes, subject_spdx_id
            ),
        )
    except ValueError as exc:
        # Every encoder, its content type and statement are Pitloom's own.
        raise InternalError(
            f"Invalid Annotation for provenance schema {enc.schema_id!r} "
            f"(content_type={enc.content_type!r}): {exc}"
        ) from exc


def _sound_entry(entry: str) -> str:
    """*entry* with each bad entry of ``agrees`` left out of its claims
    (:func:`~pitloom.core.agrees_left_out.kept_agrees`); a claim string with
    the class of its reason, said once when it had another or none
    (:func:`~pitloom.core.claim.text_edit.classed_claim_text`); any other
    entry as it is."""
    if isinstance(entry, ClaimText) and not isinstance(entry, ClaimEntry):
        classed, rules = classed_claim_text(entry)
        if rules:
            source = parse_claim_string(classed, field="").claim.source
            named = (source.label if source else "") or "-"
            emit(
                log,
                CLAIM_INVALID_REASON_CLASS,
                logging.WARNING,
                once=f"reason-class|{named}|{rules}",
                file=named,
                broken_rules=rules,
            )
        return classed
    if not isinstance(entry, ClaimEntry):
        return entry
    return ClaimEntry.of(tuple(kept_agrees(claim) for claim in entry.claims))


# pylint: disable-next=too-many-arguments
def emit_provenance(
    subject: spdx3.Element,
    provenance: dict[str, str],
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    annotation_spdx_id: str | None = None,
    escapes: StatementEscapes | None = None,
    source_outcome: Sequence[SourceOutcome] = (),
) -> spdx3.Annotation | None:
    """Write provenance for *subject* as an Annotation, a ``.comment``, or
    both; return the Annotation added, if any. *annotation_spdx_id* is an
    id minted earlier for it (default: minted now). *escapes* collects a
    statement's or comment's display escape for *subject*'s model (``None``:
    none). *source_outcome*: the outcomes of *subject*'s sources, written
    in either form at every detail level (``minimal`` drops none)."""
    config = provenance_config or ProvenanceConfig()
    provenance_format = config.format
    provenance_detail = config.detail
    # ProvenanceConfig refuses both when built (option-invalid).
    if provenance_format not in VALID_PROVENANCE_FORMATS:
        raise InternalError(f"unknown provenance format {provenance_format!r}")
    if provenance_detail not in VALID_PROVENANCE_DETAIL:
        raise InternalError(f"unknown provenance detail {provenance_detail!r}")

    # A library caller's entry may reach here as given.
    provenance = {field: _sound_entry(src) for field, src in provenance.items()}
    if provenance_detail == "minimal":
        provenance = filter_high_signal(provenance, of_dataset=is_dataset(subject))

    if not provenance and not source_outcome:
        return None

    _say_bad_outcomes(source_outcome)
    if provenance_format in ("comment", "both"):
        write_provenance_comment(subject, provenance, escapes, source_outcome)

    if provenance_format in ("annotation", "both"):
        annotation = build_provenance_annotation(
            subject_spdx_id=require_spdx_id(subject),
            provenance=provenance,
            creation_info=creation_info,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            encoder=encoder,
            annotation_spdx_id=annotation_spdx_id,
            escapes=escapes,
            source_outcome=source_outcome,
        )
        if annotation is not None:
            exporter.add_annotation(annotation)
        return annotation
    return None


def annotation_fields_statement(
    annotation: spdx3.Annotation,
) -> FieldsAnnotation | None:
    """The ``fields`` provenance statement of *annotation*, of either
    version (``fields/1`` of an earlier run, ``fields/2``), else ``None``:
    text that is no JSON, nests too deeply to read (a base may hold
    anything), or is another statement is no provenance of fields."""
    try:
        statement = json.loads(annotation.statement or "")
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    return fields_annotation(statement)
