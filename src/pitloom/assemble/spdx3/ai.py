# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""AI model package and relationship creation for SPDX 3 SBOM documents.

See also:
- :mod:`pitloom.assemble.spdx3._ai_package` for AIPackage node construction.
- :mod:`pitloom.assemble.spdx3._ai_registry_hits` for each model's ID
  registry lookup (re-exported here).
"""

from __future__ import annotations

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model import _add_base_model_lineage
from pitloom.assemble.spdx3._ai_base_model_identity import name_key
from pitloom.assemble.spdx3._ai_conflicts import add_base_model_conflicts
from pitloom.assemble.spdx3._ai_member_files import add_member_files
from pitloom.assemble.spdx3._ai_originators import add_model_originators
from pitloom.assemble.spdx3._ai_package import (
    _SAFETY_RISK_VALUES,
    _add_external_identifiers_and_refs,
    _build_ai_package,
    _emit_source_metadata,
    _LineageContext,
    _should_preserve_metadata,
    _source_metadata_blob,
    finish_ai_package,
    finish_display_text,
    mint_model_id,
    package_provenance,
)
from pitloom.assemble.spdx3._ai_registry_hits import (
    ModelHits,
    lookup_model_id,
    model_lookup_key,
    of_model_file,
    resolve_ai_model_entity_hits,
)
from pitloom.assemble.spdx3._ai_variants import add_variant_relationships
from pitloom.assemble.spdx3._ai_weight_match import add_weight_matches
from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3.creation_info import build_enrichment_elements
from pitloom.assemble.spdx3.dataset import add_datasets_for_model
from pitloom.assemble.spdx3.deps_license import add_license_relationships
from pitloom.assemble.spdx3.provenance import (
    ProvenanceEncoder,
    build_enrichment_annotation,
    emit_provenance,
)
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.annotation_id import annotation_id
from pitloom.core.models import build_relationship
from pitloom.core.provenance import ProvenanceConfig
from pitloom.enrich.base import EnrichmentResult
from pitloom.export.hashes import file_digests_of
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

__all__ = [
    "ModelHits",
    "_LineageContext",
    "_SAFETY_RISK_VALUES",
    "_add_base_model_lineage",
    "_add_external_identifiers_and_refs",
    "_build_ai_package",
    "_emit_source_metadata",
    "_should_preserve_metadata",
    "_source_metadata_blob",
    "add_ai_models",
    "add_model_license",
    "finish_ai_package",
    "finish_display_text",
    "lookup_model_id",
    "model_lookup_key",
    "resolve_ai_model_entity_hits",
]


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def add_model_license(
    ai_model: AiModelMetadata,
    package_spdx_id: str,
    default_source: str,
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
    config: ProvenanceConfig | None,
    encoder: ProvenanceEncoder | None,
    *,
    escapes: StatementEscapes | None = None,
) -> list[tuple[str, spdx3.Element]]:
    """Build the element of each licence *ai_model* states and its declared
    or concluded relationship; return them, labelled for
    :func:`finish_ai_package`
    (:func:`~pitloom.assemble.spdx3.deps_license.add_license_relationships`).
    *doc* is the creation info, document name and uuid; *default_source*
    is the provenance when the model records none; *escapes* is the
    model's collector."""
    if not ai_model.license:
        return []
    further = ai_model.further_licenses.texts if ai_model.further_licenses else ()
    return [
        labelled
        for licence in (ai_model.license, *further)
        for labelled in add_license_relationships(
            licence,
            package_spdx_id,
            ai_model.provenance.get("license", default_source),
            doc,
            exporter,
            config,
            encoder,
            escapes=escapes,
        )
    ]


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _add_ai_model_file_relationships(
    ai_model: AiModelMetadata,
    ai_pkg_id: str,
    file_spdx_ids: dict[str, str],
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
) -> None:
    """Build contains and hasDataFile relationships for model files."""
    model_file_id = of_model_file(ai_model, file_spdx_ids)
    if not model_file_id:
        return

    rel_contains_file = build_relationship(
        from_id=ai_pkg_id,
        to_ids=[model_file_id],
        rel_type=spdx3.RelationshipType.contains,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        creation_info=creation_info,
    )
    if rel_contains_file:
        exporter.add_relationship(rel_contains_file)

    for usage in ai_model.usage_files:
        usage_file_id = file_spdx_ids.get(usage.distribution_path)
        if usage_file_id:
            rel_usage = build_relationship(
                from_id=usage_file_id,
                to_ids=[model_file_id],
                rel_type=spdx3.RelationshipType.hasDataFile,
                doc_name=doc_name,
                doc_uuid=doc_uuid,
                creation_info=creation_info,
                rel_class=spdx3.LifecycleScopedRelationship,
                scope=spdx3.LifecycleScopeType.runtime,
                comment=usage.access.value,
            )
            if rel_usage:
                exporter.add_relationship(rel_usage)


# pylint: disable-next=too-many-arguments,too-many-positional-arguments,too-many-locals
def _add_single_ai_model(
    ai_model: AiModelMetadata,
    model_enrichment_results: list[EnrichmentResult],
    main_package_spdx_id: str,
    file_spdx_ids: dict[str, str],
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    model_spdx_id: str,
    config: ProvenanceConfig,
    encoder: ProvenanceEncoder | None,
    lineage_ctx: _LineageContext,
) -> str:
    """Assemble elements and relationships for a single AI model; return
    its package's spdxId.

    *model_spdx_id* is the package's id, settled by
    :func:`add_ai_models`. The package's ``verifiedUsing`` is the SHA-256 and
    SHA-512 of the model's own ``software_File`` in the document, when it
    has one (new ``Hash`` elements, never shared with the file's)."""
    file_id = of_model_file(ai_model, file_spdx_ids)
    ai_pkg = _build_ai_package(
        ai_model,
        creation_info,
        doc_name,
        doc_uuid,
        entity_spdx_id=model_spdx_id,
        digest=(
            None
            if file_id is None
            else file_digests_of(exporter.object_set.find_by_id(file_id))
        ),
    )
    exporter.add_package(ai_pkg)
    ai_pkg_id = require_spdx_id(ai_pkg)
    related = _add_base_model_lineage(ai_pkg, ai_model, lineage_ctx)
    related += add_model_originators(
        ai_pkg, ai_model, (creation_info, doc_name, doc_uuid), exporter
    )
    escapes = StatementEscapes()
    own_key = name_key(ai_pkg)
    related += add_weight_matches(ai_pkg_id, own_key, ai_model, lineage_ctx)
    provenance = add_base_model_conflicts(
        ai_pkg_id,
        own_key,
        ai_model,
        lineage_ctx,
        package_provenance(ai_model),
        escapes=escapes,
    )

    emit_provenance(
        subject=ai_pkg,
        provenance=provenance,
        creation_info=creation_info,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=config,
        encoder=encoder,
        escapes=escapes,
        source_outcome=ai_model.source_outcome,
    )
    _emit_source_metadata(
        ai_model,
        ai_pkg,
        file_spdx_ids,
        config.preserve_source_metadata,
        config.max_source_metadata_bytes,
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
    )

    dataset_creation_info, annotation_groups = build_enrichment_elements(
        model_enrichment_results, creation_info, doc_name, doc_uuid, exporter
    )

    if ai_model.datasets:
        related += add_datasets_for_model(
            ai_package_spdx_id=ai_pkg_id,
            ai_model=ai_model,
            datasets=ai_model.datasets,
            creation_info=creation_info,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            provenance_config=config,
            encoder=encoder,
            dataset_creation_info=dataset_creation_info,
            escapes=escapes,
        )

    for enrich_ci, added in annotation_groups:
        exporter.add_annotation(
            build_enrichment_annotation(
                subject_spdx_id=ai_pkg_id,
                added=added,
                creation_info=enrich_ci,
                annotation_spdx_id=annotation_id(
                    "enrichment", doc_name=doc_name, doc_uuid=doc_uuid
                ),
                escapes=escapes,
            )
        )
    related += add_model_license(
        ai_model,
        ai_pkg_id,
        "Source: model file / Hugging Face Hub",
        (creation_info, doc_name, doc_uuid),
        exporter,
        config,
        encoder,
        escapes=escapes,
    )
    finish_ai_package(ai_pkg, ai_model, related, escapes=escapes)

    rel = build_relationship(
        from_id=main_package_spdx_id,
        to_ids=[ai_pkg_id],
        rel_type=spdx3.RelationshipType.contains,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        creation_info=creation_info,
    )
    if rel:
        exporter.add_relationship(rel)

    _add_ai_model_file_relationships(
        ai_model,
        ai_pkg_id,
        file_spdx_ids,
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
    )
    add_member_files(
        ai_model,
        ai_pkg_id,
        file_spdx_ids,
        (creation_info, doc_name, doc_uuid),
        exporter,
        mint=False,  # a distribution's files only: never claim one it lacks
    )
    return ai_pkg_id


# pylint: disable-next=too-many-arguments,too-many-locals,too-many-positional-arguments
def add_ai_models(
    ai_models: list[AiModelMetadata],
    main_package_spdx_id: str,
    file_spdx_ids: dict[str, str],
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    resolved_entity_ids: list[str | None] | None = None,
    *,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    enrichment_results_by_model: list[list[EnrichmentResult]] | None = None,
) -> list[str]:
    """Build ``ai_AIPackage`` and ``contains`` relationship elements for AI
    models, and a ``hasVariant`` from a primary to each of its variants
    (:mod:`pitloom.assemble.spdx3._ai_variants`); return each package's
    spdxId, in *ai_models* order.

    *resolved_entity_ids*, when given, is one pre-resolved registry hit
    (or ``None``) per ``ai_models`` element, same order -- see
    :func:`resolve_ai_model_entity_hits`. A missing or ``None`` entry is a
    miss: a fresh id is minted.
    """
    config = provenance_config or ProvenanceConfig()
    lineage_ctx = _LineageContext(
        creation_info=creation_info,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
    )
    hits = resolved_entity_ids or []
    # Before any base model's stub: the first id of a name is a described
    # model's, the one an enrichment fragment of that model names.
    model_ids = [
        (hits[index] if index < len(hits) else None)
        or mint_model_id(ai_model, doc_name, doc_uuid)
        for index, ai_model in enumerate(ai_models)
    ]
    ids: list[str] = []
    for index, ai_model in enumerate(ai_models):
        model_enrichment_results = (
            enrichment_results_by_model[index]
            if enrichment_results_by_model and index < len(enrichment_results_by_model)
            else []
        )
        ids.append(
            _add_single_ai_model(
                ai_model,
                model_enrichment_results,
                main_package_spdx_id,
                file_spdx_ids,
                creation_info,
                doc_name,
                doc_uuid,
                exporter,
                model_ids[index],
                config,
                encoder,
                lineage_ctx,
            )
        )
    add_variant_relationships(
        ai_models, ids, (creation_info, doc_name, doc_uuid), exporter
    )
    return ids
