# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's base models in SPDX 3.0.1: one ``descendantOf`` relationship
per base model, in stated order, to the base model's ``ai_AIPackage``.

Identity: every route that can bring one model package into a document
names it through :func:`lineage_keys` (a model the document describes) or
:func:`reference_key` (a base model a model states): the
:func:`~pitloom.core.base_model.base_model_key` of its Hub id (else its
stated name or identifier) and the version it states. A base model that is
also a model of the document is that model's package, in either order
(and a base model naming the model itself is its own package:
:func:`seed_own_package`); a base model that is none gets one stub package,
shared by every model that names it by the rule
:func:`~pitloom.core.base_model.same_base_model` names one base model with
(:func:`stub_survivors`). Two base models that differ in key or stated
version never share a package; one that states no version is the
document's model of that key, whatever its version, else the stub of the
one version stated beside it.

SPDX 3.0.1 has no property for the derivation kind (fine-tune, quantised,
merge, adapter): it is the relationship's ``comment``,
``base_model_relation:<kind>``, when a source states one (ledger FG-19).

See also: :mod:`pitloom.core.base_model` (the record),
:mod:`pitloom.assemble.spdx3._ai_lineage_stubs` (a stub's identity),
:mod:`pitloom.assemble.spdx3._ai_provenance_kit` (a kit finding's edges) and
:mod:`pitloom.assemble.spdx3.ai` (its callers).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_lineage_datasets import (
    PendingDatasets,
    add_base_datasets,
    note_base_datasets,
)
from pitloom.assemble.spdx3._ai_lineage_stubs import (
    LineageKey,
    base_locator,
    reference_key,
    stub_survivors,
)
from pitloom.assemble.spdx3._ai_package import cap_related_name
from pitloom.assemble.spdx3._dataset_registry import DatasetRegistry
from pitloom.assemble.spdx3._display_text import BASE_MODEL, BASE_MODEL_RELATIONSHIP
from pitloom.assemble.spdx3.provenance import EnrichedFieldEntry, ProvenanceEncoder
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model import (
    ENRICHED_DATASETS_PREFIX,
    ENRICHED_FIELD_PREFIX,
    BaseModelReference,
    base_model_key,
)
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.provenance_finding import kit_references
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

log = logging.getLogger(__name__)

__all__ = [
    "LineageContext",
    "LineageKey",
    "add_base_datasets",
    "add_base_model_edges",
    "add_base_model_lineage",
    "add_deferred_lineage",
    "add_enriched_lineage",
    "enriched_references",
    "enrichment_creation_info",
    "enrichment_datasets_creation_info",
    "enriched_datasets_references",
    "lineage_context",
    "lineage_keys",
    "package_for",
    "reference_key",
    "scanned_lineage_keys",
    "seed_own_package",
    "stub_survivors",
]

#: The prefix of a base model's ``descendantOf`` comment.
RELATION_COMMENT_PREFIX = "base_model_relation:"


#: A base model's stated id -> the creation info of the enrichment run that
#: added it (:func:`enrichment_creation_info`).
AddedBy = Mapping[str, spdx3.CreationInfo]


@dataclass(frozen=True)
class _Deferred:
    """An edge to a base model that is a model of the document not built
    yet: drawn by :func:`add_deferred_lineage` once it is."""

    from_id: str
    reference: BaseModelReference
    ai_model: AiModelMetadata
    added_by: AddedBy
    datasets_by: AddedBy


@dataclass(frozen=True)
# pylint: disable-next=too-many-instance-attributes
class LineageContext:
    """One document's lineage: where it is written, and the packages a
    :class:`LineageKey` names so far."""

    creation_info: spdx3.CreationInfo
    doc_name: str
    doc_uuid: str
    exporter: Spdx3JsonExporter
    #: Key -> the spdxId of the package it names (a model's, or a stub).
    cache: dict[LineageKey, str] = field(default_factory=dict)
    #: The keys of the document's own models (:func:`scanned_lineage_keys`),
    #: so a base model built later is not given a stub first.
    scanned: frozenset[LineageKey] = frozenset()
    deferred: list[_Deferred] = field(default_factory=list)
    #: A base model's key -> the reference its stub is built from
    #: (:func:`stub_survivors`); a key not in it is its own.
    survivors: Mapping[LineageKey, BaseModelReference] = field(default_factory=dict)
    #: The dataset packages and relationships of the document, so a dataset
    #: a model and its base both name is one package
    #: (:mod:`pitloom.assemble.spdx3._ai_lineage_datasets`).
    datasets: DatasetRegistry = field(default_factory=DatasetRegistry)
    #: The datasets of each base package noted, not drawn yet
    #: (:func:`add_base_datasets`), and the base packages noted.
    pending: list[PendingDatasets] = field(default_factory=list)
    noted: set[str] = field(default_factory=set)
    #: How the datasets elements are written (``None``: the defaults).
    provenance_config: ProvenanceConfig | None = None
    encoder: ProvenanceEncoder | None = None


def lineage_keys(ai_model: AiModelMetadata) -> tuple[LineageKey, ...]:
    """The keys a base model reference finds *ai_model*'s own package by:
    its Hub id (else its own name, as stated) at its version, and with no
    version; none for a model with neither id nor name."""
    hub_id = ai_model.extra_data.get("hf.model_id")
    stated = hub_id if isinstance(hub_id, str) else (ai_model.name or "").strip()
    if not stated:
        return ()
    key = base_model_key(stated)
    if ai_model.version is None:
        return ((key, None),)
    return (key, ai_model.version), (key, None)


def scanned_lineage_keys(ai_models: list[AiModelMetadata]) -> frozenset[LineageKey]:
    """The :func:`lineage_keys` of every model of one document."""
    return frozenset(key for model in ai_models for key in lineage_keys(model))


def lineage_context(
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
    ai_models: list[AiModelMetadata],
    references: Iterable[BaseModelReference] | None = None,
    *,
    provenance: tuple[ProvenanceConfig | None, ProvenanceEncoder | None] = (None, None),
) -> LineageContext:
    """The lineage of one document (*doc*: creation info, name, uuid) of
    *ai_models*, for every assembler: their keys
    (:func:`scanned_lineage_keys`) and the stub survivors of *references*
    (default: every base model they state, and every model a confirmed Model
    Provenance Kit finding shares weights with,
    :func:`~pitloom.core.provenance_finding.kit_references`). *provenance*
    is the configuration and encoder the base models' dataset elements are
    written with."""
    scanned = scanned_lineage_keys(ai_models)
    if references is None:
        references = [
            r
            for model in ai_models
            for r in [*(model.base_models or []), *kit_references(model)]
        ]
    return LineageContext(
        creation_info=doc[0],
        doc_name=doc[1],
        doc_uuid=doc[2],
        exporter=exporter,
        scanned=scanned,
        survivors=stub_survivors(references, scanned),
        provenance_config=provenance[0],
        encoder=provenance[1],
    )


def seed_own_package(
    ctx: LineageContext, ai_model: AiModelMetadata, pkg_id: str
) -> None:
    """Record *pkg_id* as the package of *ai_model*'s :func:`lineage_keys`
    (a model already there keeps its key): a base model that names the
    model itself is that package, so it gets no stub and no edge. Every
    assembler seeds through here before drawing the model's edges."""
    for key in lineage_keys(ai_model):
        ctx.cache.setdefault(key, pkg_id)


def _stub_package(
    reference: BaseModelReference,
    ctx: LineageContext,
    ai_model: AiModelMetadata,
    creation_info: spdx3.CreationInfo,
    hub_page: bool = True,
) -> spdx3.ai_AIPackage:
    """A new ``ai_AIPackage`` standing for the base model *reference* names,
    added to the document under *creation_info* (*hub_page*:
    :func:`~pitloom.assemble.spdx3._ai_lineage_stubs.base_locator`)."""
    model_id = reference.model_id.strip()
    pkg_name = cap_related_name(
        model_id.rstrip("/").rsplit("/", maxsplit=1)[-1] or model_id,
        "base model name",
        ai_model,
    )
    base_pkg = spdx3.ai_AIPackage(
        spdxId=generate_spdx_id(
            f"AIPackage-{pkg_name}", doc_name=ctx.doc_name, doc_uuid=ctx.doc_uuid
        ),
        name=pkg_name,
        creationInfo=creation_info,
    )
    if reference.version:
        base_pkg.software_packageVersion = reference.version
    locator = base_locator(reference, hub_page)
    if locator is not None:
        base_pkg.externalRef.append(
            spdx3.ExternalRef(
                externalRefType=spdx3.ExternalRefType.altWebPage,
                locator=[locator[0]],
                comment=locator[1],
            )
        )
    ctx.exporter.add_package(base_pkg)
    return base_pkg


def _edge(
    ends: tuple[str, str],
    reference: BaseModelReference,
    ctx: LineageContext,
    creation_info: spdx3.CreationInfo,
) -> spdx3.Relationship | None:
    """The ``descendantOf`` between *ends* (from, to) under *creation_info*,
    its comment the derivation kind *reference* states, added to the
    document."""
    rel = build_relationship(
        from_id=ends[0],
        to_ids=[ends[1]],
        rel_type=spdx3.RelationshipType.descendantOf,
        doc_name=ctx.doc_name,
        doc_uuid=ctx.doc_uuid,
        creation_info=creation_info,
        id_suffix="Relationship-lineage",
    )
    if rel is None:
        return None
    if reference.relation:
        rel.comment = f"{RELATION_COMMENT_PREFIX}{reference.relation}"
    ctx.exporter.add_relationship(rel)
    return rel


def package_for(
    reference: BaseModelReference,
    ctx: LineageContext,
    ai_model: AiModelMetadata,
    creation_info: spdx3.CreationInfo,
    created: list[tuple[str, spdx3.Element]],
    *,
    hub_page: bool = True,
) -> str:
    """The spdxId of the package *reference*'s key names in *ctx*: a model's
    or a stub's already there, else a stub built now from its survivor
    (:func:`stub_survivors`) under *creation_info*, appended to *created*,
    labelled. The one identity rule of every stub: a declared base model's
    and a model a Model Provenance Kit finding names (*hub_page*:
    :func:`~pitloom.assemble.spdx3._ai_lineage_stubs.base_locator`)."""
    key = reference_key(reference)
    to_id = ctx.cache.get(key)
    if to_id is not None:
        return to_id
    survivor = ctx.survivors.get(key, reference)
    stub_key = reference_key(survivor)
    to_id = ctx.cache.get(stub_key)
    if to_id is None:
        stub = _stub_package(survivor, ctx, ai_model, creation_info, hub_page)
        to_id = ctx.cache[stub_key] = require_spdx_id(stub)
        created.append((BASE_MODEL, stub))
    ctx.cache.setdefault(key, to_id)
    return to_id


def add_base_model_edges(
    from_id: str,
    references: list[BaseModelReference],
    ai_model: AiModelMetadata,
    ctx: LineageContext,
    added_by: AddedBy | None = None,
    datasets_by: AddedBy | None = None,
) -> list[tuple[str, spdx3.Element]]:
    """One ``descendantOf`` from *from_id* per base model of *references*
    (each key once, in order), to the package its key names (a stub made
    when none does), under the creation info of the enrichment run that
    added it (*added_by*), else the document's; an edge to a model of the
    document not built yet is deferred (:func:`add_deferred_lineage`), and
    one to the model itself is left out. Return the elements created,
    labelled for :func:`~pitloom.assemble.spdx3._ai_package.finish_ai_package`.
    The datasets of each base model's own card are noted for
    :func:`add_base_datasets`, under the creation info of the enrichment run
    that read them (*datasets_by*), else the document's."""
    added_by = added_by or {}
    datasets_by = datasets_by or {}
    created: list[tuple[str, spdx3.Element]] = []
    drawn: set[object] = set()  # deferred keys, and packages drawn to
    for reference in references:
        key = reference_key(reference)
        to_id = ctx.cache.get(key)
        if to_id is None and key in ctx.scanned:
            if key not in drawn:
                drawn.add(key)
                ctx.deferred.append(
                    _Deferred(from_id, reference, ai_model, added_by, datasets_by)
                )
            continue
        creation_info = added_by.get(reference.model_id, ctx.creation_info)
        if to_id is None:
            to_id = package_for(reference, ctx, ai_model, creation_info, created)
        if to_id == from_id:
            # No catalogued line says a self-reference was left out: DEBUG.
            log.debug("a model names itself as its base model; no relationship")
            continue
        if to_id in drawn:
            continue
        drawn.add(to_id)
        note_base_datasets(
            ctx,
            (from_id, to_id),
            reference,
            ai_model,
            datasets_by.get(reference.model_id, ctx.creation_info),
        )
        rel = _edge((from_id, to_id), reference, ctx, creation_info)
        if rel is not None:
            created.append((BASE_MODEL_RELATIONSHIP, rel))
    return created


def enrichment_creation_info(
    groups: Iterable[tuple[spdx3.CreationInfo, list[EnrichedFieldEntry]]],
) -> dict[str, spdx3.CreationInfo]:
    """Each base model an enrichment run added -> that run's creation info.
    An added base model is the entry
    :data:`~pitloom.core.base_model.ENRICHED_FIELD_PREFIX` ``<id>`` whose
    ``after`` is ``<id>``; a field it filled (``<id>.<field>``) is not one
    (an id can hold a ``.``, so the field name alone cannot tell)."""
    return {
        str(entry["after"]): enrich_ci
        for enrich_ci, changes in groups
        for entry in changes
        if entry["field"] == f"{ENRICHED_FIELD_PREFIX}{entry['after']}"
    }


def enrichment_datasets_creation_info(
    groups: Iterable[tuple[spdx3.CreationInfo, list[EnrichedFieldEntry]]],
) -> dict[str, spdx3.CreationInfo]:
    """Each base model whose datasets an enrichment run read -> that run's
    creation info: the entry
    :data:`~pitloom.core.base_model.ENRICHED_DATASETS_PREFIX` ``<id>``."""
    return {
        str(entry["field"]).removeprefix(ENRICHED_DATASETS_PREFIX): enrich_ci
        for enrich_ci, changes in groups
        for entry in changes
        if str(entry["field"]).startswith(ENRICHED_DATASETS_PREFIX)
    }


def add_base_model_lineage(
    ai_pkg: spdx3.ai_AIPackage,
    ai_model: AiModelMetadata,
    ctx: LineageContext,
    groups: Iterable[tuple[spdx3.CreationInfo, list[EnrichedFieldEntry]]] = (),
) -> list[tuple[str, spdx3.Element]]:
    """:func:`seed_own_package` with *ai_pkg*, then
    :func:`add_base_model_edges` for every base model *ai_model* states,
    one an enrichment run of *groups* added under that run's creation
    info (its base models' datasets, one an enrichment run read, likewise;
    they are drawn by :func:`add_base_datasets`). The one lineage step of
    every assembler of a model package."""
    pkg_id = require_spdx_id(ai_pkg)
    seed_own_package(ctx, ai_model, pkg_id)
    groups = list(groups)
    return add_base_model_edges(
        pkg_id,
        ai_model.base_models or [],
        ai_model,
        ctx,
        enrichment_creation_info(groups),
        enrichment_datasets_creation_info(groups),
    )


def add_deferred_lineage(
    ctx: LineageContext,
) -> dict[str, list[tuple[str, spdx3.Element]]]:
    """Draw each edge :func:`add_base_model_edges` deferred, now that every
    model of the document is built (a stub when the model never named its
    package). Return what it created, labelled, by the package it is drawn
    from: the caller settles its text with the rest of that model's
    (:func:`~pitloom.assemble.spdx3._ai_package.finish_ai_package`), so one
    model gives one warning."""
    pending, built = list(ctx.deferred), replace(ctx, scanned=frozenset())
    ctx.deferred.clear()
    created: dict[str, list[tuple[str, spdx3.Element]]] = {}
    for deferred in pending:
        created.setdefault(deferred.from_id, []).extend(
            add_base_model_edges(
                deferred.from_id,
                [deferred.reference],
                deferred.ai_model,
                built,
                deferred.added_by,
                deferred.datasets_by,
            )
        )
    return created


def enriched_references(
    ai_model: AiModelMetadata,
    groups: list[tuple[spdx3.CreationInfo, list[EnrichedFieldEntry]]],
) -> list[BaseModelReference]:
    """The base models of *ai_model* an enrichment run of *groups* added."""
    added_by = enrichment_creation_info(groups)
    return [r for r in ai_model.base_models or [] if r.model_id in added_by]


def enriched_datasets_references(
    ai_model: AiModelMetadata,
    groups: list[tuple[spdx3.CreationInfo, list[EnrichedFieldEntry]]],
) -> list[BaseModelReference]:
    """The base models of *ai_model* whose datasets an enrichment run of
    *groups* read."""
    read = enrichment_datasets_creation_info(groups)
    return [r for r in ai_model.base_models or [] if r.model_id in read]


def add_enriched_lineage(
    from_id: str,
    ai_model: AiModelMetadata,
    groups: list[tuple[spdx3.CreationInfo, list[EnrichedFieldEntry]]],
    doc: tuple[str, str],
    exporter: Spdx3JsonExporter,
    ctx: LineageContext | None = None,
) -> list[tuple[str, spdx3.Element]]:
    """The edges of the base models an enrichment run of *groups* added
    (:func:`enrichment_creation_info`), each under that run's creation
    info, from the model package *from_id*, in an enrichment fragment of
    document *doc* (name, uuid), seeded as :func:`add_base_model_lineage`
    seeds (a base that names the model itself is its package: no stub, no
    edge), in *ctx* when the caller made and seeded one (to draw more edges
    in it). A base model whose datasets a run read
    (:func:`enrichment_datasets_creation_info`) but the file already states
    has its package here without an edge (the base document has the edge);
    the datasets are noted for :func:`add_base_datasets`. Return the
    elements created, labelled."""
    added_by = enrichment_creation_info(groups)
    datasets_by = enrichment_datasets_creation_info(groups)
    added = enriched_references(ai_model, groups)
    stated = [
        r for r in enriched_datasets_references(ai_model, groups) if r not in added
    ]
    if not added and not stated:
        return []
    if ctx is None:
        first = (added or stated)[0]
        info = added_by.get(first.model_id) or datasets_by[first.model_id]
        ctx = lineage_context(
            (info, doc[0], doc[1]), exporter, [ai_model], [*added, *stated]
        )
        seed_own_package(ctx, ai_model, from_id)
    created = add_base_model_edges(from_id, added, ai_model, ctx, added_by, datasets_by)
    for reference in stated:
        info = datasets_by[reference.model_id]
        base_id = package_for(reference, ctx, ai_model, info, created)
        note_base_datasets(ctx, (from_id, base_id), reference, ai_model, info)
    return created
