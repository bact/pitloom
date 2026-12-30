# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""SPDX 3 deployed-environment document assembly for
:mod:`pitloom.assemble.spdx3.document`.

See also: :mod:`pitloom.assemble.spdx3.document`, the public entry point
that re-exports :func:`build_deployed`.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._dep_claims import set_package_version
from pitloom.assemble.spdx3._deps_authors_file import one_authors_run
from pitloom.assemble.spdx3._document_finish import finish_built_document
from pitloom.assemble.spdx3._document_main_package import (
    add_creation_bundle,
    build_main_package,
)
from pitloom.assemble.spdx3._given_provenance import with_claims
from pitloom.assemble.spdx3._licensing_profiles import apply_licensing_profiles
from pitloom.assemble.spdx3._main_package_provenance import held_project_provenance
from pitloom.assemble.spdx3._package_ids import DEPENDENCY_LABEL, resolve_package_id
from pitloom.assemble.spdx3._reserved_ids import reserve_held_ids
from pitloom.assemble.spdx3._run_record import add_run_record
from pitloom.assemble.spdx3.deps import _finish_dependency_enrichment
from pitloom.assemble.spdx3.deps_pypi import _prefetch_pypi_release_infos
from pitloom.assemble.spdx3.provenance import (
    DEPLOYED_PACKAGE_SOURCE,
    ProvenanceEncoder,
    emit_provenance,
    resolve_encoder,
)
from pitloom.core.claim import SourceOutcome
from pitloom.core.document import DocumentModel
from pitloom.core.invocation import run_within
from pitloom.core.licence_settings import DEFAULT_LICENCE_SETTINGS, LicenceSettings
from pitloom.core.models import (
    _clear_doc_counters,
    build_relationship,
    compute_doc_uuid,
    generate_spdx_id,
)
from pitloom.core.placeholder_words import stated_version
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.requirements import normalize_dependency_specifier
from pitloom.core.run_settings import RunSettings
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract.authors import dependency_author_splits
from pitloom.extract.env import package_entries, pipdeptree_tool
from pitloom.id_registry import (
    PACKAGE_TYPE,
    IdRegistry,
    IdRegistrySession,
    package_key,
)


def _deployed_name(pkg_info: dict[str, Any]) -> str:
    """The name a deployed package is shown, enriched and looked up by:
    its distribution name (pipdeptree's ``package_name``, else its
    ``key``) as every other route shows a dependency, the PEP 503 name its
    ``pkg:pypi`` PURL uses
    (:func:`~pitloom.core.requirements.normalize_dependency_specifier`):
    ``PyYAML`` is ``pyyaml``."""
    return normalize_dependency_specifier(_written_name(pkg_info), quiet=True)


def _written_name(pkg_info: dict[str, Any]) -> str:
    """The name a deployed package's own metadata gives (pipdeptree's
    ``package_name``, measured: the distribution's ``Name``), else its
    ``key``."""
    written = pkg_info.get("package_name")
    if not written:
        written = pkg_info.get("key", "unknown")
    return str(written)


def _deployed_version(pkg_info: dict[str, Any]) -> str:
    """The version a deployed package states and is looked up by: its
    ``installed_version``, ``unknown`` when it states none (pipdeptree
    gives ``""`` for metadata with no ``Version``) or a placeholder."""
    version = stated_version(pkg_info.get("installed_version"))
    if isinstance(version, str) and version.strip():
        return version
    return UNKNOWN_VERSION


def _deployed_lookup_key(pkg_info: dict[str, Any], dep_name: str) -> str:
    """Return the pipdeptree-graph key used to key *package_spdx_ids* /
    build dependsOn edges from *env_tree* -- pipdeptree's own ``key``
    field, falling back to *dep_name* (:func:`_deployed_name`). Unrelated
    to the registry key: a package is looked up by its name and installed
    version (:func:`~pitloom.id_registry.package_key`), the same lookup the
    project and wheel surfaces use."""
    return str(pkg_info.get("key", dep_name))


def _resolve_deployed_package_hits(
    env_tree: list[dict[str, Any]],
    session: IdRegistrySession,
) -> dict[str, str]:
    """Pre-resolve every deployed dependency's registry hit, keyed by its
    *lookup_key* (:func:`_deployed_lookup_key`) so :func:`build_deployed`
    can reserve exactly these ids and :func:`_build_deployed_package` can
    reuse them without looking the registry up a second time: pre-
    resolution is the single source of truth for what was reserved.

    *env_tree* is walked in its own given order, so hit resolution is
    deterministic; when two dependencies' registry hit is the same id
    (e.g. a stale entry left behind by an earlier run -- see
    ``working-docs/implementation/id-registry-autosync.md``), only the
    first claims it and the other falls back to a fresh mint, with one
    ``WARNING: ID registry: ...`` naming both. Empty when *session* has
    no registry loaded.
    """
    hits: dict[str, str] = {}
    for node in env_tree:
        pkg_info = node.get("package", {})
        dep_name = _deployed_name(pkg_info)
        lookup_key = _deployed_lookup_key(pkg_info, dep_name)
        claimed_id = resolve_package_id(
            session, DEPENDENCY_LABEL, dep_name, _deployed_version(pkg_info)
        )
        if claimed_id is not None:
            hits[lookup_key] = claimed_id
    return hits


# pylint: disable-next=too-many-arguments,too-many-positional-arguments,too-many-locals
def _build_deployed_package(
    pkg_info: dict[str, Any],
    metadata_name: str,
    doc_uuid: str,
    spdx_ci: spdx3.CreationInfo,
    resolved_id: str | None,
    exporter: Spdx3JsonExporter,
    release_info_cache: (dict[tuple[str, str | None], dict[str, Any] | None] | None),
    prov_cfg: ProvenanceConfig,
    encoder: ProvenanceEncoder,
    offline: bool,
    content_type_detector: str,
    licence_settings: LicenceSettings,
    required: bool,
    tool: str,
) -> str:
    """Create, enrich, and register a software_Package element for a deployed dep.

    *resolved_id* is the id :func:`_resolve_deployed_package_hits` already
    looked up for this dependency's lookup key (or ``None`` on a miss) --
    this function never queries the registry itself, so it always builds
    on the exact same hit :func:`build_deployed`'s caller reserved,
    instead of deriving its own lookup key from *pkg_info* a second time."""
    dep_name = _deployed_name(pkg_info)

    dep_package = spdx3.software_Package(
        spdxId=resolved_id
        or generate_spdx_id("Package", doc_name=metadata_name, doc_uuid=doc_uuid),
        name=dep_name,
        creationInfo=spdx_ci,
    )
    set_package_version(dep_package, _deployed_version(pkg_info))
    dep_package.software_primaryPurpose = spdx3.software_SoftwarePurpose.library

    entries = package_entries(
        _written_name(pkg_info),
        dep_name,
        _deployed_version(pkg_info),
        tool=tool,
        required=required,
    )
    outcomes = _finish_dependency_enrichment(
        dep_name,
        _deployed_version(pkg_info),
        dep_package,
        spdx_ci,
        metadata_name,
        doc_uuid,
        exporter,
        offline=offline,
        release_info_cache=release_info_cache,
        provenance_config=prov_cfg,
        encoder=encoder,
        content_type_detector=content_type_detector,
        licence_settings=licence_settings,
        installed_source=DEPLOYED_PACKAGE_SOURCE,
        entries=entries,
    )

    exporter.add_package(dep_package)
    emit_provenance(
        subject=dep_package,
        provenance=entries,
        source_outcome=outcomes,
        creation_info=spdx_ci,
        doc_name=metadata_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=prov_cfg,
        encoder=encoder,
    )
    return require_spdx_id(dep_package)


def _build_deployed_inter_relationships(
    env_tree: list[dict[str, Any]],
    package_spdx_ids: dict[str, str],
    metadata_name: str,
    doc_uuid: str,
    spdx_ci: spdx3.CreationInfo,
    exporter: Spdx3JsonExporter,
) -> None:
    """Emit dependsOn relationships between parent and child deployed packages."""
    for node in env_tree:
        parent_key = node.get("package", {}).get("key")
        parent_spdx_id = package_spdx_ids.get(parent_key)
        if not parent_spdx_id:
            continue

        for dep in node.get("dependencies", []):
            child_key = dep.get("key")
            child_spdx_id = package_spdx_ids.get(child_key)
            if child_spdx_id:
                # No scope: an installed package is no evidence of runtime use.
                dep_rel = build_relationship(
                    from_id=parent_spdx_id,
                    to_ids=[child_spdx_id],
                    rel_type=spdx3.RelationshipType.dependsOn,
                    doc_name=metadata_name,
                    doc_uuid=doc_uuid,
                    creation_info=spdx_ci,
                )
                if dep_rel:
                    exporter.add_relationship(dep_rel)


def _required_keys(env_tree: list[dict[str, Any]]) -> set[str]:
    """The pipdeptree keys of the packages another package of *env_tree*
    requires (each has a parent; the others hang from the root)."""
    required: set[str] = set()
    for node in env_tree:
        for dep in node.get("dependencies", []):
            key = dep.get("key")
            if key:
                required.add(key)
    return required


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _build_deployed_root_relationships(
    env_tree: list[dict[str, Any]],
    package_spdx_ids: dict[str, str],
    dep_keys_with_parents: set[str],
    main_package: spdx3.software_Package,
    metadata_name: str,
    doc_uuid: str,
    spdx_ci: spdx3.CreationInfo,
    exporter: Spdx3JsonExporter,
) -> None:
    """Link top-level packages to the environment root package."""
    for node in env_tree:
        pkg_key = node.get("package", {}).get("key")
        if pkg_key not in dep_keys_with_parents:
            child_spdx_id = package_spdx_ids.get(pkg_key)
            if child_spdx_id:
                dep_rel = build_relationship(
                    from_id=require_spdx_id(main_package),
                    to_ids=[child_spdx_id],
                    rel_type=spdx3.RelationshipType.dependsOn,
                    doc_name=metadata_name,
                    doc_uuid=doc_uuid,
                    creation_info=spdx_ci,
                )
                if dep_rel:
                    exporter.add_relationship(dep_rel)


def _build_deployed_document_envelope(
    main_package: spdx3.software_Package,
    metadata_name: str,
    doc_uuid: str,
    spdx_ci: spdx3.CreationInfo,
    exporter: Spdx3JsonExporter,
    run_settings: RunSettings,
) -> None:
    """Build and register the Sbom and SpdxDocument wrapper elements, and
    the run record of *run_settings*, last."""
    sbom = spdx3.software_Sbom(
        spdxId=generate_spdx_id("Sbom", doc_name=metadata_name, doc_uuid=doc_uuid),
        creationInfo=spdx_ci,
        rootElement=[main_package.spdxId],
    )
    sbom.software_sbomType = [spdx3.software_SbomType.deployed]

    spdx_doc = spdx3.SpdxDocument(
        spdxId=generate_spdx_id(
            "SpdxDocument", doc_name=metadata_name, doc_uuid=doc_uuid
        ),
        creationInfo=spdx_ci,
        rootElement=[sbom.spdxId],
    )
    spdx_doc.profileConformance = [
        spdx3.ProfileIdentifierType.core,
        spdx3.ProfileIdentifierType.software,
    ]
    apply_licensing_profiles(spdx_doc, exporter.object_set.objects)

    exporter.add_document(spdx_doc)
    exporter.add_sbom(sbom)
    add_run_record(
        exporter,
        require_spdx_id(spdx_doc),
        spdx_ci,
        metadata_name,
        doc_uuid,
        run_settings,
    )


@run_within(one_authors_run)
# pylint: disable-next=too-many-locals,too-many-arguments
def build_deployed(
    doc: DocumentModel,
    env_tree: list[dict[str, Any]],
    *,
    left_out: Sequence[SourceOutcome] = (),
    registry: IdRegistry | None = None,
    provenance: ProvenanceConfig | None = None,
    offline: bool = False,
    content_type_detector: str = "auto",
    licence_settings: LicenceSettings = DEFAULT_LICENCE_SETTINGS,
    run_settings: RunSettings,
) -> Spdx3JsonExporter:
    """Assemble SPDX 3 elements for a deployed environment, with the run
    record of *run_settings* last.

    *left_out*: the outcome of each installed package that is not in
    *env_tree* (:func:`~pitloom.extract.env_left_out.packages_left_out`),
    recorded on the root package.
    *content_type_detector* reaches each installed package's originator
    enrichment, which may fetch a remote authors file -- the same
    decision it drives on every other surface. *licence_settings* steers
    the licence concluded for each package, and which of its licence files
    are read.
    """
    doc = with_claims(doc)
    metadata = doc.project
    prov_cfg = provenance or ProvenanceConfig()
    encoder: ProvenanceEncoder = resolve_encoder(prov_cfg.schema)
    exporter = Spdx3JsonExporter()
    doc_uuid = compute_doc_uuid(
        name=metadata.name,
        version=metadata.version or "unknown",
        dependencies=[],
        merkle_root=None,
    )
    _clear_doc_counters(doc_uuid)
    session = IdRegistrySession(registry)
    resolved_hits = _resolve_deployed_package_hits(env_tree, session)
    # Minted below with no lookup: its held id is its own, not reserved.
    main_key = ((PACKAGE_TYPE, package_key(metadata.name, metadata.version)),)
    reserve_held_ids(metadata.name, doc_uuid, session, unlooked=main_key)

    spdx_ci, agents = add_creation_bundle(exporter, doc, doc_uuid)

    main_package = build_main_package(doc, spdx_ci, agents, doc_uuid)
    exporter.add_package(main_package)
    emit_provenance(
        subject=main_package,
        provenance=held_project_provenance(metadata, main_package),
        creation_info=spdx_ci,
        doc_name=metadata.name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=prov_cfg,
        encoder=encoder,
        source_outcome=left_out,
    )

    release_info_cache = (
        None
        if offline
        else _prefetch_pypi_release_infos(
            (
                _deployed_name(node.get("package", {})),
                _deployed_version(node.get("package", {})),
            )
            for node in env_tree
        )
    )

    package_spdx_ids: dict[str, str] = {}
    required = _required_keys(env_tree)
    tool = pipdeptree_tool()
    # One author-split warning for every package of the document.
    with dependency_author_splits():
        for node in env_tree:
            pkg_info = node.get("package", {})
            dep_name = _deployed_name(pkg_info)
            lookup_key = _deployed_lookup_key(pkg_info, dep_name)
            spdx_id = _build_deployed_package(
                node.get("package", {}),
                metadata.name,
                doc_uuid,
                spdx_ci,
                resolved_hits.get(lookup_key),
                exporter,
                release_info_cache,
                prov_cfg,
                encoder,
                offline,
                content_type_detector,
                licence_settings,
                pkg_info.get("key") in required,
                tool,
            )
            package_spdx_ids[lookup_key] = spdx_id

    _build_deployed_inter_relationships(
        env_tree, package_spdx_ids, metadata.name, doc_uuid, spdx_ci, exporter
    )

    _build_deployed_root_relationships(
        env_tree,
        package_spdx_ids,
        required,
        main_package,
        metadata.name,
        doc_uuid,
        spdx_ci,
        exporter,
    )

    _build_deployed_document_envelope(
        main_package, metadata.name, doc_uuid, spdx_ci, exporter, run_settings
    )
    finish_built_document(exporter)
    # Last: after every lookup and record_key of this build.
    exporter.registry_keys.update(session.recorded_keys())
    return exporter
