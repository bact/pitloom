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

import re
from dataclasses import dataclass, replace
from functools import cache
from typing import Any, Final, NamedTuple

from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.field_origin import URL_RECORD_NAMES

__all__ = [
    "COPIED_SCHEMA_PREFIXES",
    "COPYING_SCHEMA_PREFIXES",
    "ENTRY_SEPARATOR",
    "FIELD_SEPARATOR",
    "IDENTIFIER_READING",
    "JSON_CONTENT_TYPE",
    "KEY_READING",
    "NAME_READING",
    "NOTE_READING",
    "NOTE_SEPARATOR",
    "NOT_READ",
    "OF_FIELD_KEYS",
    "KeyPath",
    "LONGEST_LICENCE_LINE",
    "PITLOOM_SCHEMA_PREFIX",
    "PROSE_FIELDS",
    "PROSE_READING",
    "CLAIM_COMMENT_PREFIX",
    "REFERENCE_FIELDS",
    "SOURCE_OUTCOME_COMMENT_PREFIX",
    "STATEMENT_ID_KEYS",
    "STATEMENT_TEXT_READING",
    "TEXT_READING",
    "TOKEN_READING",
    "URL_FIELDS",
    "URL_READING",
    "VALUE_FIELDS",
    "Reading",
    "is_text_name",
    "is_url_record_field",
    "is_value_key",
    "with_tokens",
]


@dataclass(frozen=True)
class Reading:
    """How the detector reads a field
    (:func:`~pitloom.core.url_masking.find_url_credentials`)."""

    scp: bool = True
    account: bool = True
    embedded: bool = False
    #: Read as one value, in which white space ends nothing.
    whole: bool = True
    #: Each word is read too, for a URL's user information or secret
    #: parameter anywhere in it, at each percent-decode depth
    #: (:func:`~pitloom.export._spdx3_credentials._hit.read_hit`): the PURL
    #: ``pkg:pypi/https://u:p@h/x``, ``-e git+https://u:p@h/x``.
    words: bool = False
    #: With *words*, an access token and an scp-style address with a password
    #: in a word are told too, in a field that holds a URL and no prose.
    every: bool = False
    #: Only a URL's credential is told: no access token's shape and nothing
    #: weak, in a field whose type is no URL.
    urls_only: bool = False
    #: A line names the credential alone, never the text around it
    #: (:func:`~pitloom.export._spdx3_credentials._hit.quoted`).
    hit_only: bool = False
    #: An access token anywhere in it is told too, by the token alone: text
    #: Pitloom writes, none it copies (:attr:`KeyPath.copied`).
    tokens: bool = False


#: An identifier Pitloom or a merged document stores: read for a URL or a
#: token anywhere in it, at each percent-decode depth (an id minted from a
#: name encodes it). An ``ssh`` or ``git`` account name alone (``git@``) is
#: weak, as in a URL field: a model named ``ssh://git@github.com/o/m``
#: names no credential. (The ID registry's key and id read it so too; its
#: namespace refuses it.)
IDENTIFIER_READING: Final = Reading(embedded=True)
#: Text of a statement of Pitloom that cannot be read, read as free text.
STATEMENT_TEXT_READING: Final = Reading(embedded=True, hit_only=True)
#: A URL field of an SBOM.
URL_READING: Final = Reading(words=True, every=True)
#: A name or a version, which a source may make a URL: as one value and by
#: its words. No scp-style address: ``meet-10:30@ab:c.json`` names a file.
NAME_READING: Final = Reading(scp=False, words=True, urls_only=True)
#: A package's version, which names no file: an scp-style address too.
VERSION_READING: Final = Reading(words=True, urls_only=True)
#: Any other string: by its words only, as ``see https://h.example, or mail
#: a@h.example`` read as one value has a user information.
TEXT_READING: Final = Reading(scp=False, whole=False, words=True, urls_only=True)
#: Prose, in a statement or an SBOM that is read in every string: only as one
#: value.
PROSE_READING: Final = Reading()


@cache
def with_tokens(reading: Reading) -> Reading:
    """*reading*, with :attr:`Reading.tokens`."""
    return replace(reading, tokens=True)


#: A string in which an access token alone is looked for.
TOKEN_READING: Final = Reading(whole=False, tokens=True)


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
    "locationHint": Reading(scp=False, words=True),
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

#: A capital inside a name, before which its snake_case has a ``_``.
_CAPITAL_RE: Final = re.compile(r"(?<=[a-z0-9])([A-Z])")


def _snake_case(name: str) -> str:
    """The camel-case *name* as a conflict record names a field."""
    return _CAPITAL_RE.sub(r"_\1", name).lower()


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
#: Each element field of free text, where a header's credential that stands
#: alone is masked too; no name, version, type or hash is one.
FREE_TEXT_FIELDS: Final = frozenset(
    {
        *("comment", "description", "summary", "statement"),
        *("simplelicensing_licenseText", "software_attributionText"),
        *("software_copyrightText", "software_sourceInfo"),
        *("ai_informationAboutApplication", "ai_informationAboutTraining"),
        *("ai_limitation", "ai_modelExplainability"),
        *("ai_modelDataPreprocessing", "dataset_dataCollectionProcess"),
        *("dataset_dataPreprocessing", "dataset_intendedUse"),
    }
)
#: The fields not read, whose text is prose of the project, a model or a
#: licence: a README's example URL in one must not stop a build. Every other
#: string of an element is read (a test puts a credential in each string
#: property the SPDX bindings have). Those of :data:`FREE_TEXT_FIELDS` but
#: ``comment`` and ``statement``, which Pitloom writes too.
PROSE_FIELDS: Final = FREE_TEXT_FIELDS - {"comment", "statement"}
#: How the ``schema`` of the statement starts that holds a model's own metadata
#: and nothing of Pitloom's.
COPIED_SCHEMA_PREFIXES: Final = (f"{SCHEMA_BASE}artifact-metadata/",)
#: How the ``schema`` of a statement starts that copies text of a source: a
#: string in it is prose but at a key of :func:`is_value_key`.
COPYING_SCHEMA_PREFIXES: Final = (
    *COPIED_SCHEMA_PREFIXES,
    f"{SCHEMA_BASE}conflict/",
    f"{SCHEMA_BASE}enrichment/",
)
#: A licence value that is an expression, or meant as one: a
#: ``LicenseRef-``, or an operator right before a URL or PURL. An operator
#: elsewhere is a capital word of a licence's text (``PURPOSE AND ...``).
_EXPRESSION_RE: Final = re.compile(
    r"\A\s*LicenseRef-|(?<!\S)(?:AND|OR|WITH)[ \t(]+[^\s()]*[:/]"
)


#: How many characters a licence value of one line may have to be read by its
#: words: a longer one is a licence's whole text.
LONGEST_LICENCE_LINE: Final = 500


def claim_text_reading(field: str, value: str) -> Reading:
    """How *value*, claimed of the free-text *field*, is read: a licence of one
    line (:data:`LONGEST_LICENCE_LINE`) or an expression by its words too
    (``Acme (https://u:p@h)``), any other as prose."""
    if field != "license":
        return PROSE_READING
    line = value.strip()
    is_line = len(line) <= LONGEST_LICENCE_LINE and len(line.splitlines()) == 1
    if is_line or _EXPRESSION_RE.search(value):
        return NOTE_READING
    return PROSE_READING


#: The ``field`` of a conflict record whose values are free text.
FREE_TEXT_RECORD_FIELDS: Final = frozenset(
    {"comment", "copyright_text", "description", "license", "source_info", "summary"}
)

#: The keys of Pitloom's statements that hold an id of the SBOM.
STATEMENT_ID_KEYS: Final = frozenset({"element", "namespace", "ref", "unified"})
#: The keys of Pitloom's statements and comment that hold a value of the
#: field the record is of (``field``, else the key the record stands under).
OF_FIELD_KEYS: Final = frozenset({"after", "before", "value", "written"})


def _plain_key(key: str) -> str:
    """*key* in lower case, without its ``_`` and ``-``."""
    return key.lower().replace("_", "").replace("-", "")


def is_text_name(parent: dict[str, Any], key: str) -> bool:
    """Whether *key* of *parent* is the name of a licence text: its first
    words."""
    return key == "name" and parent.get("type") == "simplelicensing_SimpleLicensingText"


#: The keys that hold a name, a version or a link: Pitloom's own fields, the
#: SPDX fields of :data:`VALUE_FIELDS`, and what model files and model cards
#: use (as :func:`_plain_key` writes them).
_VALUE_KEYS: Final = frozenset(
    _plain_key(key)
    for key in (
        *VALUE_FIELDS,
        *("name", "basename", "title", "author", "organization", "finetune"),
        *("quantized_by", "originator", "version", "size_label", "uuid", "doi"),
        *("url", "repo_url", "project_url", "download_url", "source_url", "link"),
        *("homepage", "website", "repository", "dataset", "datasets"),
        *("base_model", "base_models", "dependency_version", "download_location"),
        *("model_name", "_name_or_path", "model_id", "repo_id", "ss_sd_model_name"),
        *("license_name", "license_link", "producer_name", "producer_version"),
        *("writing_tool", "writing_tool_version", "format_version"),
    )
)
#: What parts a key: a dot, an index in brackets.
_KEY_PARTS_RE: Final = re.compile(r"[.\[\]]+")


def is_value_key(key: str) -> bool:
    """Whether the last part of *key*, indexes dropped
    (``general.base_model.0.name``, ``datasets[1]``), is the whole name of a
    key that holds a name, a version or a link; any other key's string is
    free text."""
    parts = [p for p in _KEY_PARTS_RE.split(key) if p and not p.isdigit()]
    return bool(parts) and _plain_key(parts[-1]) in _VALUE_KEYS


#: The ``field`` names of a conflict record whose value is a URL: those of
#: the SPDX fields read as one, less the profile, and Pitloom's own (a test
#: compares them with the names a merge writes).
_URL_RECORD_FIELDS: Final[frozenset[str]] = frozenset(
    {
        "project_url",
        *(
            URL_RECORD_NAMES.get(key) or _snake_case(key.split("_", 1)[-1])
            for key, reading in URL_FIELDS.items()
            if reading is URL_READING
        ),
    }
)


def is_url_record_field(name: str) -> bool:
    """Whether *name*, the ``field`` of a conflict record or statement
    (``home_page_url``, ``project_url.Docs``), holds a URL: white space is then
    part of the value. Any other field's value is text (a model's own
    ``hyperparameter.url`` too), a URL in it ending at white space."""
    head, _, _ = name.partition(".")
    return name in _URL_RECORD_FIELDS or head == "project_url"


class KeyPath(NamedTuple):
    """What the keys down to an object, a list or a string of a statement or
    a comment line say of it, made one key at a time (:meth:`below`), so a
    deep string costs one step."""

    #: The nearest key, an index of a list passed over.
    last: str = ""
    #: The first key that names a field of prose, ``""`` for none.
    prose: str = ""
    #: Whether a key names a field that holds a name, a version or a link.
    named: bool = False

    def below(self, key: str, *, string: bool = False) -> KeyPath:
        """The path of *key* under this one; of a *string*, whose own key
        only :attr:`last` tells of, :attr:`named` is that of what holds it."""
        if key.isdigit():
            return self
        named = self.named or (
            not string and (is_value_key(key) or is_url_record_field(key))
        )
        prose = self.prose or (key if key in FREE_TEXT_RECORD_FIELDS else "")
        return KeyPath(key, prose, named)

    @property
    def copied(self) -> bool:
        """Whether a string here is text of a source, which Pitloom copies:
        the value of a field that is no name, version or link, or one a
        conflict record lists (its path names no field), which states a
        credential masked. A ``note`` is Pitloom's own."""
        return self.last in OF_FIELD_KEYS and not self.named


#: The ``anyURI`` fields of the SPDX 3.0.1 model not read, each with why.
#: Every ``anyURI`` field is in :data:`URL_FIELDS` or here (a drift test).
NOT_READ: Final[dict[str, str]] = {}

#: How every ``schema`` of a JSON statement Pitloom writes starts
#: (:data:`pitloom.core.claim.SCHEMA_BASE`; a test keeps every marker under
#: it).
PITLOOM_SCHEMA_PREFIX: Final = SCHEMA_BASE
JSON_CONTENT_TYPE: Final = "application/json"
#: A string of Pitloom's statement or provenance comment is read as a URL
#: field: a dependency's direct reference (``foo @ https://h/x``) is stated
#: whole in a note, a model's ``source_url`` in its artifact metadata.
NOTE_READING: Final = Reading(words=True)
#: A key of such a statement in a given SBOM: a file's name may look like an
#: scp-style address.
KEY_READING: Final = Reading(scp=False, embedded=True)
#: How the segments of a source outcome string are joined.
NOTE_SEPARATOR: Final = " | "

#: How Pitloom's provenance comment line starts
#: (:data:`pitloom.assemble.spdx3._provenance_comment.CLAIM_COMMENT_PREFIX`;
#: not imported, since ``assemble`` imports this package; a test keeps the two
#: equal). Any other comment line is read as text (:data:`TEXT_READING`).
CLAIM_COMMENT_PREFIX: Final = "Metadata provenance/1: "
#: How the comment line of one source outcome starts
#: (:data:`pitloom.assemble.spdx3._provenance_comment.SOURCE_OUTCOME_COMMENT_PREFIX`;
#: a test keeps the two equal).
SOURCE_OUTCOME_COMMENT_PREFIX: Final = "Source outcome/1: "
#: How that line joins its ``field: source`` entries, and each field to its
#: source (:func:`pitloom.assemble.spdx3._provenance_comment.claim_comment_line`).
ENTRY_SEPARATOR: Final = "; "
FIELD_SEPARATOR: Final = ": "
