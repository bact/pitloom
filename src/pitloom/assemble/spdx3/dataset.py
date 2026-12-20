# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Dataset package and relationship creation for SPDX 3 SBOM documents."""

from __future__ import annotations

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._agents import generic_agent
from pitloom.assemble.spdx3._ai_package import cap_related_name
from pitloom.assemble.spdx3._display_text import (
    DATASET,
    DATASET_CREATOR,
    DATASET_RELATIONSHIP,
    StatementEscapes,
)
from pitloom.assemble.spdx3.deps_license import add_license_relationships
from pitloom.assemble.spdx3.provenance import ProvenanceEncoder, emit_provenance
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.dataset_merge import dataset_model, merge_dataset_references
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.evidence import BYTE_SIZE_FIELD
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.purl import build_generic_purl
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract.dataset.values import is_stated_count, stated_count

# DatasetReference.relationship_type (the role as recorded) -> the SPDX 3.0.1
# RelationshipType written for it and whether that type only approximates
# the role. An approximate type is the nearest true one: fine-tuning and
# pretraining are training, validation is testing. SPDX 3.1 has finetunedOn,
# pretrainedOn and validatedOn natively; a 3.1 output adds its column here.
# RelationshipType members are plain str NamedIndividual IRIs, not an enum type.
_ROLE_TO_RELATIONSHIP: dict[str, tuple[str, bool]] = {
    "trainedOn": (spdx3.RelationshipType.trainedOn, False),
    "testedOn": (spdx3.RelationshipType.testedOn, False),
    "finetunedOn": (spdx3.RelationshipType.trainedOn, True),
    "pretrainedOn": (spdx3.RelationshipType.trainedOn, True),
    "validatedOn": (spdx3.RelationshipType.testedOn, True),
}

# PresenceType mapping for has_sensitive_personal_information.
# PresenceType members are plain str NamedIndividual IRIs, not an enum type.
_PRESENCE_MAP: dict[str, str] = {
    "yes": spdx3.PresenceType.yes,
    "no": spdx3.PresenceType.no,
    "noAssertion": spdx3.PresenceType.noAssertion,
}


def _name_to_rel(relationship_type: str) -> tuple[str, str | None]:
    """Return the SPDX 3.0.1 RelationshipType for the dataset role
    *relationship_type*, and the comment naming the role when that type
    does not say it exactly.

    Returns:
        A 2-tuple of ``(RelationshipType, comment_or_None)``. A role with
        its own SPDX 3.0.1 type has no comment; one with only a nearest
        true type (``finetunedOn`` -> ``trainedOn``) and any other role
        (``other``) has a comment that starts with the role and a colon.
    """
    mapped = _ROLE_TO_RELATIONSHIP.get(relationship_type)
    if mapped is None:
        return (
            spdx3.RelationshipType.other,
            f"{relationship_type}: SPDX 3.0.1 has no such type",
        )
    rel_type, approximate = mapped
    if not approximate:
        return rel_type, None
    nearest = rel_type.rsplit("/", 1)[-1]
    return (
        rel_type,
        f"{relationship_type}: SPDX 3.0.1 has no such type; "
        f"{nearest} is the nearest true one",
    )


def _resolve_dataset_types(dataset_types: list[str]) -> list[str]:
    """Map known dataset type string names to enum values or noAssertion."""
    type_values: list[str] = []
    for type_name in dataset_types:
        enum_val = getattr(spdx3.dataset_DatasetType, type_name, None)
        if enum_val is not None:
            type_values.append(enum_val)
    return type_values if type_values else [spdx3.dataset_DatasetType.noAssertion]


def _set_package_fields(
    dataset_pkg: spdx3.dataset_DatasetPackage, meta: DatasetMetadata
) -> None:
    """Set the version, description and download location (with its PURL)
    *meta* states, and the comment on several licences."""
    if meta.further_licenses:
        dataset_pkg.comment = meta.further_licenses.comment
    if meta.version:
        dataset_pkg.software_packageVersion = meta.version
    if meta.description:
        dataset_pkg.description = meta.description
    if meta.download_url:
        dataset_pkg.software_downloadLocation = meta.download_url
        if meta.download_url.startswith(("https://", "http://")):
            dataset_pkg.software_packageUrl = build_generic_purl(
                meta.name, version=meta.version, download_url=meta.download_url
            )


def set_dataset_fields(
    dataset_pkg: spdx3.dataset_DatasetPackage, meta: DatasetMetadata
) -> None:
    """Set each property of *dataset_pkg* that *meta* states, other than its
    name, types, creator and licence: version, description, download
    location (and its PURL), and the dataset profile and privacy fields."""
    _set_package_fields(dataset_pkg, meta)
    byte_size = stated_count(meta.byte_size, meta.name, BYTE_SIZE_FIELD)
    if byte_size is not None:
        dataset_pkg.dataset_datasetSize = byte_size
    if meta.data_collection_process:
        dataset_pkg.dataset_dataCollectionProcess = meta.data_collection_process
    if meta.data_preprocessing:
        dataset_pkg.dataset_dataPreprocessing = list(meta.data_preprocessing)
    if meta.known_bias:
        dataset_pkg.dataset_knownBias = list(meta.known_bias)
    if meta.intended_use:
        dataset_pkg.dataset_intendedUse = meta.intended_use
    if meta.has_sensitive_personal_information is not None:
        presence = _PRESENCE_MAP.get(meta.has_sensitive_personal_information)
        if presence is not None:
            dataset_pkg.dataset_hasSensitivePersonalInformation = presence
    if meta.anonymization_methods:
        dataset_pkg.dataset_anonymizationMethodUsed = list(meta.anonymization_methods)
    if meta.croissant_url:
        ext_ref = spdx3.ExternalRef(
            externalRefType=spdx3.ExternalRefType.other,
            locator=[meta.croissant_url],
            comment="Croissant metadata",
        )
        dataset_pkg.externalRef = [ext_ref]


#: :class:`~pitloom.core.dataset_metadata.DatasetMetadata` fields with no
#: SPDX 3.0.1 dataset property: never written, so their provenance is not.
UNWRITTEN_DATASET_FIELDS = frozenset({"keywords"})


def written_provenance(meta: DatasetMetadata) -> dict[str, str]:
    """*meta*'s provenance without the fields that are not written, nor the
    size when it is not a count."""
    unwritten = UNWRITTEN_DATASET_FIELDS
    if not is_stated_count(meta.byte_size):
        unwritten = unwritten | {BYTE_SIZE_FIELD}
    return {k: v for k, v in meta.provenance.items() if k not in unwritten}


#: A dataset's licence provenance when its metadata records none.
DATASET_LICENSE_SOURCE = "Source: Dataset metadata"


def _build_dataset_package(
    meta: DatasetMetadata,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
) -> spdx3.dataset_DatasetPackage:
    """Build a ``dataset_DatasetPackage`` SPDX 3 element from a
    :class:`~pitloom.core.dataset_metadata.DatasetMetadata`.
    """
    dataset_pkg = spdx3.dataset_DatasetPackage(
        spdxId=generate_spdx_id("DatasetPackage", doc_name=doc_name, doc_uuid=doc_uuid),
        name=meta.name,
        creationInfo=creation_info,
    )
    dataset_pkg.dataset_datasetType = _resolve_dataset_types(meta.dataset_types)
    set_dataset_fields(dataset_pkg, meta)
    return dataset_pkg


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def add_dataset_creator_agent(
    dataset_pkg_spdx_id: str,
    creator_name: str,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    agent_creation_info: spdx3.CreationInfo | None = None,
) -> list[tuple[str, spdx3.Element]]:
    """Link a dataset to the generic Agent of its creator with a publishedBy
    relationship; return the Agent, labelled, when it is minted here and
    nothing when the document already holds one of that name (a model's
    originator, another dataset's creator), which is then the one linked.

    The relationship is stamped with *creation_info* (an enrichment run's, for
    a dataset it added). The Agent is one element for every route that names
    it, so it takes *agent_creation_info* (the document's own; default
    *creation_info*), never the creation info of whichever route built it
    first.
    """
    agent_id, creator_agent = generic_agent(
        creator_name,
        (agent_creation_info or creation_info, doc_name, doc_uuid),
        exporter,
    )
    rel_creator = build_relationship(
        from_id=dataset_pkg_spdx_id,
        to_ids=[agent_id],
        rel_type=spdx3.RelationshipType.publishedBy,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        creation_info=creation_info,
    )
    if rel_creator:
        exporter.add_relationship(rel_creator)
    return [] if creator_agent is None else [(DATASET_CREATOR, creator_agent)]


# pylint: disable-next=too-many-arguments
def add_dataset_license(
    dataset_pkg: spdx3.dataset_DatasetPackage,
    meta: DatasetMetadata,
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    *,
    escapes: StatementEscapes | None = None,
) -> list[tuple[str, spdx3.Element]]:
    """The ``hasDeclaredLicense`` (``hasConcludedLicense`` for a value
    with no source) from *dataset_pkg* to each licence *meta* states,
    in order, with the provenance its reader recorded; the licence
    elements and relationships, labelled for the display-text warning.
    Nothing when *meta* states no licence. *doc* is the creation info,
    document name and uuid; *escapes* the collector of the model citing
    the dataset."""
    if not meta.license:
        return []
    further = meta.further_licenses.texts if meta.further_licenses else ()
    return [
        labelled
        for licence in (meta.license, *further)
        for labelled in add_license_relationships(
            licence,
            require_spdx_id(dataset_pkg),
            meta.provenance.get("license", DATASET_LICENSE_SOURCE),
            doc,
            exporter,
            provenance_config,
            encoder,
            escapes=escapes,
        )
    ]


def _add_dataset_relationships(
    ai_package_spdx_id: str,
    dataset_pkg: spdx3.dataset_DatasetPackage,
    relationship_types: list[str],
    creation_info: spdx3.CreationInfo,
    doc: tuple[str, str, Spdx3JsonExporter],
) -> list[tuple[str, spdx3.Element]]:
    """Add the relationship from the model to *dataset_pkg* for each of
    *relationship_types* to the exporter of *doc* (with the document name and uuid);
    return them, labelled for the display-text warning."""
    doc_name, doc_uuid, exporter = doc
    added: list[tuple[str, spdx3.Element]] = []
    for relationship_type in relationship_types:
        rel = _dataset_relationship(
            ai_package_spdx_id,
            dataset_pkg,
            relationship_type,
            creation_info,
            (doc_name, doc_uuid),
        )
        if rel:
            exporter.add_relationship(rel)
            added.append((DATASET_RELATIONSHIP, rel))
    return added


def _dataset_relationship(
    ai_package_spdx_id: str,
    dataset_pkg: spdx3.dataset_DatasetPackage,
    relationship_type: str,
    creation_info: spdx3.CreationInfo,
    doc: tuple[str, str],
) -> spdx3.Relationship | None:
    """The relationship from the model to *dataset_pkg* for
    *relationship_type*; *doc* is
    the document name and uuid."""
    rel_type, fallback_comment = _name_to_rel(relationship_type)
    rel = build_relationship(
        from_id=ai_package_spdx_id,
        to_ids=[require_spdx_id(dataset_pkg)],
        rel_type=rel_type,
        doc_name=doc[0],
        doc_uuid=doc[1],
        creation_info=creation_info,
    )
    if rel and fallback_comment:
        rel.comment = fallback_comment
    return rel


# pylint: disable-next=too-many-arguments
def add_datasets_for_model(
    ai_package_spdx_id: str,
    datasets: list[DatasetReference],
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    ai_model: AiModelMetadata,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    dataset_creation_info: dict[str, spdx3.CreationInfo] | None = None,
    escapes: StatementEscapes | None = None,
) -> list[tuple[str, spdx3.Element]]:
    """Build a ``dataset_DatasetPackage`` for each dataset and one
    relationship per relationship type the model has to it; return the elements holding
    display text, labelled for
    :func:`~pitloom.assemble.spdx3._ai_package.finish_ai_package`.

    References to one dataset (:mod:`pitloom.core.dataset_merge`) give one
    package, its elements built once; a conflict between them names
    *ai_model* (:func:`dataset_model`).

    Each dataset's name and creator name is cut as *ai_model*'s own name
    is, with the warning naming *ai_model*
    (:func:`~pitloom.assemble.spdx3._ai_package.cap_related_name`).

    *ai_package_spdx_id* is the model package every relationship starts
    from. *dataset_creation_info* maps a dataset name to the ``CreationInfo``
    of the enrichment run that produced it (see
    ``creation_info.build_enrichment_creation_info()``); a dataset with no
    entry, or any dataset when it is ``None``, takes *creation_info*.
    *escapes* is *ai_model*'s collector, for each statement written.
    """
    created: list[tuple[str, spdx3.Element]] = []
    for dataset in merge_dataset_references(datasets, model=dataset_model(ai_model)):
        meta = dataset.metadata
        element_creation_info = next(
            (
                dataset_creation_info[name]
                for name in dataset.names
                if dataset_creation_info and name in dataset_creation_info
            ),
            creation_info,
        )
        dataset_pkg = _build_dataset_package(
            meta, element_creation_info, doc_name, doc_uuid
        )
        dataset_pkg.name = cap_related_name(meta.name, "dataset name", ai_model)
        exporter.object_set.add(dataset_pkg)
        created.append((DATASET, dataset_pkg))
        emit_provenance(
            subject=dataset_pkg,
            provenance=written_provenance(meta),
            creation_info=element_creation_info,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            provenance_config=provenance_config,
            encoder=encoder,
            escapes=escapes,
            source_outcome=meta.source_outcome,
        )

        if str(meta.creator or "").strip():  # a blank creator names no one
            created += add_dataset_creator_agent(
                dataset_pkg_spdx_id=require_spdx_id(dataset_pkg),
                creator_name=cap_related_name(
                    str(meta.creator).strip(), "dataset creator name", ai_model
                ),
                creation_info=element_creation_info,
                doc_name=doc_name,
                doc_uuid=doc_uuid,
                exporter=exporter,
                agent_creation_info=creation_info,
            )

        created += add_dataset_license(
            dataset_pkg,
            meta,
            (element_creation_info, doc_name, doc_uuid),
            exporter,
            provenance_config,
            encoder,
            escapes=escapes,
        )
        created += _add_dataset_relationships(
            ai_package_spdx_id,
            dataset_pkg,
            dataset.relationship_types,
            element_creation_info,
            (doc_name, doc_uuid, exporter),
        )
    return created
