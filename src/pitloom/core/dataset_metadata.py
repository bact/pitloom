# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Format-neutral dataset metadata dataclasses.

These classes are the format-neutral internal representation of dataset
metadata. They have no dependency on any SBOM library, making them easy
to test and to consume from any serialiser.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from pitloom.core.claim import SourceOutcome
from pitloom.core.dataset_passed_over import PassedOverValues
from pitloom.core.value_strength import is_placeholder as _is_placeholder

#: Package comment for a dataset or model whose source lists several licences.
#: Argument: the source (``dataset card``, ``Croissant file``, ...).
SEVERAL_LICENCES_COMMENT = (
    "The %s lists several licences; it does not say whether they combine as AND or OR."
)


def is_placeholder(text: str) -> bool:
    """Whether *text* is ``unknown``, ``NOASSERTION`` or ``N/A`` (any case),
    a value that is not a claim: the ``dataset`` row of
    :mod:`pitloom.core.value_strength`. ``NONE`` is not one: for a licence
    it is a statement."""
    return _is_placeholder("dataset", text)


#: A field set and copied only together with the one it follows, from the
#: same source: :class:`DatasetMetadata` field -> its follower.
FOLLOWER_FIELDS: dict[str, str] = {"license": "further_licenses"}

#: The :class:`DatasetMetadata` fields with no SPDX 3.0.1 dataset property:
#: never written, so their provenance is not, and a conflict has no record.
UNWRITTEN_DATASET_FIELDS: Final = frozenset({"keywords"})

#: The provenance key of :attr:`DatasetMetadata.dataset_types`, singular as
#: every key Pitloom writes.
DATASET_TYPE_KEY: Final = "dataset_type"
#: The provenance key of :attr:`DatasetMetadata.creator`: the SPDX property it
#: is written to, ``originatedBy``.
DATASET_CREATOR_KEY: Final = "originated_by"
#: The :class:`DatasetMetadata` fields whose provenance key is spelt here.
_PROVENANCE_KEYS: Final[dict[str, str]] = {
    "dataset_types": DATASET_TYPE_KEY,
    "creator": DATASET_CREATOR_KEY,
}


def provenance_key(field_name: str) -> str:
    """The key of :attr:`DatasetMetadata.provenance` that the field
    *field_name* has."""
    return _PROVENANCE_KEYS.get(field_name, field_name)


@dataclass(frozen=True)
class FurtherLicences:
    """The licences a source lists after the first, in its order."""

    #: Each licence text, none repeating the first or another.
    texts: tuple[str, ...]
    #: The source that lists them, as :data:`SEVERAL_LICENCES_COMMENT`
    #: names it.
    lister: str

    @property
    def comment(self) -> str:
        """The note that the source does not say how the licences combine."""
        return SEVERAL_LICENCES_COMMENT % self.lister


@dataclass
# pylint: disable-next=too-many-instance-attributes
class DatasetMetadata:
    """Metadata describing a dataset.

    Fields align with the SPDX 3.0 Dataset profile where applicable.
    See: https://spdx.github.io/spdx-spec/v3.0/model/Dataset/Classes/DatasetPackage/

    Also draws on the Croissant RAI extension for responsible AI fields.
    See: https://docs.mlcommons.org/croissant/docs/croissant-rai-spec.html

    Attributes:
        name: Dataset name (required).
        version: Dataset version string.
        description: Human-readable description.
        download_url: URL where the dataset can be obtained.
            Maps to SPDX 3: ``software_downloadLocation``.
        license: SPDX license expression or license URL; of a source
            listing several, the first.
        further_licenses: The licences the same source lists after
            :attr:`license`; set and copied only together with it.
        keywords: Topic keywords.
        creator: Name of the individual or organisation that created the dataset.
            Maps to SPDX 3: ``originatedBy``; its :attr:`provenance` key is
            ``originated_by``.
        dataset_types: Dataset modality/type strings matching SPDX
            ``dataset_DatasetType`` enum names (e.g. ``["text", "numeric"]``).
            Valid values: ``audio``, ``categorical``, ``graph``, ``image``,
            ``numeric``, ``other``, ``sensor``, ``structured``, ``syntactic``,
            ``text``, ``timeseries``, ``timestamp``, ``video``.
            Maps to SPDX 3: ``dataset_datasetType``.
        byte_size: Size in bytes. Maps to SPDX 3.0.1
            ``dataset_datasetSize`` (3.1: ``byteSize``). No reader sets it
            yet: a library caller supplies it. A record count is not a size.
        data_collection_process: Free-text description of how data was collected.
            Maps to SPDX 3: ``dataset_dataCollectionProcess``.
        data_preprocessing: List of preprocessing steps applied.
            Maps to SPDX 3: ``dataset_dataPreprocessing``.
        known_bias: Known biases present in the dataset.
            Maps to SPDX 3: ``dataset_knownBias``.
        intended_use: Description of intended use cases.
            Maps to SPDX 3: ``dataset_intendedUse``.
        has_sensitive_personal_information: One of ``"yes"``, ``"no"``,
            ``"noAssertion"``, or ``None`` when unknown.
            Maps to SPDX 3: ``dataset_hasSensitivePersonalInformation``
            (``PresenceType`` enum).
        anonymization_methods: Anonymisation techniques applied.
            Maps to SPDX 3: ``dataset_anonymizationMethodUsed``.
        croissant_url: URL of the Croissant JSON-LD metadata document.
            Stored as an ``ExternalRef`` in the SPDX element when present.
        provenance: Field-level provenance, keyed by field name.
    """

    name: str

    version: str | None = None
    description: str | None = None
    download_url: str | None = None
    license: str | None = None
    further_licenses: FurtherLicences | None = None
    keywords: list[str] = field(default_factory=list)
    creator: str | None = None

    # SPDX Dataset profile fields
    dataset_types: list[str] = field(default_factory=list)
    byte_size: int | None = None
    data_collection_process: str | None = None
    data_preprocessing: list[str] = field(default_factory=list)
    known_bias: list[str] = field(default_factory=list)
    intended_use: str | None = None

    # "yes", "no", "noAssertion", or None (maps to PresenceType enum)
    has_sensitive_personal_information: str | None = None
    anonymization_methods: list[str] = field(default_factory=list)

    # URL of the Croissant JSON-LD source document; emitted as ExternalRef.
    croissant_url: str | None = None

    # Provenance tracking: field name -> source description
    provenance: dict[str, str] = field(default_factory=dict)

    # What happened at each source of this dataset that gave nothing (a
    # request that failed, a lookup not made), in the order tried; written
    # in the provenance statement's list ``source_outcome``.
    source_outcome: list[SourceOutcome] = field(default_factory=list)

    # What other references to this dataset state that differs.
    passed_over: PassedOverValues = field(default_factory=PassedOverValues)


@dataclass
class DatasetReference:
    """A dataset linked to an AI model by a typed relationship.

    ``relationship_type`` is the dataset's role as its source states it,
    the name of an SPDX 3 ``RelationshipType``, a plain string, kept as
    precise as stated. ``"trainedOn"`` and ``"testedOn"`` map directly to
    the SPDX 3.0.1 relationship types. ``"finetunedOn"`` and
    ``"pretrainedOn"`` map to ``trainedOn``, and ``"validatedOn"`` and
    ``"evaluatedOn"`` to ``testedOn``, the nearest true SPDX 3.0.1 types,
    with the comment ``dataset role: <role>``
    (:mod:`pitloom.assemble.spdx3.dataset_roles`).

    Attributes:
        relationship_type: The type of the model-to-dataset relationship.
            Recognised values: ``"trainedOn"``, ``"testedOn"``,
            ``"finetunedOn"``, ``"validatedOn"``, ``"pretrainedOn"``,
            ``"evaluatedOn"``.  Any
            other value maps to ``other``, with a comment naming it.
        metadata: Extracted dataset metadata.
        said_conflicts: The fields whose ``dataset-conflict`` warning the
            route that built this reference already said for its dataset
            (a GGUF reader folding two entries of one dataset), so the
            assembler's fold by name does not say them again. Empty for a
            route that said none.
    """

    relationship_type: str
    metadata: DatasetMetadata
    said_conflicts: frozenset[str] = frozenset()


__all__ = [
    "DATASET_TYPE_KEY",
    "FOLLOWER_FIELDS",
    "SEVERAL_LICENCES_COMMENT",
    "DatasetMetadata",
    "DatasetReference",
    "FurtherLicences",
    "is_placeholder",
    "provenance_key",
]
