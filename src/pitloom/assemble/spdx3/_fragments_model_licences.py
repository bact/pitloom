# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences a merge declares for a model, beside the one that Pitloom
concluded in one of its documents: a fragment, such as that of ``loom
enrich``, may declare one that differs, and then none is concluded, as where
one run reads both.

See also: :mod:`pitloom.assemble.spdx3._fragments_concluded` (the caller) and
:mod:`pitloom.extract._model_licence_conflict` (which licences differ).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._license_elements import license_key
from pitloom.core.license_individuals import INDIVIDUAL_BY_REFERENCE
from pitloom.export.spdx3_json import is_text_wrapper
from pitloom.extract._model_licence_conflict import differing_licences

__all__ = ["models_that_differ"]


def _text_id(element: spdx3.simplelicensing_LicenseExpression) -> str:
    """The id of the text that *element*, a wrapper of one, stands for."""
    (found,) = (
        entry.value
        for entry in element.simplelicensing_customIdToUri
        if isinstance(entry, spdx3.DictionaryEntry)
        and entry.key == element.simplelicensing_licenseExpression
    )
    return str(found)


def _stated(by_id: Mapping[str, spdx3.SHACLObject], spdx_id: str) -> str | None:
    """The licence of the element *spdx_id*, as its source states it: an
    expression, a text or the name of an individual; ``None`` for one that is
    not in *by_id* or states nothing."""
    if spdx_id in INDIVIDUAL_BY_REFERENCE:
        return INDIVIDUAL_BY_REFERENCE[spdx_id].spdx_name
    element = by_id.get(spdx_id)
    if isinstance(element, spdx3.simplelicensing_LicenseExpression):
        if is_text_wrapper(element):
            element = by_id.get(_text_id(element), element)
    if isinstance(
        element,
        (
            spdx3.simplelicensing_LicenseExpression,
            spdx3.simplelicensing_SimpleLicensingText,
        ),
    ):
        return license_key(element)[1] or None
    return None


def models_that_differ(
    objects: Iterable[spdx3.SHACLObject],
    by_id: Mapping[str, spdx3.SHACLObject],
    concluded: Mapping[str, Collection[str]],
) -> set[str]:
    """The ids of the models of *concluded* (the licences that Pitloom
    concluded for each element) for which *objects* declare a licence that
    differs from it."""
    models = {i for i in concluded if isinstance(by_id.get(i), spdx3.ai_AIPackage)}
    found: set[str] = set()
    for rel in objects:
        if (
            isinstance(rel, spdx3.Relationship)
            and rel.relationshipType == spdx3.RelationshipType.hasDeclaredLicense
            and (subject := str(_endpoint_id(rel.from_))) in models
        ):
            stated = [_stated(by_id, str(_endpoint_id(one))) for one in rel.to]
            if differing_licences(
                [*concluded[subject]], [one for one in stated if one is not None]
            ):
                found.add(subject)
    return found
