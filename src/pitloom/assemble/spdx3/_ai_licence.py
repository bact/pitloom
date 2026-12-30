# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence elements and relationships of a model: in its own SBOM or a
project's (:func:`add_model_license`), and, in an enrichment fragment, those
its card adds (:func:`add_card_license`), each with the conflict record of
sources that differ.

See also: :mod:`pitloom.assemble.spdx3._model_licences` (which licences those
are), :mod:`pitloom.extract._model_licence_conflict` (the record) and
:mod:`pitloom.assemble.spdx3._license_package_claims` (the claims).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3._license_elements import LicenceDoc, license_element
from pitloom.assemble.spdx3._license_record import add_licence_record
from pitloom.assemble.spdx3._model_licences import own_licences
from pitloom.assemble.spdx3.deps_license import add_stated_license
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.enrich.base import EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license_root import RootLicences

__all__ = ["add_card_license", "add_model_license"]


def _relate(
    licences: Iterable[str],
    package_id: str,
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
    kind: str = spdx3.RelationshipType.hasDeclaredLicense,
) -> list[tuple[str, spdx3.Element]]:
    """The element and the relationship of each of *licences*, labelled; those
    that are one element share the relationship of the first."""
    made: list[tuple[str, spdx3.Element]] = []
    related: set[str] = set()
    for licence in licences:
        element = license_element(licence, doc, exporter)
        if element is None or element.spdx_id in related:
            continue
        related.add(element.spdx_id)
        made += add_stated_license(licence, package_id, doc, exporter, kind)
    return made


def add_model_license(
    licences: RootLicences,
    package: tuple[str, str],
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
    escapes: StatementEscapes,
) -> list[tuple[str, spdx3.Element]]:
    """Build the element of each of a model's *licences*, its
    ``hasDeclaredLicense`` relationship from *package*, its id and its name, and
    the ``hasConcludedLicense`` of the one concluded; return them, labelled for
    :func:`~pitloom.assemble.spdx3._ai_package.finish_ai_package`
    (:func:`~pitloom.assemble.spdx3.deps_license.add_stated_license`); then
    add the conflict record. *doc* is the creation info, document
    name and uuid. Their claims are the package's
    (:func:`~pitloom.assemble.spdx3._ai_package.package_provenance`)."""
    declared = [one.value for one in licences.declared]
    made = _relate(declared, package[0], doc, exporter)
    texts = declared
    if licences.concluded is not None:
        concluded = licences.concluded.value
        kind = spdx3.RelationshipType.hasConcludedLicense
        made += _relate([concluded], package[0], doc, exporter, kind)
        texts = [*declared, concluded]
    exporter.masked_texts += licences.disputed
    if licences.record is not None:
        found = {text: license_element(text, doc, exporter) for text in texts}
        refs = {text: one.spdx_id for text, one in found.items() if one is not None}
        add_licence_record(
            licences.record, refs, package, doc, exporter, escapes=escapes
        )
    return made


def add_card_license(
    ai_model: AiModelMetadata,
    results: Iterable[EnrichmentResult],
    package: tuple[str, str],
    fragment: tuple[LicenceDoc, Spdx3JsonExporter],
    escapes: StatementEscapes,
) -> list[tuple[str, spdx3.Element]]:
    """As :func:`add_model_license` for an enrichment *fragment*, from the
    *package* of the base document: the licences the run of *results* added
    and, beside those of a card that differs, the model file's, which the
    record names too. A merge joins what the base document declares already."""
    if ai_model.beside_licences is not None:
        licences = own_licences(ai_model)
        if licences.record is not None:
            # the base document may conclude one: the merge settles that
            record = replace(licences.record, no_conclusion=None)
            licences = licences._replace(record=record)
        return add_model_license(licences, package, *fragment, escapes)
    added = [
        str(one.claim.value or "")
        for result in results
        for one in result.fields
        if one.field == cm.LICENSE_FIELD
    ]
    return _relate(added, package[0], *fragment)
