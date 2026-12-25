# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one place a licence value becomes a licence element: a
``LicenseExpression`` for a valid SPDX expression; for anything else a
``SimpleLicensingText`` plus the ``LicenseExpression`` of one ``LicenseRef-``
that maps to it, which is what a relationship targets (it accepts only an
``AnyLicenseInfo`` or a subclass); and for ``NOASSERTION``/``NONE`` no
element at all: the
``NoAssertionLicense``/``NoneLicense`` named individuals (see
:func:`pitloom.extract._license.classify_license`).

Every surface reaches it through :mod:`pitloom.assemble.spdx3.deps_license`:
dependencies, the main package, a wheel's ``License-Expression``, AI models,
datasets and per-file ``SPDX-License-Identifier`` tags.

See also: :mod:`pitloom.assemble.spdx3.deps_license` (relationships).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple, TypeAlias

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3.provenance import ProvenanceEncoder, emit_provenance
from pitloom.core.license_individuals import INDIVIDUAL_BY_KIND
from pitloom.core.license_text_ref import BOM, TEXT_REF_PREFIX, text_ref
from pitloom.core.models import generate_spdx_id
from pitloom.core.provenance import ProvenanceConfig, parse_provenance_value
from pitloom.core.untrusted_text import unescape_display_controls
from pitloom.export.spdx3_json import (
    Spdx3JsonExporter,
    is_text_wrapper,
    require_spdx_id,
)
from pitloom.extract._license import (
    classify_license,
    empty_blank_lines,
    tag_deprecated_license_ids,
    tag_license_normalization,
)
from pitloom.extract._license_classify import ClassifiedLicense
from pitloom.extract._license_family import split_narrowed_from


def _without_blank_ends(text: str) -> str:
    """*text* without its blank ends and with each line of blank space
    emptied, serialisation not content: leading blank lines, spaces and tabs
    (a Core Metadata header loses them), a byte order mark, the final line
    breaks (a file or a TOML string ends in them) and whitespace-only lines (a
    fold wider than 8 spaces leaves them, :func:`empty_blank_lines`). The ends by string
    methods: an alternation
    anchored at the end is quadratic on a long run of line breaks."""
    start = " \t\r\n" + BOM
    return empty_blank_lines(text).lstrip(start).rstrip("\r\n")


def recorded_licence(value: str, *, warn: bool = False) -> ClassifiedLicense | None:
    """The licence *value* states, as the SBOM records it; ``None`` for none
    (:func:`~pitloom.extract._license_classify.classify_license`, which
    takes *warn*)."""
    return classify_license(_without_blank_ends(value), warn=warn)


#: Index kind of a ``SimpleLicensingText`` element. A relationship never
#: targets it (``hasDeclaredLicense``/``hasConcludedLicense`` accept only an
#: ``AnyLicenseInfo``): the ``LicenseExpression`` wrapping it, indexed as an
#: expression of its ``LicenseRef-`` (:func:`text_ref`), is what they target.
TEXT_BODY_KIND = "text-body"

#: Index kind of the ``LicenseExpression`` wrapping a text (see
#: :func:`pitloom.export.spdx3_json.is_text_wrapper`).
TEXT_WRAPPER_KIND = "text-ref"

#: Longest ``name`` kept as is; longer is cut to fit with ``...``.
_MAX_NAME_LENGTH = 60


#: The creation info, name and uuid of the document written.
LicenceDoc: TypeAlias = tuple[spdx3.CreationInfo, str, str]

#: Writes the provenance entry of a licence on the element made for it.
_WriteEntry: TypeAlias = Callable[[spdx3.Element, str], None]


def _write_nothing(_element: spdx3.Element, _entry: str) -> None:
    """No entry on the element (:data:`_WriteEntry`)."""


class LicenseElement(NamedTuple):
    """The element a licence value resolved to."""

    #: The element's id; for a named individual, its IRI (no element exists).
    spdx_id: str
    #: What the element holds: the canonical expression, the text, or
    #: ``NOASSERTION``/``NONE`` for an individual.
    value: str
    #: The source provenance, noting a normalisation when one changed *value*.
    provenance: str
    #: Whether this call made the element (else an earlier one did).
    created: bool
    #: Whether *provenance* carries a note of its own (a normalisation, a
    #: deprecated id): it is per source, so a reused element needs it again.
    noted: bool
    #: The family's name of the source provenance's ``Narrowed-From``, which
    #: neither *provenance* nor the element holds; ``None`` for none.
    narrowed: str | None = None


#: The licence element types of the simpleLicensing profile.
LICENSE_TYPES = (
    spdx3.simplelicensing_LicenseExpression,
    spdx3.simplelicensing_SimpleLicensingText,
)


def license_key(
    element: (
        spdx3.simplelicensing_LicenseExpression
        | spdx3.simplelicensing_SimpleLicensingText
    ),
) -> tuple[str, str]:
    """The ``(kind, value)`` a build indexes *element* under (see
    :meth:`~pitloom.export.spdx3_json.Spdx3JsonExporter.find_license`), for
    an element a build did not make: an expression in its canonical form
    (``mit`` -> ``MIT``; one that is not an expression as written, stripped),
    a text stripped with its lines of blank space emptied, as a build records
    it. A fragment merge
    unifies licences by it. Either is keyed as read, its display escapes
    written back (:func:`~pitloom.core.untrusted_text.unescape_display_controls`):
    a text that ends in a form feed is the same licence escaped or raw,
    with or without it."""
    if isinstance(element, spdx3.simplelicensing_SimpleLicensingText):
        text = unescape_display_controls(element.simplelicensing_licenseText or "")
        return TEXT_BODY_KIND, empty_blank_lines(text).strip()
    expression = element.simplelicensing_licenseExpression or ""
    value = unescape_display_controls(expression).strip()
    if is_text_wrapper(element):
        # Only a ref Pitloom derived from the text (its hash) names the text;
        # a ref of another spelling may map to a different text per fragment,
        # so its blank value keeps the wrapper apart.
        return TEXT_WRAPPER_KIND, value if value.startswith(TEXT_REF_PREFIX) else ""
    classified = classify_license(value, warn=False)
    if classified is not None and classified.kind == "expression":
        return "expression", classified.value
    return "expression", value


def element_name(value: str) -> str:
    """The ``name`` of the element of the licence *value*: its first line,
    cut when long."""
    name = value.strip()
    if "\n" in name:
        name = name.split("\n")[0]
    if len(name) > _MAX_NAME_LENGTH:
        name = name[: _MAX_NAME_LENGTH - 3] + "..."
    return name


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _get_or_create_expression(
    value: str,
    provenance: str,
    noted: bool,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    write_entry: _WriteEntry,
) -> LicenseElement:
    """The ``LicenseExpression`` of *value*, made unless one exists."""
    existing = exporter.find_license("expression", value)
    if existing:
        return LicenseElement(existing, value, provenance, False, noted)
    element = spdx3.simplelicensing_LicenseExpression(
        spdxId=generate_spdx_id("License", doc_name=doc_name, doc_uuid=doc_uuid),
        creationInfo=creation_info,
    )
    element.simplelicensing_licenseExpression = value
    element.name = element_name(value)
    exporter.add_license(element)
    write_entry(element, provenance)
    return LicenseElement(require_spdx_id(element), value, provenance, True, noted)


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _create_text_body(
    value: str,
    verbatim: str | None,
    provenance: str,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    write_entry: _WriteEntry,
) -> str:
    """The id of the ``SimpleLicensingText`` of *value* (as *verbatim*, else
    *value*), made with its name and provenance: a text already in the
    document is found by its wrapper before (:func:`_get_or_create_text`)."""
    text = spdx3.simplelicensing_SimpleLicensingText(
        spdxId=generate_spdx_id("License", doc_name=doc_name, doc_uuid=doc_uuid),
        creationInfo=creation_info,
    )
    text.simplelicensing_licenseText = value if verbatim is None else verbatim
    text.name = element_name(value)
    exporter.add_license(text)
    write_entry(text, provenance)
    return require_spdx_id(text)


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _get_or_create_text(
    value: str,
    verbatim: str | None,
    provenance: str,
    noted: bool,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    write_entry: _WriteEntry,
) -> LicenseElement:
    """The ``LicenseExpression`` a relationship targets for a licence text
    (an ``AnyLicenseInfo``; a ``SimpleLicensingText`` is not one): one
    ``LicenseRef-`` that ``customIdToUri`` maps to the text, made, with the
    text (:func:`_create_text_body`), unless it exists. A user's own
    expression spelled as that ``LicenseRef-`` is another element (kind
    ``"expression"``)."""
    ref = text_ref(value)
    found = exporter.find_license(TEXT_WRAPPER_KIND, ref)
    if found is not None:
        return LicenseElement(found, value, provenance, False, noted)
    text_id = _create_text_body(
        value,
        verbatim,
        provenance,
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
        write_entry,
    )
    wrapper = spdx3.simplelicensing_LicenseExpression(
        spdxId=generate_spdx_id("License", doc_name=doc_name, doc_uuid=doc_uuid),
        creationInfo=creation_info,
    )
    wrapper.simplelicensing_licenseExpression = ref
    wrapper.simplelicensing_customIdToUri = [
        spdx3.DictionaryEntry(key=ref, value=text_id)
    ]
    exporter.add_license(wrapper)
    return LicenseElement(require_spdx_id(wrapper), value, provenance, True, noted)


def _is_noted(provenance: str, source_provenance: str) -> bool:
    """Whether *provenance* carries a note of this source's, which a
    relationship to an element made for another source repeats: added here
    (it differs from *source_provenance*: a normalisation, a deprecated id),
    or by the caller before (``Normalized-From``, the stated text a matched
    licence body keeps)."""
    return provenance != source_provenance or (
        "normalized-from" in parse_provenance_value(source_provenance)
    )


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _resolved_element(
    license_id: str,
    license_provenance: str,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    write_entry: _WriteEntry,
) -> LicenseElement | None:
    """The element of :func:`get_or_create_license_element`."""
    license_id = _without_blank_ends(license_id)
    classified = recorded_licence(license_id, warn=True)
    if classified is None:
        return None
    provenance = license_provenance
    if classified.kind in INDIVIDUAL_BY_KIND:
        provenance = tag_license_normalization(
            provenance, license_id, classified.value, None
        )
        return LicenseElement(
            INDIVIDUAL_BY_KIND[classified.kind].iri,
            classified.value,
            provenance,
            False,
            True,
        )
    if classified.kind == "expression":
        provenance = tag_deprecated_license_ids(
            tag_license_normalization(
                license_provenance, license_id, classified.value, classified.resolution
            ),
            classified.value,
        )
        return _get_or_create_expression(
            classified.value,
            provenance,
            _is_noted(provenance, license_provenance),
            creation_info,
            doc_name,
            doc_uuid,
            exporter,
            write_entry,
        )
    return _get_or_create_text(
        classified.value,
        classified.raw,
        provenance,
        _is_noted(provenance, license_provenance),
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
        write_entry,
    )


# pylint: disable-next=too-many-arguments
def get_or_create_license_element(
    license_id: str,
    license_provenance: str,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    escapes: StatementEscapes | None = None,
) -> LicenseElement | None:
    """Get or create the licence element for *license_id*, deduped by
    ``(kind, value)`` (an expression and a text of the same string stay
    apart). Leading blank space and the final line breaks are dropped and
    lines of blank space emptied first, here only, so every surface records
    one text (a file or a TOML string keeps them, a wheel's ``METADATA``
    drops them); the rest is kept as written. The dedup key is that text
    stripped (the classifier's value), so ``"Foo "`` and ``"Foo"``,
    differing only in trailing spaces, share the first-seen element.
    ``None`` when *license_id* states no licence (blank).
    ``NOASSERTION``, ``NONE`` and ``UNKNOWN`` give the named individual, never
    an element; the relationship then carries the source's provenance.
    The provenance statement of an element made here is noted in *escapes*
    when display-escaped: the collector of the model stating the licence,
    if any (a reused element was the first stater's to note). A
    ``Narrowed-From`` of *license_provenance* is the stating package's, not
    the element's, which others share: it is given apart
    (:attr:`LicenseElement.narrowed`).
    """
    provenance, narrowed = split_narrowed_from(license_provenance)

    def write_entry(element: spdx3.Element, entry: str) -> None:
        emit_provenance(
            subject=element,
            provenance={"license": entry} if entry else {},
            creation_info=creation_info,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            provenance_config=provenance_config,
            encoder=encoder,
            escapes=escapes,
        )

    found = _resolved_element(
        license_id,
        provenance,
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
        write_entry,
    )
    return None if found is None else found._replace(narrowed=narrowed)


def package_license_element(
    value: str,
    entry: str,
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
) -> LicenseElement | None:
    """The element of the licence *value* of a package, made when there is
    none (:func:`get_or_create_license_element`), with no provenance: the
    package holds it
    (:mod:`pitloom.assemble.spdx3._license_package_claims`), so neither the
    element nor the relationship does. :attr:`LicenseElement.provenance` is
    *entry* as today's string, for the conflict record. *doc* is the creation
    info, document name and uuid."""
    found = _resolved_element(value, entry, *doc, exporter, _write_nothing)
    return None if found is None else found._replace(noted=False)
