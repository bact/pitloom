# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""SPDX 3 single-model document assembly for
:mod:`pitloom.assemble.spdx3.document`.

See also: :mod:`pitloom.assemble.spdx3.document`, the public entry point
that re-exports :func:`build_enrichment_fragment` and :func:`build_model`.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model import name_key
from pitloom.assemble.spdx3._ai_member_files import add_member_files
from pitloom.assemble.spdx3._ai_originators import add_model_originators
from pitloom.assemble.spdx3._ai_package import package_provenance
from pitloom.assemble.spdx3._ai_weight_match import (
    add_weight_matches,
    fragment_lineage,
)
from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3._document_finish import finish_built_document
from pitloom.assemble.spdx3._licensing_profiles import apply_licensing_profiles
from pitloom.assemble.spdx3._reserved_ids import model_dataset_keys, reserve_held_ids
from pitloom.assemble.spdx3._run_record import add_run_record
from pitloom.assemble.spdx3.ai import (
    _add_base_model_lineage,
    _build_ai_package,
    _emit_source_metadata,
    _LineageContext,
    add_model_license,
    finish_ai_package,
    finish_display_text,
)
from pitloom.assemble.spdx3.creation_info import (
    build_creation_info,
    build_enrichment_elements,
)
from pitloom.assemble.spdx3.dataset import add_datasets_for_model
from pitloom.assemble.spdx3.provenance import (
    ProvenanceEncoder,
    build_enrichment_annotation,
    emit_provenance,
    resolve_encoder,
)
from pitloom.assemble.spdx3.provenance_git import add_model_git_state
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.creation import CreationMetadata
from pitloom.core.file_hash import HexDigests
from pitloom.core.git_state import GitState
from pitloom.core.models import _clear_doc_counters, compute_doc_uuid, generate_spdx_id
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.run_settings import RunSettings, model_readers_in_force
from pitloom.enrich.base import EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.id_registry import (
    AI_PACKAGE_TYPE,
    IdRegistry,
    IdRegistrySession,
    model_name_key,
)
from pitloom.messages import emit
from pitloom.messages.model_fields_unrecordable import (
    FIELD_NOT_RECORDABLE_FRAGMENT,
    FRAGMENT_DATASET_FILL_LINES,
)

log = logging.getLogger(__name__)


def _unlooked_keys(model: AiModelMetadata) -> tuple[tuple[str, str], ...]:
    """The keys whose held id is *model*'s own document's (never reserved):
    its model card datasets' and its name
    (:func:`~pitloom.id_registry.keys.model_name_key`), which ``id import``
    keys a ``loom model`` SBOM's model by (it has no file of the model's
    SHA-256) and a
    model inside the registry root is never looked up by: minted with no
    lookup, as the deployed main package is."""
    name = model.resolve_name()[0]
    return (*model_dataset_keys((model,)), (AI_PACKAGE_TYPE, model_name_key(name)))


def _start_doc_ids(
    doc_name: str,
    doc_uuid: str,
    registry: IdRegistry | None,
    unlooked: tuple[tuple[str, str], ...],
) -> None:
    """Clear (*doc_name*, *doc_uuid*)'s id counters, then reserve the ids
    *registry* holds there but under *unlooked*
    (:func:`~pitloom.assemble.spdx3._reserved_ids.reserve_held_ids`)."""
    _clear_doc_counters(doc_uuid)
    reserve_held_ids(doc_name, doc_uuid, IdRegistrySession(registry), unlooked=unlooked)


def _ai_model_identity(
    model: AiModelMetadata,
    *,
    doc_identity: tuple[str, str] | None = None,
    entity_spdx_id: str | None = None,
    registry: IdRegistry | None = None,
) -> tuple[str, str, str]:
    """Compute ``(doc_name, doc_uuid, ai_package_spdx_id)`` for a model file.

    By default, deterministic from the model's own name/version/format --
    identical to whatever :func:`build_model` computes for the same model
    when it stands alone as a single-model document, and to what
    :func:`~pitloom.assemble.spdx3.ai._build_ai_package` assigns as the
    ``ai_AIPackage`` spdxId in that case. Shared so a standalone
    enrichment fragment (:func:`build_enrichment_fragment`) always
    references the exact same subject id a full model SBOM would, letting
    the two merge cleanly.

    ``doc_identity``, when given, overrides ``(doc_name, doc_uuid)`` --
    e.g. a *project's* own identity (see
    :func:`~pitloom.assemble.enrich_model`'s ``project_target``
    parameter), for a model that will be embedded in a project-level
    document (``generate_project_sbom()``/the Hatchling build hook) rather
    than standing alone. The single-model and project-level identity
    schemes are **not interchangeable** -- a project-level document's
    ``doc_uuid`` is derived from the *project's* name/version/dependencies/
    Merkle root, not the model's, so a fragment built with the wrong one
    references an id that does not exist in the intended base document.

    ``entity_spdx_id``, when given, overrides the computed
    ``ai_package_spdx_id`` entirely -- e.g. one already resolved from an
    :class:`~pitloom.id_registry.IdRegistry`, matching what the base document
    (generated separately, with the same registry) will use.

    Clears the resolved ``doc_uuid``'s id counters immediately before
    minting ``ai_package_spdx_id`` (skipped when ``entity_spdx_id`` makes
    that unnecessary) -- ``generate_spdx_id``'s per-prefix counters are a
    process-wide side effect, so without this, a second call for the same
    model/project in the same process (e.g. an ``enrich_model()`` call
    followed by a ``generate_model_sbom()`` call, or simply two
    ``enrich_model()`` calls in a row) would silently mint a *different*,
    stale-incremented id instead of the deterministic first one. Callers
    that build a full document (:func:`build_model`) already re-clear
    right after calling this, so this is a safe no-op for them; callers
    that only need the identity tuple (:func:`build_enrichment_fragment`)
    depend on this clear to get the correct, reproducible id. The mint skips
    the ids *registry* holds, as the base document's does
    (:func:`_start_doc_ids`; for a project's *doc_identity*, the project's
    model keys are not this document's own).
    """
    pkg_name, _ = model.resolve_name()
    if doc_identity is not None:
        doc_name, doc_uuid = doc_identity
    else:
        doc_name = pkg_name
        doc_uuid = compute_doc_uuid(
            name=doc_name,
            version=model.version or "unknown",
            dependencies=[],
            merkle_root=None,
        )
    if entity_spdx_id is not None:
        return doc_name, doc_uuid, entity_spdx_id
    unlooked = _unlooked_keys(model) if doc_identity is None else ()
    _start_doc_ids(doc_name, doc_uuid, registry, unlooked)
    ai_package_spdx_id = generate_spdx_id(
        f"AIPackage-{pkg_name}", doc_name=doc_name, doc_uuid=doc_uuid
    )
    return doc_name, doc_uuid, ai_package_spdx_id


# pylint: disable-next=too-many-locals
def build_enrichment_fragment(
    model: AiModelMetadata,
    enrichment_results: list[EnrichmentResult],
    creation_metadata: CreationMetadata | None = None,
    *,
    entity_spdx_id: str | None = None,
    base_doc_identity: tuple[str, str] | None = None,
    registry: IdRegistry | None = None,
) -> Spdx3JsonExporter:
    """Assemble a standalone enrichment-only SPDX 3 fragment.

    Contains only what an enrichment run adds -- N3 CreationInfo(s)/Tool(s),
    any newly-created dataset elements, and the E1/E2 "enrichment" Annotation
    -- against the exact ``ai_AIPackage`` spdxId the intended base document
    would assign for the same model (see :func:`_ai_model_identity`). No
    ``ai_AIPackage``, ``software_Sbom``, or ``SpdxDocument`` element is
    included: this is a bare ``@graph`` fragment meant for
    ``merge_fragments()``, matching the wrapper-free shape
    ``working-docs/design/sbom-fragments/README.md`` documents and
    :mod:`pitloom.loom` already produces.

    ``entity_spdx_id``/``base_doc_identity``/``registry`` are forwarded to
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
    fragment's lone "enrichment" Annotation landing on ``Annotation-1``
    while the base document's own first annotation is something else
    entirely) -- ``merge_fragments()`` would then treat them as "the same
    element, conflicting content" and silently drop one, exactly the
    failure this separate namespace avoids. ``ai_package_spdx_id`` is the
    one exception: it is a *reference* to an element that already lives in
    the base document's namespace, so only it keeps using the base
    identity. ``merge_fragments()`` unifies ``Agent``/``Tool`` elements by
    structural equality (same name/type) when spdxIds don't match, so this
    fragment's own freshly-minted "Pitloom" Agent still collapses into the
    base document's real one after merge -- N3's "same createdBy identity"
    requirement (see :func:`build_enrichment_creation_info`) holds even
    though the ids themselves differ pre-merge.
    """
    doc_name, _base_doc_uuid, ai_package_spdx_id = _ai_model_identity(
        model,
        doc_identity=base_doc_identity,
        entity_spdx_id=entity_spdx_id,
        registry=registry,
    )
    doc_uuid = compute_doc_uuid(
        name=f"{doc_name}-enrichment",
        version=model.version or "unknown",
        dependencies=[],
        merkle_root=None,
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
    related = fragment_lineage(
        model,
        enrichment_results,
        ai_package_spdx_id,
        _LineageContext(
            creation_info=spdx_ci,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            exporter=exporter,
        ),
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

    for enrich_ci, changes in annotation_groups:
        exporter.add_annotation(
            build_enrichment_annotation(
                subject_spdx_id=ai_package_spdx_id,
                changes=changes,
                creation_info=enrich_ci,
                annotation_spdx_id=generate_spdx_id(
                    "Annotation", doc_name=doc_name, doc_uuid=doc_uuid
                ),
                escapes=escapes,
            )
        )
    finish_display_text(model, related, escapes=escapes)
    finish_built_document(exporter)

    return exporter


# pylint: disable-next=too-many-locals,too-many-arguments
def build_model(
    model: AiModelMetadata,
    creation_metadata: CreationMetadata,
    *,
    entity_spdx_id: str | None = None,
    registry: IdRegistry | None = None,
    provenance: ProvenanceConfig | None = None,
    enrichment_results: list[EnrichmentResult] | None = None,
    digest: HexDigests | None = None,
    run_settings: RunSettings | None = None,
    git_state: GitState | None = None,
    asked: Mapping[str, str] | None = None,
) -> Spdx3JsonExporter:
    """Assemble a standalone SPDX 3 SBOM for a single AI model file, with
    the run record of *run_settings* last (default: every default in
    force, the model readers as the route's gate has them).

    *entity_spdx_id* is the model's *registry* hit, if any. Every id
    *registry* holds for a looked-up type is reserved
    (:func:`~pitloom.assemble.spdx3._reserved_ids.reserve_held_ids`), as
    for a project, except the document's own (:func:`_unlooked_keys`).
    *digest*, the model file's SHA-256 and SHA-512 when known, is the
    package's ``verifiedUsing``. *git_state* is written on the model;
    *asked* is the run record's for a target with none."""
    prov_cfg = provenance or ProvenanceConfig()
    encoder: ProvenanceEncoder = resolve_encoder(prov_cfg.schema)

    exporter = Spdx3JsonExporter()
    doc_name, doc_uuid, _ = _ai_model_identity(model)
    _start_doc_ids(doc_name, doc_uuid, registry, _unlooked_keys(model))

    spdx_ci, agents, tools = build_creation_info(creation_metadata, doc_name, doc_uuid)

    exporter.add_creation_info(spdx_ci)
    for agent in agents:
        exporter.add_agent(agent)
    for tool in tools:
        exporter.object_set.add(tool)

    ai_pkg = _build_ai_package(model, spdx_ci, doc_name, doc_uuid, digest=digest)
    if entity_spdx_id is not None:
        ai_pkg.spdxId = entity_spdx_id
    exporter.add_package(ai_pkg)
    lineage_ctx = _LineageContext(
        creation_info=spdx_ci,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
    )
    related = _add_base_model_lineage(ai_pkg, model, lineage_ctx)
    related += add_model_originators(
        ai_pkg, model, (spdx_ci, doc_name, doc_uuid), exporter
    )
    escapes = StatementEscapes()
    related += add_weight_matches(
        require_spdx_id(ai_pkg), name_key(ai_pkg), model, lineage_ctx, escapes=escapes
    )
    emit_provenance(
        subject=ai_pkg,
        provenance=package_provenance(model),
        creation_info=spdx_ci,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=prov_cfg,
        encoder=encoder,
        escapes=escapes,
        source_outcome=model.source_outcome,
    )
    _emit_source_metadata(
        model,
        ai_pkg,
        {},
        prov_cfg.preserve_source_metadata,
        prov_cfg.max_source_metadata_bytes,
        spdx_ci,
        doc_name,
        doc_uuid,
        exporter,
    )

    # N3 / E1 / E2: an enrichment run's newly-created dataset elements get
    # their own CreationInfo (N3); every changed field -- new datasets and
    # fields filled in place on the AI package itself -- becomes one entry
    # in an "enrichment" Annotation on the AI package (E1/E2), one per
    # source, each using that source's own CreationInfo (see
    # build_enrichment_elements()'s docstring for why -- the Annotation is
    # the only place an existing element's field-fill provenance can live,
    # so it must carry the enrichment tool/timestamp, not the document's).
    # See build_enrichment_creation_info()'s docstring for why N3 only
    # covers new elements, not in-place field fills.
    dataset_creation_info, annotation_groups = build_enrichment_elements(
        enrichment_results or [], spdx_ci, doc_name, doc_uuid, exporter
    )

    if model.datasets:
        related += add_datasets_for_model(
            ai_package_spdx_id=require_spdx_id(ai_pkg),
            ai_model=model,
            datasets=model.datasets,
            creation_info=spdx_ci,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            provenance_config=prov_cfg,
            encoder=encoder,
            dataset_creation_info=dataset_creation_info,
            escapes=escapes,
        )

    for enrich_ci, changes in annotation_groups:
        exporter.add_annotation(
            build_enrichment_annotation(
                subject_spdx_id=require_spdx_id(ai_pkg),
                changes=changes,
                creation_info=enrich_ci,
                annotation_spdx_id=generate_spdx_id(
                    "Annotation", doc_name=doc_name, doc_uuid=doc_uuid
                ),
                escapes=escapes,
            )
        )
    related += add_model_license(
        model,
        require_spdx_id(ai_pkg),
        "Source: AI model metadata",
        (spdx_ci, doc_name, doc_uuid),
        exporter,
        prov_cfg,
        encoder,
        escapes=escapes,
    )
    add_member_files(
        model,
        require_spdx_id(ai_pkg),
        {},  # the model is the subject: its files are minted
        (spdx_ci, doc_name, doc_uuid),
        exporter,
        mint=True,
    )
    finish_ai_package(ai_pkg, model, related, escapes=escapes)

    sbom = spdx3.software_Sbom(
        spdxId=generate_spdx_id("Sbom", doc_name=doc_name, doc_uuid=doc_uuid),
        creationInfo=spdx_ci,
        rootElement=[ai_pkg.spdxId],
    )
    sbom.software_sbomType = [spdx3.software_SbomType.analyzed]

    spdx_doc = spdx3.SpdxDocument(
        spdxId=generate_spdx_id("SpdxDocument", doc_name=doc_name, doc_uuid=doc_uuid),
        creationInfo=spdx_ci,
        rootElement=[sbom.spdxId],
    )
    spdx_doc.profileConformance = [
        spdx3.ProfileIdentifierType.core,
        spdx3.ProfileIdentifierType.software,
        spdx3.ProfileIdentifierType.ai,
    ]
    if model.datasets:
        spdx_doc.profileConformance.append(spdx3.ProfileIdentifierType.dataset)
    apply_licensing_profiles(spdx_doc, exporter.object_set.objects)

    exporter.add_document(spdx_doc)
    exporter.add_sbom(sbom)
    if git_state is not None:
        asked = add_model_git_state(
            ai_pkg, git_state, (spdx_ci, doc_name, doc_uuid), exporter, prov_cfg
        )
    add_run_record(
        exporter,
        require_spdx_id(spdx_doc),
        spdx_ci,
        doc_name,
        doc_uuid,
        run_settings or RunSettings(model_readers=model_readers_in_force()),
        asked=asked,
    )
    finish_built_document(exporter)

    return exporter
