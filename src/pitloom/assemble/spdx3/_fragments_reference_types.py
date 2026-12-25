# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The references of a merged document that must name an object of one type:
``suppliedBy`` an ``Agent``, ``verifiedUsing`` an ``IntegrityMethod``.

A fragment alone is checked when it is read, where the bindings refuse such
a reference (``fragment-invalid``). One that names an object of another
fragment is an id there, so its type is known in the merged document only;
the bindings would then refuse to read the SBOM.

See also: :mod:`pitloom.assemble.spdx3._fragments_license_ranges` (the ends
of a licence relationship) and :mod:`pitloom.assemble.spdx3._fragments_refs`
(a reference to nothing).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Mapping
from types import MappingProxyType
from typing import Any, Final, TypeAlias

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_errors import FragmentMergeError
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.messages.fragments import (
    REFERENCE_TYPE_INVALID,
    REFERENCE_TYPES_LINE,
    warn_reference_type,
)

__all__ = ["REFERENCE_TYPES", "raise_on_reference_types"]

log = logging.getLogger(__name__)

#: Each property that names an object of the graph, by its name in the
#: bindings, and the type it must be of.
REFERENCE_TYPES: Final[Mapping[str, type[spdx3.SHACLObject]]] = MappingProxyType(
    {
        "createdBy": spdx3.Agent,
        "originatedBy": spdx3.Agent,
        "suppliedBy": spdx3.Agent,
        "createdUsing": spdx3.Tool,
        "element": spdx3.Element,
        "from_": spdx3.Element,
        "rootElement": spdx3.Element,
        "subject": spdx3.Element,
        "to": spdx3.Element,
        "definingArtifact": spdx3.Artifact,
        "security_assessedElement": spdx3.software_SoftwareArtifact,
        "software_snippetFromFile": spdx3.software_File,
        "dataLicense": spdx3.simplelicensing_AnyLicenseInfo,
        "expandedlicensing_member": spdx3.simplelicensing_AnyLicenseInfo,
        "expandedlicensing_subjectAddition": spdx3.expandedlicensing_LicenseAddition,
        "expandedlicensing_subjectExtendableLicense": (
            spdx3.expandedlicensing_ExtendableLicense
        ),
        "expandedlicensing_subjectLicense": spdx3.expandedlicensing_License,
        # These hold an object, not an element.
        "ai_energyConsumption": spdx3.ai_EnergyConsumption,
        "ai_finetuningEnergyConsumption": spdx3.ai_EnergyConsumptionDescription,
        "ai_inferenceEnergyConsumption": spdx3.ai_EnergyConsumptionDescription,
        "ai_trainingEnergyConsumption": spdx3.ai_EnergyConsumptionDescription,
        "ai_hyperparameter": spdx3.DictionaryEntry,
        "ai_metric": spdx3.DictionaryEntry,
        "ai_metricDecisionThreshold": spdx3.DictionaryEntry,
        "build_configSourceDigest": spdx3.Hash,
        "build_environment": spdx3.DictionaryEntry,
        "build_parameter": spdx3.DictionaryEntry,
        "creationInfo": spdx3.CreationInfo,
        "dataset_sensor": spdx3.DictionaryEntry,
        "extension": spdx3.extension_Extension,
        "extension_cdxProperty": spdx3.extension_CdxPropertyEntry,
        "externalIdentifier": spdx3.ExternalIdentifier,
        "externalRef": spdx3.ExternalRef,
        "import_": spdx3.ExternalMap,
        "namespaceMap": spdx3.NamespaceMap,
        "simplelicensing_customIdToUri": spdx3.DictionaryEntry,
        "software_byteRange": spdx3.PositiveIntegerRange,
        "software_contentIdentifier": spdx3.software_ContentIdentifier,
        "software_lineRange": spdx3.PositiveIntegerRange,
        "verifiedUsing": spdx3.IntegrityMethod,
    }
)

#: ``(property, id named, its type, the type it must be of)``.
_Wrong: TypeAlias = "tuple[str, str, str, str]"


class _Search:
    """The wrong references of the document of *objects*, found by
    :meth:`run`."""

    def __init__(self, objects: spdx3.SHACLObjectSet) -> None:
        self._objects = objects
        #: The names of :data:`REFERENCE_TYPES` that each class has.
        self._names: dict[type, tuple[str, ...]] = {}
        #: Each creation info, with the least id of an element that has it.
        self._infos: dict[int, tuple[str, spdx3.CreationInfo]] = {}

    def run(self) -> list[tuple[str, _Wrong]]:
        """Each with the id of the element that has it, sorted. What a
        ``CreationInfo`` names is said once, of the first element by id."""
        found: list[tuple[str, _Wrong]] = []
        for obj in self._objects.objects:
            owner = str(getattr(obj, "spdxId", None) or "")
            if owner:
                found.extend((owner, wrong) for wrong in self._wrong_of(obj, owner))
        for owner, info in self._infos.values():
            found.extend((owner, wrong) for wrong in self._wrong_of(info, owner))
        return sorted(found)

    def _wrong_of(self, holder: spdx3.SHACLObject, owner: str) -> Iterator[_Wrong]:
        """Those of *holder* (the element *owner*, or an object of it) and of
        the objects it holds."""
        for name, value in self._values_of(holder):
            if isinstance(value, spdx3.CreationInfo):
                first = self._infos.get(id(value))
                if first is None or owner < first[0]:
                    self._infos[id(value)] = (owner, value)
                continue
            named = self._objects.find_by_id(value) if isinstance(value, str) else value
            expected = REFERENCE_TYPES[name]
            if named is None:
                continue
            if not isinstance(named, expected):
                actual = type(named).__name__
                yield name, str(_endpoint_id(value)), actual, expected.__name__
            elif named is value and not isinstance(named, spdx3.Element):
                yield from self._wrong_of(named, owner)

    def _values_of(self, holder: spdx3.SHACLObject) -> Iterator[tuple[str, Any]]:
        """Each value of a property of :data:`REFERENCE_TYPES` *holder* has."""
        names = self._names.get(type(holder))
        if names is None:
            names = tuple(name for name in REFERENCE_TYPES if hasattr(holder, name))
            self._names[type(holder)] = names
        for name in names:
            value = getattr(holder, name)
            if isinstance(value, spdx3.ListProxy):
                yield from ((name, one) for one in value)
            elif value is not None:
                yield name, value


def raise_on_reference_types(exporter: Spdx3JsonExporter) -> None:
    """Say each reference of the merged document to an element of the wrong
    type (:data:`REFERENCE_TYPES`) as a ``WARNING:``, then fail the merge.

    Raises:
        pitloom.assemble.spdx3._fragments_errors.FragmentMergeError: There
            was one or more (``reference-type-invalid``).
    """
    found = _Search(exporter.object_set).run()
    for owner, (name, target, actual, expected) in found:
        warn_reference_type(
            log,
            spdx_id=owner,
            prop=name,
            reference=target,
            actual=actual,
            expected=expected,
        )
    if found:
        raise FragmentMergeError(
            REFERENCE_TYPE_INVALID, line=REFERENCE_TYPES_LINE, number=len(found)
        )
