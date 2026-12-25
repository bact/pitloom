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

from typing import NamedTuple, TypeAlias

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.license_individuals import INDIVIDUAL_BY_KIND
from pitloom.core.license_text_ref import BOM, TEXT_REF_PREFIX, text_ref
from pitloom.core.models import generate_spdx_id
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


#: The document an element is made for: the creation info, name and uuid.
LicenceDoc: TypeAlias = tuple[spdx3.CreationInfo, str, str]


class LicenseElement(NamedTuple):
    """The element a licence value resolved to."""

    #: The element's id; for a named individual, its IRI (no element exists).
    spdx_id: str
    #: What the element holds: the canonical expression, the text, or
    #: ``NOASSERTION``/``NONE`` for an individual.
    value: str
    #: The source provenance, noting a normalisation when one changed *value*.
    provenance: str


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


def _get_or_create_expression(
    value: str, provenance: str, doc: LicenceDoc, exporter: Spdx3JsonExporter
) -> LicenseElement:
    """The ``LicenseExpression`` of *value*, made unless one exists."""
    existing = exporter.find_license("expression", value)
    if existing:
        return LicenseElement(existing, value, provenance)
    creation_info, doc_name, doc_uuid = doc
    element = spdx3.simplelicensing_LicenseExpression(
        spdxId=generate_spdx_id("License", doc_name=doc_name, doc_uuid=doc_uuid),
        creationInfo=creation_info,
    )
    element.simplelicensing_licenseExpression = value
    element.name = element_name(value)
    exporter.add_license(element)
    return LicenseElement(require_spdx_id(element), value, provenance)


def _create_text_body(
    value: str, verbatim: str | None, doc: LicenceDoc, exporter: Spdx3JsonExporter
) -> str:
    """The id of the ``SimpleLicensingText`` of *value* (as *verbatim*, else
    *value*), made with its name: a text already in the document is found by
    its wrapper before (:func:`_get_or_create_text`)."""
    creation_info, doc_name, doc_uuid = doc
    text = spdx3.simplelicensing_SimpleLicensingText(
        spdxId=generate_spdx_id("License", doc_name=doc_name, doc_uuid=doc_uuid),
        creationInfo=creation_info,
    )
    text.simplelicensing_licenseText = value if verbatim is None else verbatim
    text.name = element_name(value)
    exporter.add_license(text)
    return require_spdx_id(text)


def _get_or_create_text(
    licence: ClassifiedLicense,
    provenance: str,
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
) -> LicenseElement:
    """The ``LicenseExpression`` a relationship targets for a *licence* text
    (an ``AnyLicenseInfo``; a ``SimpleLicensingText`` is not one): one
    ``LicenseRef-`` that ``customIdToUri`` maps to the text, made, with the
    text (:func:`_create_text_body`), unless it exists. A user's own
    expression spelled as that ``LicenseRef-`` is another element (kind
    ``"expression"``)."""
    value = licence.value
    ref = text_ref(value)
    found = exporter.find_license(TEXT_WRAPPER_KIND, ref)
    if found is not None:
        return LicenseElement(found, value, provenance)
    text_id = _create_text_body(value, licence.raw, doc, exporter)
    creation_info, doc_name, doc_uuid = doc
    wrapper = spdx3.simplelicensing_LicenseExpression(
        spdxId=generate_spdx_id("License", doc_name=doc_name, doc_uuid=doc_uuid),
        creationInfo=creation_info,
    )
    wrapper.simplelicensing_licenseExpression = ref
    wrapper.simplelicensing_customIdToUri = [
        spdx3.DictionaryEntry(key=ref, value=text_id)
    ]
    exporter.add_license(wrapper)
    return LicenseElement(require_spdx_id(wrapper), value, provenance)


def license_element(
    value: str, entry: str, doc: LicenceDoc, exporter: Spdx3JsonExporter
) -> LicenseElement | None:
    """The element of the licence *value*, made when there is none, one for
    each ``(kind, value)`` (an expression and a text of the same string stay
    apart). Leading blank space and the final line breaks are dropped and
    lines of blank space emptied first, here only, so every surface records
    one text (a file or a TOML string keeps them, a wheel's ``METADATA``
    drops them); the rest is kept as written. The dedup key is that text
    stripped (the classifier's value), so ``"Foo "`` and ``"Foo"``,
    differing only in trailing spaces, share the first-seen element.
    ``None`` when *value* states no licence (blank).
    ``NOASSERTION``, ``NONE`` and ``UNKNOWN`` give the named individual, never
    an element.

    The element holds no provenance, as others share it: what states the
    licence holds its claim
    (:mod:`pitloom.assemble.spdx3._license_package_claims`).
    :attr:`LicenseElement.provenance` is *entry* as today's string, for the
    conflict record of a package; no other caller gives an *entry*.
    """
    value = _without_blank_ends(value)
    classified = recorded_licence(value, warn=True)
    if classified is None:
        return None
    if classified.kind == "text":
        return _get_or_create_text(classified, entry, doc, exporter)
    entry = tag_license_normalization(
        entry, value, classified.value, classified.resolution
    )
    if classified.kind in INDIVIDUAL_BY_KIND:
        iri = INDIVIDUAL_BY_KIND[classified.kind].iri
        return LicenseElement(iri, classified.value, entry)
    entry = tag_deprecated_license_ids(entry, classified.value)
    return _get_or_create_expression(classified.value, entry, doc, exporter)
