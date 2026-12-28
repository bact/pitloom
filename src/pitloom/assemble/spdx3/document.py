# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""SPDX 3 document assembly for Python projects.

Public entry point / facade: the project-SBOM assembly (:func:`build`) lives
here; the main package and creation objects, file-element assembly,
single-model assembly, deployed-environment assembly, and locked-dependency
handling are split into
:mod:`pitloom.assemble.spdx3._document_main_package`,
:mod:`pitloom.assemble.spdx3._document_files`,
:mod:`pitloom.assemble.spdx3._document_model`,
:mod:`pitloom.assemble.spdx3._document_enrichment`,
:mod:`pitloom.assemble.spdx3._document_deployed`, and
:mod:`pitloom.assemble.spdx3._document_locked_deps` respectively, and the names
in ``__all__`` are re-exported below, so each is importable from this module.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_batches import ModelBatches, settled_model_ids
from pitloom.assemble.spdx3._archive_hash import add_archive_hash
from pitloom.assemble.spdx3._dep_conflicts import attach_dependency_conflicts
from pitloom.assemble.spdx3._dep_groups import project_dependencies
from pitloom.assemble.spdx3._dep_name import named_dependencies
from pitloom.assemble.spdx3._document_conflicts import attach_metadata_field_conflicts
from pitloom.assemble.spdx3._document_deployed import build_deployed
from pitloom.assemble.spdx3._document_enrichment import build_enrichment_fragment
from pitloom.assemble.spdx3._document_file_hits import resolve_file_hits
from pitloom.assemble.spdx3._document_files import (
    _add_package_files,
    _emit_file_header_metadata,
)
from pitloom.assemble.spdx3._document_finish import finish_built_document
from pitloom.assemble.spdx3._document_lfs import report_lfs_pointers
from pitloom.assemble.spdx3._document_locked_deps import (
    _dedup_and_locked_versions,
    _deduplicated_locked_dependencies,
    _extract_locked_version_map,
    _locked_dependencies_completeness,
    _locked_transitive_only_dependencies,
    _prefetch_combined_release_info,
)
from pitloom.assemble.spdx3._document_main_package import (
    add_creation_bundle,
    build_main_package,
)
from pitloom.assemble.spdx3._document_model import (
    _ai_model_identity,
    build_model,
)
from pitloom.assemble.spdx3._given_provenance import with_claims, with_model_claims
from pitloom.assemble.spdx3._license_conclusion import attach_package_licenses
from pitloom.assemble.spdx3._license_package_claims import with_licence_claims
from pitloom.assemble.spdx3._licensing_profiles import apply_licensing_profiles
from pitloom.assemble.spdx3._main_authors import add_main_package_originators
from pitloom.assemble.spdx3._main_package_provenance import (
    held_project_provenance,
    with_conflict_rules,
)
from pitloom.assemble.spdx3._package_ids import resolve_project_package_ids
from pitloom.assemble.spdx3._reserved_ids import model_dataset_keys, reserve_held_ids
from pitloom.assemble.spdx3._run_record import add_run_record
from pitloom.assemble.spdx3.ai import add_ai_models, resolve_ai_model_entity_hits
from pitloom.assemble.spdx3.deps import add_dependencies
from pitloom.assemble.spdx3.deps_phantom import add_phantom_dependencies
from pitloom.assemble.spdx3.provenance import (
    ProvenanceEncoder,
    emit_provenance,
    resolve_encoder,
)
from pitloom.assemble.spdx3.provenance_acquisition import (
    acquisition_provenance,
    archive_file_provenance,
    asked_of,
)
from pitloom.assemble.spdx3.provenance_git import asked_of_git, git_provenance
from pitloom.core.base_model_caller import with_caller_bases
from pitloom.core.document import DocumentModel, document_uuid
from pitloom.core.licence_settings import DEFAULT_LICENCE_SETTINGS, LicenceSettings
from pitloom.core.models import _clear_doc_counters, generate_spdx_id
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.requirements import normalize_dependency_specifier
from pitloom.core.run_settings import RunSettings
from pitloom.enrich.base import EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract._license_root import read_root_licences
from pitloom.extract.authors import dependency_author_splits
from pitloom.id_registry import IdRegistry, IdRegistrySession, info_identity_unknown

__all__ = [
    "_ai_model_identity",
    "_add_package_files",
    "_deduplicated_locked_dependencies",
    "_emit_file_header_metadata",
    "_extract_locked_version_map",
    "_locked_dependencies_completeness",
    "_locked_transitive_only_dependencies",
    "_prefetch_combined_release_info",
    "build",
    "build_deployed",
    "build_enrichment_fragment",
    "build_model",
]


def _canonical(dependencies: list[str]) -> list[str]:
    """*dependencies* as the SBOM shows them, one rule whichever route
    read them (a setuptools wheel keeps ``Foo_Bar``, a ``[project]`` read
    gives ``foo-bar``): the PEP 503 name the ``pkg:pypi`` PURL uses, and
    ``packaging``'s spelling of the rest
    (:func:`~pitloom.core.requirements.normalize_dependency_specifier`)."""
    return [normalize_dependency_specifier(d, quiet=True) for d in dependencies]


def _with_canonical_dependencies(doc: DocumentModel) -> DocumentModel:
    """*doc* with its project's dependencies :func:`_canonical`, the
    declared and the locked ones that name no package left out, each said
    once (:func:`~pitloom.assemble.spdx3._dep_name.named_dependencies`)."""
    said: set[str] = set()
    project = dataclasses.replace(
        doc.project,
        dependencies=_canonical(
            named_dependencies(doc.project.dependencies, said=said)
        ),
        locked_dependencies=named_dependencies(
            doc.project.locked_dependencies, said=said
        ),
    )
    return dataclasses.replace(doc, project=project)


def _with_recorded_keys(
    exporter: Spdx3JsonExporter, session: IdRegistrySession
) -> Spdx3JsonExporter:
    """*exporter*, given the registry keys *session*'s lookups recorded
    (:attr:`~pitloom.export.spdx3_json.Spdx3JsonExporter.registry_keys`),
    after the one ``INFO:`` counting its layout-alias hits
    (:meth:`~pitloom.id_registry.IdRegistrySession.info_layout_alias_hits`)."""
    session.info_layout_alias_hits()
    exporter.registry_keys.update(session.recorded_keys())
    exporter.registry_hashes.update(session.recorded_hashes())
    return exporter


def _prepared(doc: DocumentModel) -> DocumentModel:
    """*doc* with canonical dependencies and a library caller's base models
    settled (:func:`~pitloom.core.base_model_caller.with_caller_bases`), its
    Git LFS pointers reported (once per document: every surface builds
    through here), every provenance entry of it a claim
    (:mod:`pitloom.assemble.spdx3._given_provenance`)."""
    doc = dataclasses.replace(
        doc,
        project=with_claims(doc.project),
        ai_models=with_model_claims(doc.ai_models),
    )
    report_lfs_pointers(doc.project.files)
    models = [with_caller_bases(model) for model in doc.ai_models]
    return _with_canonical_dependencies(dataclasses.replace(doc, ai_models=models))


# pylint: disable-next=too-many-arguments,too-many-locals,too-many-statements
def build(
    doc: DocumentModel,
    merkle_root: str | None = None,
    *,
    sbom_type: Any = spdx3.software_SbomType.source,
    registry: IdRegistry | None = None,
    provenance: ProvenanceConfig | None = None,
    enrichment_results_by_model: list[list[EnrichmentResult]] | None = None,
    offline: bool = False,
    content_type_detector: str = "auto",
    licence_settings: LicenceSettings = DEFAULT_LICENCE_SETTINGS,
    identity_info_due: Callable[[], bool] | None = None,
    run_settings: RunSettings,
) -> Spdx3JsonExporter:
    """Assemble SPDX 3 elements from a :class:`~pitloom.core.document.DocumentModel`.

    ``enrichment_results_by_model``, when given, is one
    ``list[EnrichmentResult]`` per ``doc.ai_models`` element, same order --
    see :func:`~pitloom.assemble.spdx3.ai.add_ai_models`.

    ``offline``: when ``False`` (the default), each dependency package's
    supplier/license/copyright gaps left by installed metadata are given a
    best-effort PyPI JSON API lookup before the licence is left unstated and
    the copyright is ``NOASSERTION`` -- see
    :func:`~pitloom.assemble.spdx3.deps.add_dependencies`.

    *merkle_root* is the package's SHA-256 Merkle root over its files, folded
    into the document id and recorded as the main package's hash, unless a
    file's is only the ``oid`` a Git LFS pointer states. *sbom_type*
    is the ``software_SbomType`` of the ``software_Sbom`` element. *registry*
    supplies stable ids; *provenance* defaults to
    :class:`~pitloom.core.provenance.ProvenanceConfig`'s defaults.
    *content_type_detector* reaches each dependency's originator enrichment.
    *licence_settings* steers the licence concluded for the main package and
    for each dependency, and which licence files of a dependency are read.
    *identity_info_due* is called before the unknown-identity ``INFO:``
    (given with a *registry*) and returns whether to log it, so a batch logs
    it once. ``doc.acquisition`` (a downloaded archive) adds the
    archive's hash and one provenance record on the main package
    (:func:`~pitloom.assemble.spdx3.provenance_acquisition.acquisition_provenance`),
    written last so that no other element's id changes for it. The run
    record of *run_settings* (what was in force, no default) comes after
    every other Annotation
    (:func:`~pitloom.assemble.spdx3._run_record.add_run_record`).
    """
    doc = _prepared(doc)
    metadata = doc.project
    prov_cfg = provenance or ProvenanceConfig()
    encoder: ProvenanceEncoder = resolve_encoder(prov_cfg.schema)

    exporter = Spdx3JsonExporter()
    doc_uuid = document_uuid(doc, merkle_root)
    _clear_doc_counters(doc_uuid)
    # Deduplicated once and shared below: a genuine name/version conflict
    # in metadata.locked_dependencies must warn exactly once per document,
    # not once per function that would otherwise recompute it, and each
    # entry's pin is parsed once, not once per consumer.
    deduplicated_locked, locked_versions, several_versions = _dedup_and_locked_versions(
        metadata.locked_dependencies
    )
    transitive_only = _canonical(
        _locked_transitive_only_dependencies(
            metadata, deduplicated_locked=deduplicated_locked
        )
    )
    # Resolved and grouped once, before the lookups: the packages looked up
    # are the packages built, and a version conflict warns once.
    groups = project_dependencies(
        metadata, transitive_only, locked_versions, several_versions
    )
    # One shared session across files, directories, AI models and packages:
    # a registry hit any of them resolves is claimed by whichever comes
    # first below, so two elements never reuse the same stale id -- see
    # IdRegistrySession's docstring. Every lookup precedes the reservation.
    session = IdRegistrySession(registry)
    file_hits = resolve_file_hits(doc, session)
    model_hits = resolve_ai_model_entity_hits(
        doc.ai_models,
        session,
        doc.project.files,
        keys=file_hits.keys,
        prefix=file_hits.prefix,
    )
    package_ids = resolve_project_package_ids(
        doc, [*groups.direct.groups, *groups.transitive.groups], session
    )
    reserve_held_ids(
        metadata.name, doc_uuid, session, unlooked=model_dataset_keys(doc.ai_models)
    )

    # --- Creation info, creator agents, and creation tools ---
    spdx_ci, agents = add_creation_bundle(exporter, doc, doc_uuid)

    # --- Main package ---
    main_package = build_main_package(
        doc, spdx_ci, agents, doc_uuid, merkle_root, package_ids.main
    )

    # --- SBOM and document envelope ---
    sbom = spdx3.software_Sbom(
        spdxId=generate_spdx_id("Sbom", doc_name=metadata.name, doc_uuid=doc_uuid),
        creationInfo=spdx_ci,
        rootElement=[main_package.spdxId],
    )
    sbom.software_sbomType = [sbom_type]

    spdx_doc = spdx3.SpdxDocument(
        spdxId=generate_spdx_id(
            "SpdxDocument", doc_name=metadata.name, doc_uuid=doc_uuid
        ),
        creationInfo=spdx_ci,
        rootElement=[sbom.spdxId],
    )
    spdx_doc.profileConformance = [
        spdx3.ProfileIdentifierType.core,
        spdx3.ProfileIdentifierType.software,
    ]

    exporter.add_document(spdx_doc)
    exporter.add_sbom(sbom)
    exporter.add_package(main_package)
    if not doc.identity_known:
        exporter.registry_non_readers.add(require_spdx_id(main_package))
        if registry is not None and (identity_info_due is None or identity_info_due()):
            info_identity_unknown()
    licences = read_root_licences(metadata, licence_settings.variant)
    emit_provenance(
        subject=main_package,
        provenance=with_conflict_rules(
            with_licence_claims(
                held_project_provenance(metadata, main_package), licences
            ),
            metadata,
        ),
        creation_info=spdx_ci,
        doc_name=metadata.name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=prov_cfg,
        encoder=encoder,
        source_outcome=(
            *metadata.lock_source_outcomes(),
            *metadata.unseen_payload.outcomes(),
            *licences.outcomes,
        ),
    )

    # --- License ---
    attach_package_licenses(
        licences,
        main_package,
        (spdx_ci, metadata.name, doc_uuid),
        exporter,
    )

    # --- Metadata field conflicts (two of its files, or an in-tree
    # .egg-info/.dist-info, disagree) ---
    attach_metadata_field_conflicts(
        metadata=metadata,
        main_package=main_package,
        creation_info=spdx_ci,
        doc_uuid=doc_uuid,
        exporter=exporter,
    )
    # --- Packages its lock pins at several versions ---
    attach_dependency_conflicts(
        main_package,
        groups.locked_conflicts,
        (spdx_ci, metadata.name, doc_uuid),
        exporter,
    )

    # --- Locked (e.g. poetry.lock-resolved) transitive-only dependencies ---
    release_info_cache = None if offline else _prefetch_combined_release_info(groups)

    # --- Dependencies ---
    # One author-split warning, and one direct-reference line per package,
    # for every dependency of the document.
    direct_references_said: set[str] = set()
    with dependency_author_splits():
        add_dependencies(
            dependencies=metadata.dependencies,
            dep_provenance=metadata.provenance.get("dependencies", ""),
            main_package_spdx_id=require_spdx_id(main_package),
            creation_info=spdx_ci,
            doc_name=metadata.name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            offline=offline,
            provenance_config=prov_cfg,
            encoder=encoder,
            content_type_detector=content_type_detector,
            licence_settings=licence_settings,
            release_info_cache=release_info_cache,
            locked_versions=locked_versions,
            locked_provenance=groups.locked_provenance,
            locked_hashes=metadata.locked_dependency_hashes,
            resolved_ids=package_ids.dependencies,
            project_name=metadata.name,
            groups=groups.direct,
            direct_references_said=direct_references_said,
        )

        if transitive_only:
            add_dependencies(
                dependencies=transitive_only,
                dep_provenance=groups.locked_provenance,
                main_package_spdx_id=require_spdx_id(main_package),
                creation_info=spdx_ci,
                doc_name=metadata.name,
                doc_uuid=doc_uuid,
                exporter=exporter,
                offline=offline,
                provenance_config=prov_cfg,
                encoder=encoder,
                content_type_detector=content_type_detector,
                licence_settings=licence_settings,
                release_info_cache=release_info_cache,
                completeness=_locked_dependencies_completeness(metadata),
                locked_hashes=metadata.locked_dependency_hashes,
                resolved_ids=package_ids.dependencies,
                project_name=metadata.name,
                groups=groups.transitive,
                direct_references_said=direct_references_said,
            )

    # --- Files ---
    file_spdx_ids = _add_package_files(
        doc,
        main_package,
        spdx_ci,
        doc_uuid,
        exporter,
        file_hits,
        provenance_config=prov_cfg,
        encoder=encoder,
    )

    # --- Phantom Dependencies ---
    if doc.phantom_dependencies:
        add_phantom_dependencies(
            phantom_deps=doc.phantom_dependencies,
            main_package_spdx_id=require_spdx_id(main_package),
            file_spdx_ids=file_spdx_ids,
            creation_info=spdx_ci,
            doc_name=metadata.name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            provenance_config=prov_cfg,
            encoder=encoder,
            resolved_ids=package_ids.phantom,
            not_looked_up=package_ids.phantom_not_looked_up,
        )

    # --- AI models (and their associated datasets) ---
    models = ModelBatches(
        doc.ai_models,
        settled_model_ids(doc.ai_models, model_hits.ids, metadata.name, doc_uuid),
        enrichment_results_by_model,
        lambda batch, hits, enrichment: add_ai_models(
            ai_models=batch,
            main_package_spdx_id=require_spdx_id(main_package),
            file_spdx_ids=file_spdx_ids,
            creation_info=spdx_ci,
            doc_name=metadata.name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            resolved_entity_ids=hits,
            provenance_config=prov_cfg,
            encoder=encoder,
            enrichment_results_by_model=enrichment,
        ),
    )
    if doc.ai_models:
        spdx_doc.profileConformance.append(spdx3.ProfileIdentifierType.ai)
        if any(m.datasets for m in doc.ai_models):
            spdx_doc.profileConformance.append(spdx3.ProfileIdentifierType.dataset)
        models.add_read()

    # --- Authors, last: no Agent minted earlier changes id ---
    add_main_package_originators(
        main_package,
        metadata,
        spdx_ci,
        doc_uuid,
        exporter,
        offline=offline,
    )

    def state(provenance: dict[str, str]) -> None:
        """Write *provenance* on the main package, in an Annotation of its own."""
        emit_provenance(
            subject=main_package,
            provenance=provenance,
            creation_info=spdx_ci,
            doc_name=metadata.name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            provenance_config=prov_cfg,
            encoder=encoder,
        )

    # --- How a downloaded archive or checkout was obtained: after every element
    # above, whose ids it does not shift ---
    asked: dict[str, str] | None = None
    if doc.acquisition is not None:
        asked = asked_of(doc.acquisition)
        add_archive_hash(main_package, doc.acquisition.sha256)
        state(acquisition_provenance(doc.acquisition))
    elif doc.git_state is not None:
        asked = asked_of_git(doc.git_state)
        state(git_provenance(doc.git_state))

    add_run_record(
        exporter,
        require_spdx_id(spdx_doc),
        spdx_ci,
        metadata.name,
        doc_uuid,
        run_settings,
        asked=asked,
    )
    # --- AI models of a format with no reader: after every other element,
    # so they shift no other id ---
    models.add_unread()
    # --- The hash of a local wheel or sdist: last, so that its claim shifts no
    # id at all ---
    if doc.archive_file is not None:
        add_archive_hash(main_package, doc.archive_file.sha256)
        state(archive_file_provenance(doc.archive_file))
    # Each model's key recorded for the id it got, as each file's is.
    model_hits.record(models.all_ids())
    apply_licensing_profiles(spdx_doc, exporter.object_set.objects)
    # Last: after every lookup and record_key of this build.
    return _with_recorded_keys(finish_built_document(exporter), session)
