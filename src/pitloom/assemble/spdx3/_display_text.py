# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The display text of an SPDX 3 element built from untrusted model data,
with its invisible and bidi controls made visible.

One function, :func:`escape_element_display_text`, for every element a
model brings into the SBOM: its own ``ai_AIPackage``, the base-model
package, dataset packages and their creators, its licence element, and the
relationships between them. Text is escaped as text, an IRI percent-encoded
(:mod:`pitloom.core.untrusted_text`).

An Annotation statement is escaped where it is written
(:func:`pitloom.assemble.spdx3._provenance_encoders.display_statement`),
a file or key name in a provenance string where that string is built
(:func:`pitloom.core.provenance.sanitize_provenance_text`);
:class:`StatementEscapes` carries, per model, which statements and
provenance comments hold such an escape.

See also: :func:`pitloom.assemble.spdx3._ai_package.finish_ai_package`
(the one warning per model).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.untrusted_text import (
    escape_display_controls,
    escape_display_controls_in_iri,
    escape_display_controls_in_json,
    escape_display_controls_in_license_text,
)

__all__ = [
    "BASE_MODEL",
    "BASE_MODEL_RELATIONSHIP",
    "COMMENT",
    "DATASET",
    "DATASET_CREATOR",
    "DATASET_RELATIONSHIP",
    "LICENSE",
    "LICENSE_RELATIONSHIP",
    "MODEL_ORIGINATOR",
    "MODEL_SUPPLIER",
    "LABELS",
    "NOT_ESCAPED",
    "PROPERTIES",
    "STATEMENT",
    "StatementEscapes",
    "escape_element_display_text",
    "escape_package_version",
    "escaped_properties",
]

#: The property a warning names for an Annotation statement written with a
#: control escaped: a ``fields`` provenance statement
#: (:func:`pitloom.assemble.spdx3.provenance.emit_provenance`), an
#: enrichment one
#: (:func:`pitloom.assemble.spdx3.provenance.build_enrichment_annotation`)
#: or a conflict record
#: (:func:`pitloom.assemble.spdx3.provenance.build_conflict_record_annotation`).
STATEMENT = "statement"
#: Labels naming, in the warning, the element a property belongs to.
BASE_MODEL = "base model"
BASE_MODEL_RELATIONSHIP = "base model relationship"
DATASET = "dataset"
DATASET_CREATOR = "dataset creator"
DATASET_RELATIONSHIP = "dataset relationship"
LICENSE = "license"
LICENSE_RELATIONSHIP = "license relationship"
MODEL_ORIGINATOR = "model originator"
MODEL_SUPPLIER = "model supplier"
#: The property a warning names for a provenance comment
#: (:func:`pitloom.assemble.spdx3.provenance.emit_provenance`) written from
#: a provenance string that held an escape.
COMMENT = "comment"
#: Every label, for the catalogue's drift test.
LABELS = (
    BASE_MODEL,
    BASE_MODEL_RELATIONSHIP,
    DATASET,
    DATASET_CREATOR,
    DATASET_RELATIONSHIP,
    LICENSE,
    LICENSE_RELATIONSHIP,
    MODEL_ORIGINATOR,
    MODEL_SUPPLIER,
)

_Escape = Callable[[str], str]
_text = escape_display_controls
_iri = escape_display_controls_in_iri
_license_text = escape_display_controls_in_license_text
# A licence text's own properties that hold the text or its first line.
_LICENSE_TEXT_FIELDS = ("name", "simplelicensing_licenseText")
# Written by ``--describe-relationship``, which quotes a licence text's name.
_RELATIONSHIP_FIELDS = ("description",)

# (property, escape, holds a list): an element's own properties, each
# applied only where the element's class has it. Every string and URI
# property of the elements escaped is here, in an entry table below or in
# NOT_ESCAPED (a drift test reads the bindings).
_FIELDS: tuple[tuple[str, _Escape, bool], ...] = (
    ("name", _text, False),
    ("summary", _text, False),
    ("description", _text, False),
    ("comment", _text, False),
    ("software_packageVersion", _text, False),
    ("software_downloadLocation", _iri, False),
    ("ai_limitation", _text, False),
    ("ai_informationAboutApplication", escape_display_controls_in_json, False),
    ("ai_typeOfModel", _text, True),
    ("ai_domain", _text, True),
    ("dataset_dataCollectionProcess", _text, False),
    ("dataset_intendedUse", _text, False),
    ("dataset_dataPreprocessing", _text, True),
    ("dataset_knownBias", _text, True),
    ("dataset_anonymizationMethodUsed", _text, True),
    ("simplelicensing_licenseText", _text, False),
    ("simplelicensing_licenseExpression", _text, False),
    ("software_homePage", _iri, False),
    ("software_packageUrl", _iri, False),
    ("software_copyrightText", _text, False),
    ("software_sourceInfo", _text, False),
    ("software_attributionText", _text, True),
    ("standardName", _text, True),
    ("ai_informationAboutTraining", _text, False),
    ("ai_modelDataPreprocessing", _text, True),
    ("ai_modelExplainability", _text, True),
    ("ai_standardCompliance", _text, True),
    ("dataset_datasetNoise", _text, False),
    ("dataset_datasetUpdateMechanism", _text, False),
    ("security_actionStatement", _text, False),
    ("security_impactStatement", _text, False),
    ("security_statusNotes", _text, False),
    ("security_vectorString", _text, False),
    ("security_vexVersion", _text, False),
    ("security_locator", _iri, False),
)

#: The fields of a ``software_Package`` escaped: what its version is
#: written in. Its other text is as its source states it.
_VERSION_FIELDS: tuple[tuple[str, _Escape, bool], ...] = (
    ("software_packageUrl", _iri, False),
    ("software_packageVersion", _text, False),
)

_KEY_VALUE: tuple[tuple[str, _Escape, bool], ...] = (
    ("key", _text, False),
    ("value", _text, False),
)

# The same for each entry of a list property, named by that property.
_ENTRY_FIELDS: dict[str, tuple[tuple[str, _Escape, bool], ...]] = {
    "ai_hyperparameter": _KEY_VALUE,
    "externalRef": (("comment", _text, False), ("locator", _iri, True)),
    "externalIdentifier": (
        ("identifier", _text, False),
        ("comment", _text, False),
        ("identifierLocator", _iri, True),
        ("issuingAuthority", _text, False),
    ),
    "ai_metric": _KEY_VALUE,
    "ai_metricDecisionThreshold": _KEY_VALUE,
    "dataset_sensor": _KEY_VALUE,
    "simplelicensing_customIdToUri": (("key", _text, False), ("value", _iri, False)),
    "software_contentIdentifier": (
        ("software_contentIdentifierValue", _iri, False),
        ("comment", _text, False),
    ),
    "verifiedUsing": (
        ("comment", _text, False),
        ("software_contentIdentifierValue", _iri, False),
    ),
}

# The same for an object any element holds inline, named by that property:
# it is not the element's own text (:func:`escape_held_display_text`).
_OBJECT_FIELDS: dict[str, tuple[tuple[str, _Escape, bool], ...]] = {
    "creationInfo": (("comment", _text, False),),
}

#: The string properties never escaped, each with why: none is display
#: text. An ``extension`` is not read at all (no shape is known for it).
NOT_ESCAPED: Final[dict[str, str]] = {
    "_id": "the element's id (see escape_element_display_text)",
    "hashValue": "a digest: what a fragment merge unifies an element by",
    "contentType": "a media type, which the bindings check",
    "simplelicensing_licenseListVersion": "a version, which the bindings check",
    "specVersion": "a version, which the bindings check",
    "packageVerificationCodeExcludedFile": "a file's path, as it is on disk",
}

#: Every property name a warning gives, for the catalogue's drift test.
PROPERTIES = (
    *(prop for prop, _, _ in _FIELDS),
    *_ENTRY_FIELDS,
    *_OBJECT_FIELDS,
    STATEMENT,
)


def _escape_field(obj: Any, prop: str, escape: _Escape, is_list: bool) -> bool:
    """Escape *obj*'s *prop* in place; return whether it changed."""
    if is_list:
        texts = list(getattr(obj, prop))
        shown_list = [escape(text) for text in texts]
        if shown_list == texts:
            return False
        setattr(obj, prop, shown_list)
        return True
    text = getattr(obj, prop)
    if text is None or (shown := escape(text)) == text:
        return False
    setattr(obj, prop, shown)
    return True


def _escape_fields(obj: Any, fields: tuple[tuple[str, _Escape, bool], ...]) -> bool:
    """Escape each of *fields* *obj*'s class has; return whether any changed."""
    changed = [
        _escape_field(obj, prop, escape, is_list)
        for prop, escape, is_list in fields
        if hasattr(obj, prop)
    ]
    return any(changed)


def escape_held_display_text(element: spdx3.SHACLObject) -> list[str]:
    """Escape the invisible and bidi controls in the display text of the
    creation information *element* holds, in place; return the names of
    the properties changed (``creationInfo``, or none). Elements share one:
    it is changed, and named, for the first of them only."""
    changed = []
    for prop, fields in _OBJECT_FIELDS.items():
        # One held by id, or none, has no field to escape.
        if _escape_fields(getattr(element, prop, None), fields):
            changed.append(prop)
    return changed


def escape_package_version(package: spdx3.software_Package) -> list[str]:
    """Escape the invisible and bidi controls in *package*'s version and
    in the PURL that holds it, in place; return the names of the
    properties changed."""
    return [
        prop
        for prop, escape, is_list in _VERSION_FIELDS
        if _escape_field(package, prop, escape, is_list)
    ]


def escape_element_display_text(element: spdx3.Element) -> list[str]:
    """Escape the invisible and bidi controls in *element*'s display text,
    in place; return the names of the properties changed, sorted.

    Never touches ``spdxId``: an id is minted from the text as resolved,
    with these controls percent-encoded
    (:func:`pitloom.core.iri.iri_segment`), so it still agrees with the
    registry and with every reference to it."""
    kept_feeds: tuple[str, ...] = ()
    if isinstance(element, spdx3.simplelicensing_SimpleLicensingText):
        kept_feeds = _LICENSE_TEXT_FIELDS
    elif isinstance(element, spdx3.Relationship):
        kept_feeds = _RELATIONSHIP_FIELDS
    changed = set()
    for prop, escape, is_list in _FIELDS:
        if prop in kept_feeds:
            escape = _license_text
        if hasattr(element, prop) and _escape_field(element, prop, escape, is_list):
            changed.add(prop)
    for prop, fields in _ENTRY_FIELDS.items():
        if not hasattr(element, prop):
            continue
        # Every entry, not up to the first changed one.
        entries_changed = [_escape_fields(e, fields) for e in getattr(element, prop)]
        if any(entries_changed):
            changed.add(prop)
    return sorted(changed)


class StatementEscapes:
    """The subjects of one model's Annotations whose statement was written
    with an invisible or bidi control escaped, and those whose provenance
    comment was.

    The seam between the provenance writers and the warning: the surface
    assembling a model makes one, hands it to each writer of a statement
    about one of the model's elements
    (:func:`~pitloom.assemble.spdx3.provenance.emit_provenance` and
    :func:`~pitloom.assemble.spdx3.provenance.build_enrichment_annotation`,
    directly or through the dataset and licence builders), which notes a
    subject when its encoder reports an escape, or when the provenance it
    writes as a comment held one, then to :func:`escaped_properties`. One
    per model, never shared: an element another model made (a licence both
    state) is named by that model.
    """

    __slots__ = ("_noted",)

    def __init__(self) -> None:
        self._noted: set[tuple[str, str]] = set()

    def note(self, subject: str, prop: str = STATEMENT) -> None:
        """Record that *prop* (:data:`STATEMENT`, the statement of an
        Annotation about it, or :data:`COMMENT`, its own) of *subject* (an
        ``spdxId``) had a control escaped."""
        self._noted.add((subject, prop))

    @property
    def noted(self) -> frozenset[tuple[str, str]]:
        """Every ``(subject, property)`` noted."""
        return frozenset(self._noted)

    @property
    def subjects(self) -> frozenset[str]:
        """Every subject noted."""
        return frozenset(subject for subject, _ in self._noted)


def escaped_properties(
    elements: Iterable[tuple[str, spdx3.Element]],
    *,
    escapes: StatementEscapes | None = None,
) -> tuple[str, ...]:
    """Escape the display text of each of *elements*
    (:func:`escape_element_display_text`), each labelled for the warning
    (``""`` for a model's own package); return the properties changed, each
    after its label, sorted and once each (``dataset name``, ``name``).

    Each subject of *escapes* adds what was noted of it (``statement``,
    ``comment``): after its label when it is one of *elements*, else bare
    (the model's own package, when not among them: the enrichment
    fragment's, built by the base document)."""
    items = list(elements)
    labels = {e.spdxId: label for label, e in items}
    names = {
        f"{label} {prop}" if label else prop
        for label, element in items
        for prop in escape_element_display_text(element)
    }
    for subject, prop in escapes.noted if escapes else ():
        label = labels.get(subject, "")
        names.add(f"{label} {prop}" if label else prop)
    return tuple(sorted(names))
