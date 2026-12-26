# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences a model declares: in its own SBOM or a project's
(:func:`add_model_license`), and, in an enrichment fragment, those its card
adds (:func:`add_card_license`), each with the conflict record of a card that
differs from the model file.

See also: :mod:`pitloom.extract._model_licence_conflict` (the record) and
:mod:`pitloom.assemble.spdx3._license_package_claims` (the claims).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3._license_elements import LicenceDoc, license_element
from pitloom.assemble.spdx3._license_record import add_licence_record
from pitloom.assemble.spdx3.deps_license import add_stated_license
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.licence_claims import licence_claims
from pitloom.enrich.base import EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._model_licence_conflict import model_licence_record

__all__ = ["add_card_license", "add_model_license"]


class _Stated(NamedTuple):
    """The licences the source of a model's own licence states, and those its
    card states beside them."""

    own: tuple[str, ...]
    beside: tuple[str, ...]


def _stated(ai_model: AiModelMetadata) -> _Stated:
    if not ai_model.license:
        return _Stated((), ())
    further = ai_model.further_licenses.texts if ai_model.further_licenses else ()
    beside = ai_model.beside_licences.differing if ai_model.beside_licences else ()
    return _Stated((ai_model.license, *further), beside)


def _declare(
    licences: Iterable[str],
    package_id: str,
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
) -> list[tuple[str, spdx3.Element]]:
    return [
        labelled
        for licence in licences
        for labelled in add_stated_license(licence, package_id, doc, exporter)
    ]


def _add_record(
    ai_model: AiModelMetadata,
    package: tuple[str, str],
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
    escapes: StatementEscapes,
) -> None:
    """Add the conflict record of a card that differs, on *package*; nothing
    without one. It names the element of each licence, made when there is
    none."""
    if ai_model.beside_licences is None:
        return
    stated = _stated(ai_model)
    entry = ai_model.provenance.get(cm.LICENSE_FIELD, "")
    claim = licence_claims(entry, cm.LICENSE_FIELD)[0]
    made = {
        text: license_element(text, doc, exporter)
        for text in (*stated.own, *stated.beside)
    }
    refs = {text: one.spdx_id for text, one in made.items() if one is not None}
    record = model_licence_record(ai_model, [(text, claim) for text in stated.own])
    add_licence_record(record, refs, package, doc, exporter, escapes=escapes)


def add_model_license(
    ai_model: AiModelMetadata,
    package: tuple[str, str],
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
    escapes: StatementEscapes,
) -> list[tuple[str, spdx3.Element]]:
    """Build the element of each licence *ai_model* and its card state and its
    ``hasDeclaredLicense`` relationship from *package*, its id and its name;
    return them, labelled for
    :func:`~pitloom.assemble.spdx3._ai_package.finish_ai_package`
    (:func:`~pitloom.assemble.spdx3.deps_license.add_stated_license`); then
    add the conflict record of the two. *doc* is the creation info, document
    name and uuid. Their claims are the package's
    (:func:`~pitloom.assemble.spdx3._ai_package.package_provenance`)."""
    stated = _stated(ai_model)
    made = _declare((*stated.own, *stated.beside), package[0], doc, exporter)
    _add_record(ai_model, package, doc, exporter, escapes)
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
        return add_model_license(ai_model, package, *fragment, escapes)
    added = [
        str(one.claim.value or "")
        for result in results
        for one in result.fields
        if one.field == cm.LICENSE_FIELD
    ]
    return _declare(added, package[0], *fragment)
