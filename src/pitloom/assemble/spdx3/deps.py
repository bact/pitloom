# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Dependency package and relationship creation for SPDX 3 SBOM documents.

See also: :mod:`pitloom.assemble.spdx3.deps_installed` for local metadata parsing,
:mod:`pitloom.assemble.spdx3.deps_pypi` for the PyPI JSON API fallback,
:mod:`pitloom.assemble.spdx3.deps_license` for license element construction,
:mod:`pitloom.assemble.spdx3.deps_originator` for originator resolution,
and :mod:`pitloom.assemble.spdx3.deps_phantom` for bundled phantom dependencies.
"""

from __future__ import annotations

import logging
from typing import Any

from packaging.utils import canonicalize_name
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._dep_groups import DependencyGroups, group_dependencies
from pitloom.assemble.spdx3._package_ids import DependencyIdHits, dependency_package_id
from pitloom.assemble.spdx3.deps_installed import (
    _DOWNLOAD_LABELS,
    _HOMEPAGE_LABELS,
    _VERSION_OPERATORS,
    _enrich_from_installed,
    _parse_dep_name,
    _resolve_version,
    merge_conflict_candidates,
    package_provenance_source,
)
from pitloom.assemble.spdx3.deps_license import (
    WeakLicense,
    _apply_license,
    emit_weak_license,
)
from pitloom.assemble.spdx3.deps_originator import (
    _apply_originator,
    _resolve_metadata_url,
    dependency_author_claim,
)
from pitloom.assemble.spdx3.deps_pypi import (
    _extract_pypi_license,
    _extract_pypi_originator,
    _extract_release_hash,
    _fetch_pypi_release_info,
    _prefetch_pypi_release_infos,
)
from pitloom.assemble.spdx3.provenance import (
    INSTALLED_DEPENDENCY_SOURCE,
    ProvenanceEncoder,
    build_conflict_annotation,
    emit_provenance,
)
from pitloom.core.models import build_pypi_purl, build_relationship, generate_spdx_id
from pitloom.core.provenance import ProvenanceConfig, provenance_note
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id, sha256_hash
from pitloom.extract.copyright_notices import COPYRIGHT_NOASSERTION
from pitloom.extract.lock.common import is_same_version
from pitloom.extract.remote.pypi_url import PYPI_JSON_API
from pitloom.messages.dependencies import say_direct_reference

log = logging.getLogger(__name__)

__all__ = [
    "_DOWNLOAD_LABELS",
    "_HOMEPAGE_LABELS",
    "_VERSION_OPERATORS",
    "_enrich_from_installed",
    "_enrich_from_pypi",
    "_finish_dependency_enrichment",
    "_parse_dep_name",
    "_resolve_version",
    "add_dependencies",
]


# pylint: disable-next=too-many-arguments,too-many-locals,too-many-positional-arguments
def _enrich_from_pypi(
    dep_name: str,
    dep_version: str,
    dep_package: spdx3.software_Package,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    already_filled: set[str],
    release_info_cache: dict[tuple[str, str | None], dict[str, Any] | None]
    | None = None,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    offline: bool = False,
    content_type_detector: str = "auto",
    weak: WeakLicense | None = None,
) -> set[str]:
    """Best-effort PyPI JSON API fallback for originator, license, and hash.

    *weak* holds an ``UNKNOWN``/``NOASSERTION`` licence for the caller to emit
    last (see :class:`~pitloom.assemble.spdx3.deps_license.WeakLicense`)."""
    if {"originator", "license", "hash"}.issubset(already_filled):
        return set()

    version = dep_version if dep_version != UNKNOWN_VERSION else None
    release_info = (
        release_info_cache.get((canonicalize_name(dep_name), version))
        if release_info_cache is not None
        else _fetch_pypi_release_info(dep_name, version)
    )
    if release_info is None:
        return set()

    filled: set[str] = set()
    info = release_info.get("info") or {}

    project_urls = info.get("project_urls") or {}
    lower_project_urls = {k.lower(): v for k, v in project_urls.items()}
    repo_url = _resolve_metadata_url(
        "", lower_project_urls, ("repository", "source", "source code")
    )
    if not repo_url:
        home_page = info.get("home_page") or _resolve_metadata_url(
            info.get("project_url") or "", lower_project_urls, _HOMEPAGE_LABELS
        )
        repo_url = home_page

    if "originator" not in already_filled:
        originators = _extract_pypi_originator(info, dep_name)
        if _apply_originator(
            originators,
            dep_package,
            creation_info,
            doc_name,
            doc_uuid,
            exporter,
            repo_url=repo_url,
            provenance_config=provenance_config,
            encoder=encoder,
            author_claim=dependency_author_claim(PYPI_JSON_API, dep_name),
            offline=offline,
            content_type_detector=content_type_detector,
        ):
            filled.add("originator")

    if "license" not in already_filled:
        license_id, license_source = _extract_pypi_license(
            info, package_provenance_source(PYPI_JSON_API, dep_name)
        )
        if _apply_license(
            license_id,
            license_source,
            dep_package,
            creation_info,
            doc_name,
            doc_uuid,
            exporter,
            weak=weak,
            provenance_config=provenance_config,
            encoder=encoder,
        ):
            filled.add("license")

    if "hash" not in already_filled and version is not None:
        digest = _extract_release_hash(release_info)
        if digest:
            dep_package.verifiedUsing = [sha256_hash(digest)]
            filled.add("hash")

    return filled


# pylint: disable-next=too-many-arguments,too-many-locals,too-many-positional-arguments
def _finish_dependency_enrichment(
    dep_name: str,
    dep_version: str,
    dep_package: spdx3.software_Package,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    offline: bool,
    release_info_cache: dict[tuple[str, str | None], dict[str, Any] | None]
    | None = None,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    content_type_detector: str = "auto",
    locked_hashes: dict[str, str] | None = None,
    locked_versions: dict[str, str] | None = None,
    installed_source: str = INSTALLED_DEPENDENCY_SOURCE,
    pypi: bool = True,
) -> None:
    """Apply the shared dependency-package completeness policy.

    *installed_source* names the installed-metadata record: a project's
    dependency (default) or a deployed package's own (``loom env``).
    *pypi* false reads no PyPI record, as *offline* does, for a package
    PyPI's record of the name may not describe (a direct reference)."""
    dep_package.software_packageUrl = build_pypi_purl(
        dep_name, dep_version if dep_version != UNKNOWN_VERSION else None
    )

    weak = WeakLicense()
    filled = _enrich_from_installed(
        dep_name,
        dep_package,
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
        expected_version=dep_version,
        provenance_config=provenance_config,
        encoder=encoder,
        offline=offline,
        content_type_detector=content_type_detector,
        weak=weak,
        installed_source=installed_source,
    )

    if "hash" not in filled and locked_hashes:
        canon_name = canonicalize_name(dep_name)
        # locked_versions is None for the lock-resolved-transitive-only
        # call (dep_version there *is* the lock's own version already, by
        # construction -- no separate declared pin can conflict with it),
        # so the hash is trusted unconditionally. For the direct-dependency
        # call, locked_versions is always a (possibly empty) dict: a
        # canonical name absent from it means either the dependency isn't
        # lock-resolved at all, or it was excluded there as a genuine
        # name/version conflict (see _dedup_and_locked_versions) -- either
        # way locked_hashes must not be trusted for it. And when it *is*
        # present, dep_version (the "explicit pin beats lock" resolved
        # version) must PEP 440-equal it, or the hash would describe a
        # different artifact than the one this package claims to be.
        version_ok = locked_versions is None or (
            (locked_version := locked_versions.get(canon_name)) is not None
            and is_same_version(dep_version, locked_version)
        )
        if version_ok:
            digest = locked_hashes.get(canon_name)
            if digest:
                dep_package.verifiedUsing = [sha256_hash(digest)]
                filled.add("hash")

    if pypi and not offline:
        filled |= _enrich_from_pypi(
            dep_name,
            dep_version,
            dep_package,
            creation_info,
            doc_name,
            doc_uuid,
            exporter,
            already_filled=filled,
            release_info_cache=release_info_cache,
            provenance_config=provenance_config,
            encoder=encoder,
            offline=offline,
            content_type_detector=content_type_detector,
            weak=weak,
        )

    if "license" not in filled:
        emit_weak_license(
            weak,
            dep_package,
            creation_info,
            doc_name,
            doc_uuid,
            exporter,
            provenance_config=provenance_config,
            encoder=encoder,
        )
    if "copyright" not in filled:
        dep_package.software_copyrightText = COPYRIGHT_NOASSERTION


def _memo_of(memo: set[str] | None) -> set[str]:
    """*memo* as given (shared by the caller), else a new one for this call."""
    return set() if memo is None else memo


def _say_direct_reference(name: str, silent: bool, said: set[str]) -> None:
    """Say, as an ``INFO:`` line, that the direct reference *name* is not looked
    up on PyPI, once per package in *said*; nothing when *silent* (the name is
    on PyPI, or the run is offline)."""
    if not silent:
        say_direct_reference(log, name, said=said)


# pylint: disable-next=too-many-arguments,too-many-locals,too-many-positional-arguments
def add_dependencies(
    dependencies: list[str],
    dep_provenance: str,
    main_package_spdx_id: str,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    offline: bool = False,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    content_type_detector: str = "auto",
    completeness: str | None = None,
    release_info_cache: dict[tuple[str, str | None], dict[str, Any] | None]
    | None = None,
    locked_versions: dict[str, str] | None = None,
    locked_provenance: str | None = None,
    locked_hashes: dict[str, str] | None = None,
    resolved_ids: DependencyIdHits | None = None,
    project_name: str | None = None,
    groups: DependencyGroups | None = None,
    direct_references_said: set[str] | None = None,
) -> None:
    """Build SPDX ``software_Package`` and ``Relationship`` elements for
    dependencies.

    A package declared as a direct reference (``name @ URL``) is not looked
    up on PyPI, and an online run says so with one ``INFO:``
    (:func:`~pitloom.messages.dependencies.say_direct_reference`): once per
    package in *direct_references_said*, the memo of the document (a call
    of its own when ``None``). An offline run looks up no name, so says
    nothing.

    *groups*, when given, is *dependencies* already resolved and grouped
    (:func:`~pitloom.assemble.spdx3._dep_groups.group_dependencies`, with
    *locked_versions*, *dep_provenance* and *locked_provenance*), the
    groups *resolved_ids* were looked up for; else they are resolved here.

    Each edge's kind comes from
    :class:`~pitloom.assemble.spdx3._dep_scope.DependencyScopes`, which also
    drops a string naming *project_name* (default *doc_name*) itself.

    Multiple declared dependency strings that resolve to the same
    package -- same PEP 503-canonicalized name (``Django``/``django``) and
    the same PEP 440 version (``"1.0"``/``"1.0.0"``), e.g. the same
    package listed under more than one ``pyproject.toml`` extra, each
    split by a ``python_version`` marker -- collapse into a single
    ``software_Package`` node, named by the first-seen string's name
    (:func:`~pitloom.assemble.spdx3.document.build` gives every route's
    strings one spelling first). Their declared strings are kept together,
    sorted, in that node's provenance comment: a backend that sorts
    ``Requires-Dist`` (Hatchling) gives the same text as one that keeps
    the declared order (setuptools).

    *completeness*, when given (e.g. ``spdx3.RelationshipCompleteness.complete``
    for a lock-resolved transitive-dependency call), is set on every
    relationship this call creates. Omitted (the default) leaves it unset.

    *release_info_cache*, when given, is used as-is instead of prefetching
    PyPI release info for this call's own *dependencies* -- callers that
    invoke :func:`add_dependencies` more than once for the same document
    (e.g. direct dependencies, then lock-resolved transitive-only ones)
    can prefetch a single combined batch up front and share it across
    every call, instead of paying for one PyPI network round-trip per
    call.

    *locked_versions*, when given, maps PEP 503-canonicalized package names
    to exact version strings resolved from a project lock file. A direct
    dependency declared with a version range (e.g. ``requests>=2.0``)
    resolves to this locked version rather than falling back to host
    environment introspection.

    *locked_provenance*, when given, is the provenance string recorded as
    the locked-side G2 candidate's ``source`` when a declared dependency's
    version genuinely conflicts with its locked-resolved version (see
    :func:`~pitloom.assemble.spdx3.deps_installed.build_dependency_version_conflict`).
    Only meaningful when *locked_versions* is also given -- the
    transitive-only call passes neither. Defaults to
    :data:`~pitloom.assemble.spdx3.deps_installed._DEFAULT_LOCKED_PROVENANCE`
    when *locked_versions* resolves a version but no real provenance string
    was supplied.

    *locked_hashes*, when given, maps PEP 503-canonicalized package names
    to a hex SHA-256 digest parsed from a project lock file
    (:attr:`~pitloom.core.project.ProjectMetadata.locked_dependency_hashes`).
    Always takes priority over a PyPI JSON API-looked-up hash when both are
    available -- the lock file names the exact resolved artifact, more
    authoritative than a PyPI lookup that may resolve to a different
    release build -- and, unlike PyPI enrichment, is applied in both
    online and offline mode. When *locked_versions* is also given (the
    direct-dependency call), a lock hash is only trusted for a name whose
    resolved *dep_version* PEP 440-equals *locked_versions*' entry for it --
    guarding both the "explicit pin beats lock" case (a declared exact pin
    overrides a conflicting locked version, so the lock's hash would
    describe a different artifact) and a name excluded from *locked_versions*
    entirely as a genuine locked-version conflict. The transitive-only call
    passes no *locked_versions*, since its own *dependencies* strings already
    carry the lock's version verbatim.

    *resolved_ids*, when given, holds the registry ids pre-resolved for
    each package key (see
    :func:`~pitloom.assemble.spdx3._package_ids.resolve_project_package_ids`);
    a package with a hit uses it instead of minting an id. Ids are never
    looked up here: they must be reserved before the first one is minted.
    """
    if groups is None:
        groups = group_dependencies(
            dependencies,
            doc_name if project_name is None else project_name,
            locked_versions=locked_versions,
            dep_provenance=dep_provenance,
            locked_provenance=locked_provenance,
        )
    scopes = groups.scopes
    said = _memo_of(direct_references_said)
    if release_info_cache is None and not offline:
        release_info_cache = _prefetch_pypi_release_infos(groups.release_pairs())

    for group in groups.groups:
        display_dep_name = group.name
        dep_version = group.version
        declared_constraints = [declared.dep for declared in group.declared]
        version_note = next(
            (declared.note for declared in group.declared if declared.note), None
        )
        # Merge, not just take the first: >1 raw declared string can collapse
        # into this group (e.g. two extras with different version ranges
        # resolving to the same locked version), each with its own
        # independently-conflicting declared value -- see
        # multi-source-conflict.md.
        group_conflict_candidates = merge_conflict_candidates(
            declared.conflict for declared in group.declared
        )
        dep_provenance_fields: dict[str, str] = {
            "dependencies": dep_provenance,
            # Requirement text: each is one note (a "|" in a marker's
            # string literal sanitised, a ":" of a URL never read as a key).
            "declared_constraint": " | ".join(
                provenance_note(dep) for dep in sorted(declared_constraints)
            ),
        }
        if version_note:
            dep_provenance_fields["version"] = version_note

        dep_package = spdx3.software_Package(
            spdxId=dependency_package_id(
                resolved_ids,
                group,
                lambda: generate_spdx_id(
                    "Package", doc_name=doc_name, doc_uuid=doc_uuid
                ),
                exporter.registry_non_readers,
            ),
            name=display_dep_name,
            creationInfo=creation_info,
        )
        dep_package.software_packageVersion = dep_version
        dep_package.software_primaryPurpose = spdx3.software_SoftwarePurpose.library

        _say_direct_reference(display_dep_name, group.on_pypi or offline, said)
        _finish_dependency_enrichment(
            display_dep_name,
            dep_version,
            dep_package,
            creation_info,
            doc_name,
            doc_uuid,
            exporter,
            offline=offline,
            release_info_cache=release_info_cache,
            provenance_config=provenance_config,
            encoder=encoder,
            content_type_detector=content_type_detector,
            locked_hashes=locked_hashes,
            locked_versions=locked_versions,
            pypi=group.on_pypi,
        )

        exporter.add_package(dep_package)
        if group_conflict_candidates is not None:
            exporter.add_annotation(
                build_conflict_annotation(
                    subject_spdx_id=require_spdx_id(dep_package),
                    field="dependency_version",
                    candidates=group_conflict_candidates,
                    creation_info=creation_info,
                    annotation_spdx_id=generate_spdx_id(
                        "Annotation", doc_name=doc_name, doc_uuid=doc_uuid
                    ),
                )
            )
        emit_provenance(
            subject=dep_package,
            provenance=dep_provenance_fields,
            creation_info=creation_info,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            provenance_config=provenance_config,
            encoder=encoder,
        )

        edge = scopes.edge(declared_constraints)
        rel_kwargs: dict[str, Any] = {}
        if edge.scope is not None:
            rel_kwargs["rel_class"] = spdx3.LifecycleScopedRelationship
            rel_kwargs["scope"] = edge.scope
        if edge.comment is not None:
            rel_kwargs["comment"] = edge.comment
        if completeness is not None:
            rel_kwargs["completeness"] = completeness
        dep_rel = build_relationship(
            from_id=main_package_spdx_id,
            to_ids=[require_spdx_id(dep_package)],
            rel_type=edge.rel_type,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            creation_info=creation_info,
            **rel_kwargs,
        )
        if dep_rel:
            exporter.add_relationship(dep_rel)
