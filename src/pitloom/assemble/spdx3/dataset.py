# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Dataset package and relationship creation for SPDX 3 SBOM documents."""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Sequence

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._agents import (
    Doc,
    add_originated_by,
    generic_agent,
)
from pitloom.assemble.spdx3._ai_package import cap_related_name
from pitloom.assemble.spdx3._display_text import (
    DATASET,
    DATASET_CREATOR,
    DATASET_RELATIONSHIP,
    StatementEscapes,
)
from pitloom.assemble.spdx3._license_elements import LicenceDoc
from pitloom.assemble.spdx3._license_package_claims import with_stated_licences
from pitloom.assemble.spdx3.dataset_roles import is_blank_role, role_relationships
from pitloom.assemble.spdx3.deps_license import add_stated_license
from pitloom.assemble.spdx3.provenance import ProvenanceEncoder, emit_provenance
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim.entry import entry_claims
from pitloom.core.dataset_merge import dataset_model, merge_dataset_references
from pitloom.core.dataset_metadata import (
    DatasetMetadata,
    DatasetReference,
    provenance_key,
)
from pitloom.core.dataset_names import dataset_key
from pitloom.core.evidence import BYTE_SIZE_FIELD
from pitloom.core.invalid_claim import caller_entry
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.purl import build_generic_purl
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract.dataset.values import (
    is_over_count_cap,
    is_stated_count,
    stated_count,
    url_of,
)
from pitloom.messages.datasets import (
    BLANK_ROLE,
    NOT_TEXT_ROLE,
    warn_dataset_field,
)

log = logging.getLogger(__name__)

# PresenceType mapping for has_sensitive_personal_information.
# PresenceType members are plain str NamedIndividual IRIs, not an enum type.
_PRESENCE_MAP: dict[str, str] = {
    "yes": spdx3.PresenceType.yes,
    "no": spdx3.PresenceType.no,
    "noAssertion": spdx3.PresenceType.noAssertion,
}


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
    size when it is not a count, and with the claim of each licence
    (:func:`~pitloom.assemble.spdx3._license_package_claims.\
with_stated_licences`); a size over the largest number the SBOM
    can hold is ``not-measured`` (:func:`_unwritten_size`)."""
    written = {
        k: v for k, v in meta.provenance.items() if k not in UNWRITTEN_DATASET_FIELDS
    }
    written = with_stated_licences(written, meta.license, meta.further_licenses)
    if is_stated_count(meta.byte_size):
        return written
    stated = written.pop(BYTE_SIZE_FIELD, "")
    if is_over_count_cap(meta.byte_size):
        written[BYTE_SIZE_FIELD] = _unwritten_size(stated)
    return written


def _unwritten_size(stated: object) -> str:
    """The entry of a size whose source states a number too large to write,
    *stated* that size's own entry: ``not-measured``,
    ``over-size-number-limit``, as a measured size of that kind has. Its
    source is that of each claim of *stated*, once. For an entry that is no
    claim it is the library caller (no reader gives a size), whose own words
    are the ``Note``.

    Raises:
        pitloom.messages.CodedValueError: What is left of a claim of
            *stated* breaks a rule (``claim-invalid/entry``).
    """
    claims = entry_claims(stated) if isinstance(stated, cm.ClaimText) else None
    if claims:
        left = dict.fromkeys(_not_written(claim) for claim in claims)
        return caller_entry(*left)
    own_words = str(stated) if isinstance(stated, str) and stated else None
    return claims_entry(_not_written(caller_claim(BYTE_SIZE_FIELD, own_words)))


def _not_written(claim: cm.Claim) -> cm.Claim:
    """What is left of *claim*, of a size, when its number is not written."""
    return cm.Claim(
        field=BYTE_SIZE_FIELD,
        source=claim.source,
        asserter=cm.SBOM_TOOL,
        basis=cm.NOT_MEASURED,
        reason=cm.REASON_OVER_SIZE_NUMBER_LIMIT,
        note=claim.note,
    )


#: The URL fields of a :class:`~pitloom.core.dataset_metadata.DatasetMetadata`.
_URL_FIELDS = ("download_url", "croissant_url")


def _with_usable_urls(datasets: Sequence[DatasetReference]) -> list[DatasetReference]:
    """*datasets*, each URL field that states no URI
    (:func:`~pitloom.extract.dataset.values.url_of`) unset, its provenance
    with it, so another reference to the dataset may still state one; one
    ``WARNING:`` (``dataset-field-invalid``) per dataset and field. A
    model reader hands over checked URLs: this is for a library caller's."""
    kept: list[DatasetReference] = []
    said: set[tuple[str, str]] = set()
    for dataset in datasets:
        meta = dataset.metadata
        for field in _URL_FIELDS:
            stated = getattr(meta, field)
            url, problem = url_of(stated, any_uri=True)
            if url == stated:
                continue
            provenance = dict(meta.provenance)
            if url is None:
                provenance.pop(provenance_key(field), None)
            meta = dataclasses.replace(meta, provenance=provenance)
            setattr(meta, field, url)
            at = (dataset_key(meta.name), field)
            if problem is not None and at not in said:
                said.add(at)
                warn_dataset_field(log, problem, meta.name, field, stated)
        kept.append(dataclasses.replace(dataset, metadata=meta))
    return kept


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


def add_dataset_creator_agent(
    dataset_pkg: spdx3.dataset_DatasetPackage,
    creator_name: str,
    doc: Doc,
    exporter: Spdx3JsonExporter,
) -> list[tuple[str, spdx3.Element]]:
    """Add the generic Agent of *creator_name* to *dataset_pkg*'s
    ``originatedBy``; return the Agent, labelled, when it is minted here and
    nothing when the document already holds one of that name (a model's
    originator, another dataset's creator), which is then the one named.

    *doc* is the creation info, document name and uuid. The Agent is one
    element for every route that names it, so its creation info is the
    document's own, never the one of an enrichment run.
    """
    agent_id, creator_agent = generic_agent(creator_name, doc, exporter)
    add_originated_by(dataset_pkg, [agent_id])
    return [] if creator_agent is None else [(DATASET_CREATOR, creator_agent)]


def add_dataset_license(
    dataset_pkg: spdx3.dataset_DatasetPackage,
    meta: DatasetMetadata,
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
) -> list[tuple[str, spdx3.Element]]:
    """The ``hasDeclaredLicense`` from *dataset_pkg* to each licence
    *meta* states, in order; the licence elements and relationships, labelled for the
    display-text warning. Their claims are the dataset's
    (:func:`written_provenance`). Nothing when *meta* states no licence.
    *doc* is the creation info, document name and uuid."""
    if not meta.license:
        return []
    further = meta.further_licenses.texts if meta.further_licenses else ()
    dataset_id = require_spdx_id(dataset_pkg)
    return [
        labelled
        for licence in (meta.license, *further)
        for labelled in add_stated_license(licence, dataset_id, doc, exporter)
    ]


def _warn_unstated_roles(roles: Sequence[object], source: str) -> None:
    """The one ``WARNING:`` (``dataset-field-invalid``) for a role of *roles*
    of the dataset *source* that is not text, and the one for a blank role:
    each names no role, so is written as ``other``
    (:func:`~pitloom.assemble.spdx3.dataset_roles.role_relationships`)."""
    not_text = [role for role in roles if not isinstance(role, str)]
    if not_text:
        warn_dataset_field(log, NOT_TEXT_ROLE, source, "relationship_type", not_text[0])
    if any(isinstance(role, str) and is_blank_role(role) for role in roles):
        warn_dataset_field(log, BLANK_ROLE, source, "relationship_type")


def _add_dataset_relationships(
    ai_package_spdx_id: str,
    dataset_pkg: spdx3.dataset_DatasetPackage,
    relationship_types: list[str],
    creation_info: spdx3.CreationInfo,
    doc: tuple[str, str, Spdx3JsonExporter],
) -> list[tuple[str, spdx3.Element]]:
    """Add the relationships from the model to *dataset_pkg* for the roles
    *relationship_types* (one per SPDX 3.0.1 type,
    :func:`~pitloom.assemble.spdx3.dataset_roles.role_relationships`) to
    the exporter of *doc* (with the document name and uuid); return them,
    labelled for the display-text warning."""
    doc_name, doc_uuid, exporter = doc
    added: list[tuple[str, spdx3.Element]] = []
    for rel_type, comment in role_relationships(relationship_types):
        rel = build_relationship(
            from_id=ai_package_spdx_id,
            to_ids=[require_spdx_id(dataset_pkg)],
            rel_type=rel_type,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            creation_info=creation_info,
        )
        if rel:
            if comment is not None:
                rel.comment = comment
            exporter.add_relationship(rel)
            added.append((DATASET_RELATIONSHIP, rel))
    return added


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
    for dataset in merge_dataset_references(
        _with_usable_urls(datasets), model=dataset_model(ai_model)
    ):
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
                dataset_pkg,
                cap_related_name(
                    str(meta.creator).strip(), "dataset creator name", ai_model
                ),
                (creation_info, doc_name, doc_uuid),
                exporter,
            )

        created += add_dataset_license(
            dataset_pkg,
            meta,
            (element_creation_info, doc_name, doc_uuid),
            exporter,
        )
        _warn_unstated_roles(dataset.relationship_types, meta.name)
        created += _add_dataset_relationships(
            ai_package_spdx_id,
            dataset_pkg,
            dataset.relationship_types,
            element_creation_info,
            (doc_name, doc_uuid, exporter),
        )
    return created
