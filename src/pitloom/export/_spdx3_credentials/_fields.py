# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fields the credential check reads and how
(:mod:`pitloom.export._spdx3_credentials`): the SPDX 3 field tables, the
detector's reading of each, and the separators and escapes of Pitloom's JSON
statements and provenance comment.

See also: :mod:`pitloom.export._spdx3_credentials._find` (the walk that
reads them) and :mod:`pitloom.export._spdx3_credentials._check` (the check).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from pitloom.core.claim import FIELDS_SCHEMA_V1, FIELDS_SCHEMA_V2, SCHEMA_BASE

__all__ = [
    "ENTRY_SEPARATOR",
    "FIELD_SEPARATOR",
    "IDENTIFIER_READING",
    "JSON_CONTENT_TYPE",
    "NOTE_READING",
    "NOTE_SEPARATOR",
    "NOT_READ",
    "PITLOOM_SCHEMA_PREFIX",
    "PROVENANCE_COMMENT_PREFIX",
    "NOTE_MAPS",
    "CLAIM_COMMENT_PREFIX",
    "REFERENCE_FIELDS",
    "SOURCE_OUTCOME_COMMENT_PREFIX",
    "STATEMENT_ID_KEYS",
    "URL_FIELDS",
    "URL_READING",
    "VALUE_FIELDS",
    "Reading",
    "is_path_key",
    "is_prose_key",
]


@dataclass(frozen=True)
class Reading:
    """How the detector reads a field
    (:func:`~pitloom.core.url_masking.find_url_credentials`)."""

    scp: bool = True
    account: bool = True
    embedded: bool = False


#: An identifier Pitloom or a merged document stores: read for a URL or a
#: token anywhere in it, at each percent-decode depth (an id minted from a
#: name encodes it). An ``ssh`` or ``git`` account name alone (``git@``) is
#: weak, as in a URL field: a model named ``ssh://git@github.com/o/m``
#: names no credential. (The ID registry's key and id read it so too; its
#: namespace refuses it.)
IDENTIFIER_READING: Final = Reading(embedded=True)
#: A URL field of an SBOM.
URL_READING: Final = Reading()

#: Each reference field of the SPDX 3.0.1 model (an ``ObjectProp``: an
#: element, agent, tool, creation information or other object), read as an
#: id when it holds one (an IRI or a blank node) rather than the object
#: inline: a merged or given SBOM can name an IRI no element defines, which
#: is written as it stands. A drift test keeps the list whole.
REFERENCE_FIELDS: Final = frozenset(
    {
        *("ai_energyConsumption", "ai_finetuningEnergyConsumption"),
        *("ai_hyperparameter", "ai_inferenceEnergyConsumption", "ai_metric"),
        *("ai_metricDecisionThreshold", "ai_trainingEnergyConsumption"),
        *("build_configSourceDigest", "build_environment", "build_parameter"),
        *("createdBy", "createdUsing", "creationInfo", "dataLicense"),
        *("dataset_sensor", "definingArtifact", "element"),
        *("expandedlicensing_member", "expandedlicensing_subjectAddition"),
        "expandedlicensing_subjectExtendableLicense",
        *("expandedlicensing_subjectLicense", "extension"),
        *("extension_cdxProperty", "externalIdentifier", "externalRef", "from"),
        *("import", "namespaceMap", "originatedBy", "rootElement"),
        *("security_assessedElement", "simplelicensing_customIdToUri"),
        *("software_byteRange", "software_contentIdentifier"),
        *("software_lineRange", "software_snippetFromFile", "subject"),
        *("suppliedBy", "to", "verifiedUsing"),
    }
)

#: Each field read, by compact JSON-LD name, wherever it stands in an
#: element (a nested ``ExternalRef`` or ``NamespaceMap`` included), and how;
#: a reference field (:data:`REFERENCE_FIELDS`) is read when it holds a
#: string, the object inline is walked.
#: ``identifier`` is read whatever its ``externalIdentifierType``: a model's
#: DOI is ``other``, and no CPE, SWID, gitoid, SWHID, email address or
#: advisory id is a URL holding a credential as a whole value.
URL_FIELDS: Final[dict[str, Reading]] = {
    "spdxId": IDENTIFIER_READING,
    "@id": IDENTIFIER_READING,
    "externalSpdxId": IDENTIFIER_READING,
    "namespace": IDENTIFIER_READING,
    # A location hint may be a file path such as ``meet-10:30@ab:c.json``.
    "locationHint": Reading(scp=False),
    "software_downloadLocation": URL_READING,
    "software_homePage": URL_READING,
    "software_packageUrl": URL_READING,
    "software_contentIdentifierValue": URL_READING,
    "locator": URL_READING,
    "identifierLocator": URL_READING,
    "identifier": URL_READING,
    "expandedlicensing_seeAlso": URL_READING,
    "build_configSourceUri": URL_READING,
    "build_buildType": URL_READING,
    "security_locator": URL_READING,
    **dict.fromkeys(sorted(REFERENCE_FIELDS), IDENTIFIER_READING),
}

#: Each field whose string is a value Pitloom may mask a part of
#: (:mod:`pitloom.export._spdx3_credentials._mask`): a URL, a name (but a
#: file's, its path, and a licence's that is its text) or a version. No
#: other field's string is changed: an id's, or free text.
VALUE_FIELDS: Final = frozenset(
    {
        *(key for key, reading in URL_FIELDS.items() if reading is URL_READING),
        *("name", "software_packageVersion"),
    }
)
#: The keys of Pitloom's statements that hold an id of the SBOM.
STATEMENT_ID_KEYS: Final = frozenset({"element", "namespace", "ref", "unified"})
#: How the last word of a key that names a field of free text ends, in a
#: statement or the element field it is copied from (``description``,
#: ``general.license``, ``software_copyrightText``).
_PROSE_ENDINGS: Final = (
    *("description", "summary", "comment", "readme"),
    *("license", "licence", "licensetext", "licencetext"),
    *("copyright", "copyrighttext"),
)
#: The same of a key that holds where a value was read: a file's path or a
#: URL.
_PATH_ENDINGS: Final = (
    *("source", "location", "container", "listed", "fragment"),
    *("file", "path"),
)


def _last_word(key: str) -> str:
    """The last dotted part of *key*, in lower case, its ``_`` and ``-``
    dropped (``general.license_text`` is ``licensetext``)."""
    return key.rpartition(".")[2].lower().replace("_", "").replace("-", "")


def is_prose_key(key: str) -> bool:
    """Whether *key* names a field of free text."""
    return _last_word(key).endswith(_PROSE_ENDINGS)


def is_path_key(key: str) -> bool:
    """Whether *key* holds where a value was read."""
    return _last_word(key).endswith(_PATH_ENDINGS)


#: The ``anyURI`` fields of the SPDX 3.0.1 model not read, each with why.
#: Every ``anyURI`` field is in :data:`URL_FIELDS` or here (a drift test).
NOT_READ: Final[dict[str, str]] = {}

#: How every ``schema`` of a JSON statement Pitloom writes starts
#: (:data:`pitloom.core.claim.SCHEMA_BASE`; a test keeps every marker under
#: it). A statement of another schema, a marker of an earlier Pitloom
#: release among them, is not read.
PITLOOM_SCHEMA_PREFIX: Final = SCHEMA_BASE
JSON_CONTENT_TYPE: Final = "application/json"
#: Pitloom's field provenance statements, each with the pointer of the map
#: whose entries of today's form join their notes (:data:`NOTE_SEPARATOR`):
#: version 1 ``fields`` (a statement of a fragment written before the claim
#: form), version 2 ``legacy`` (a claim record's ``note`` is one value).
NOTE_MAPS: Final[dict[str, str]] = {
    FIELDS_SCHEMA_V1: "/fields/",
    FIELDS_SCHEMA_V2: "/legacy/",
}
#: A string of Pitloom's statement or provenance comment is read as a URL
#: field: a dependency's direct reference (``foo @ https://h/x``) is stated
#: whole in a note, a model's ``source_url`` in its artifact metadata.
NOTE_READING: Final = Reading()
#: How :func:`pitloom.core.provenance.parse_provenance_value` joins notes.
NOTE_SEPARATOR: Final = " | "

#: How Pitloom's provenance comment line starts
#: (:data:`pitloom.assemble.spdx3.provenance.PROVENANCE_COMMENT_PREFIX`; not
#: imported, since ``assemble`` imports this package; a test keeps the two
#: equal). A comment line that does not start with it is prose, never read.
PROVENANCE_COMMENT_PREFIX: Final = "Metadata provenance: "
#: How its line of claim strings starts
#: (:data:`pitloom.assemble.spdx3._provenance_comment.CLAIM_COMMENT_PREFIX`;
#: a test keeps the two equal).
CLAIM_COMMENT_PREFIX: Final = "Metadata provenance/2: "
#: How the comment line of one source outcome starts
#: (:data:`pitloom.assemble.spdx3._provenance_comment.SOURCE_OUTCOME_COMMENT_PREFIX`;
#: a test keeps the two equal).
SOURCE_OUTCOME_COMMENT_PREFIX: Final = "Source outcome/1: "
#: How that line joins its ``field: source`` entries, and each field to its
#: source (:func:`pitloom.assemble.spdx3.provenance.provenance_comment_line`).
ENTRY_SEPARATOR: Final = "; "
FIELD_SEPARATOR: Final = ": "
