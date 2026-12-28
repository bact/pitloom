# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""SPDX 3 enrichment fragment assembly for
:mod:`pitloom.assemble.spdx3.document`: what an enrichment run adds to a
model's SBOM, alone.

See also: :mod:`pitloom.assemble.spdx3._document_model` (the model's own
SBOM, and the identity both share) and
:mod:`pitloom.assemble.spdx3.document`, the public entry point that
re-exports :func:`build_enrichment_fragment`.
"""

from __future__ import annotations

import logging

from pitloom.assemble.spdx3._ai_licence import add_card_license
from pitloom.assemble.spdx3._ai_weight_match import fragment_lineage
from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3._document_finish import finish_built_document
from pitloom.assemble.spdx3._document_model import _ai_model_identity
from pitloom.assemble.spdx3._given_provenance import with_model_claims
from pitloom.assemble.spdx3.ai import _LineageContext, finish_display_text
from pitloom.assemble.spdx3.creation_info import (
    build_creation_info,
    build_enrichment_elements,
)
from pitloom.assemble.spdx3.dataset import add_datasets_for_model
from pitloom.assemble.spdx3.provenance import (
    build_enrichment_annotation,
    build_provenance_annotation,
)
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.annotation_id import annotation_id
from pitloom.core.base_model_caller import with_caller_bases
from pitloom.core.creation import CreationMetadata
from pitloom.core.models import _clear_doc_counters, compute_doc_uuid
from pitloom.enrich.base import EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license_ungraded import is_ungraded
from pitloom.id_registry import IdRegistry
from pitloom.messages import emit
from pitloom.messages.model_fields_unrecordable import (
    FIELD_NOT_RECORDABLE_FRAGMENT,
    FRAGMENT_DATASET_FILL_LINES,
)

log = logging.getLogger(__name__)


# pylint: disable-next=too-many-arguments,too-many-locals
def build_enrichment_fragment(
    model: AiModelMetadata,
    enrichment_results: list[EnrichmentResult],
    creation_metadata: CreationMetadata | None = None,
    *,
    entity_spdx_id: str | None = None,
    base_doc_identity: tuple[str, str] | None = None,
    registry: IdRegistry | None = None,
    model_sha256: str | None = None,
) -> Spdx3JsonExporter:
    """Assemble a standalone enrichment-only SPDX 3 fragment.

    Contains only what an enrichment run adds -- N3 CreationInfo(s)/Tool(s),
    any newly-created dataset elements, and the E1/E2 "enrichment" Annotation
    -- against the exact ``ai_AIPackage`` spdxId the intended base document
    would assign for the same model (see :func:`_ai_model_identity`). No
    ``ai_AIPackage`` of the model, ``software_Sbom``, or ``SpdxDocument`` element is
    included: this is a bare ``@graph`` fragment meant for
    ``merge_fragments()``, matching the wrapper-free shape
    ``working-docs/design/sbom-fragments/README.md`` documents and
    :mod:`pitloom.loom` already produces.

    ``entity_spdx_id``/``base_doc_identity``/``registry``, and
    ``model_sha256`` as its ``sha256``, are forwarded to
    :func:`_ai_model_identity` -- see that function's docstring for when
    each applies. Without either, this defaults to the single-model
    identity (correct when the fragment is meant to merge into a
    ``build_model()``-produced base document, e.g. from ``loom model``);
    pass ``base_doc_identity`` when the base document instead comes from
    ``generate_project_sbom()``/the Hatchling build hook, since those use
    a *different*, project-derived identity scheme for the same model's
    ``ai_AIPackage`` -- referencing the wrong one produces a fragment
    whose ``Annotation.subject``/dataset ``Relationship.from`` point at an
    id that does not exist in the merged result.

    Every element this function mints (CreationInfo(s), Tool(s), Agent(s),
    any new dataset package, the Annotation) is built under its own
    ``doc_uuid``, deliberately distinct from the base document's --
    ``generate_spdx_id``'s per-prefix counters are purely
    sequential-by-call-order within a single build, so reusing the base
    document's ``doc_uuid`` here would risk an accidental id collision
    with an unrelated base-document element once merged (e.g. this
    fragment's lone "enrichment" Annotation landing on ``Annotation-enrichment-1``
    while the base document's own first annotation is something else
    entirely) -- ``merge_fragments()`` would then treat them as "the same
    element, conflicting content" and silently drop one, exactly the
    failure this separate namespace avoids. ``ai_package_spdx_id`` is an
    exception: it is a *reference* to an element that already lives in
    the base document's namespace, so it keeps using the base identity. A
    base model's package has an id of the fragment's, which the merge
    resolves (:mod:`pitloom.assemble.spdx3._ai_base_model_amend`).
    ``merge_fragments()`` unifies ``Agent``/``Tool`` elements by
    structural equality (same name/type) when spdxIds don't match, so this
    fragment's own freshly-minted "Pitloom" Agent still collapses into the
    base document's real one after merge -- N3's "same createdBy identity"
    requirement (see :func:`build_enrichment_creation_info`) holds even
    though the ids themselves differ pre-merge.
    """
    model = with_caller_bases(*with_model_claims([model]))
    doc_name, _, ai_package_spdx_id = _ai_model_identity(
        model,
        doc_identity=base_doc_identity,
        entity_spdx_id=entity_spdx_id,
        registry=registry,
        sha256=model_sha256,
    )
    # Two models of one project have two package ids; two files of one name
    # can have one, from a registry: each fragment has ids of its own.
    seed = None if base_doc_identity is None else ai_package_spdx_id
    if model_sha256 is not None:
        seed = f"{ai_package_spdx_id} model-sha256:{model_sha256}"
    doc_uuid = compute_doc_uuid(
        name=f"{doc_name}-enrichment",
        version=model.version or "unknown",
        dependencies=[],
        merkle_root=None,
        identity_seed=seed,
    )
    _clear_doc_counters(doc_uuid)

    exporter = Spdx3JsonExporter()
    spdx_ci, agents, tools = build_creation_info(
        creation_metadata or CreationMetadata(), doc_name, doc_uuid
    )
    exporter.add_creation_info(spdx_ci)
    for agent in agents:
        exporter.add_agent(agent)
    for tool in tools:
        exporter.object_set.add(tool)

    dataset_creation_info, annotation_groups = build_enrichment_elements(
        enrichment_results, spdx_ci, doc_name, doc_uuid, exporter
    )
    # A location filled into a dataset the base SBOM already holds: this
    # fragment has no element of that dataset to carry it.
    for name in dict.fromkeys(
        name for result in enrichment_results for name in result.filled_datasets
    ):
        emit(
            log,
            FIELD_NOT_RECORDABLE_FRAGMENT,
            logging.WARNING,
            line=FRAGMENT_DATASET_FILL_LINES,
            dataset=name,
        )

    escapes = StatementEscapes()
    new_datasets = [
        dataset_ref
        for dataset_ref in model.datasets
        if dataset_ref.metadata.name in dataset_creation_info
    ]

    fragment_context = _LineageContext(
        creation_info=spdx_ci,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        fragment=True,
    )
    related = fragment_lineage(
        model,
        enrichment_results,
        ai_package_spdx_id,
        fragment_context,
        escapes,
    )
    if new_datasets:
        related += add_datasets_for_model(
            ai_package_spdx_id=ai_package_spdx_id,
            ai_model=model,
            datasets=new_datasets,
            creation_info=spdx_ci,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            dataset_creation_info=dataset_creation_info,
            escapes=escapes,
        )

    for enrich_ci, added in annotation_groups:
        exporter.add_annotation(
            build_enrichment_annotation(
                subject_spdx_id=ai_package_spdx_id,
                added=added,
                creation_info=enrich_ci,
                annotation_spdx_id=annotation_id(
                    "enrichment", doc_name=doc_name, doc_uuid=doc_uuid
                ),
                escapes=escapes,
            )
        )
    related += add_card_license(
        model,
        enrichment_results,
        (ai_package_spdx_id, model.resolve_name()[0]),
        ((spdx_ci, doc_name, doc_uuid), exporter),
        escapes,
    )
    # The base SBOM has the outcomes of the model's own read; this one is of
    # the record just added.
    ungraded = build_provenance_annotation(
        ai_package_spdx_id,
        {},
        spdx_ci,
        doc_name,
        doc_uuid,
        source_outcome=[one for one in model.source_outcome if is_ungraded(one)],
    )
    if ungraded is not None:
        exporter.add_annotation(ungraded)
    finish_display_text(model, related, escapes=escapes)
    finish_built_document(exporter)

    return exporter
