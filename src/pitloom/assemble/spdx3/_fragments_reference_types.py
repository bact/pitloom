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
from collections.abc import Iterable, Iterator, Mapping
from types import MappingProxyType
from typing import Any, Final, TypeAlias

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_errors import FragmentMergeError
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.core.spdx_type import compact_type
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

#: ``(element, property, id named, its type, the type it must be of)``.
_Wrong: TypeAlias = "tuple[str, str, str, str, str]"


# pylint: disable-next=too-few-public-methods
class _Search:
    """The wrong references of the document of *objects*, found by
    :meth:`run`."""

    def __init__(self, objects: spdx3.SHACLObjectSet) -> None:
        own = {id(obj) for obj in objects.objects}
        #: The objects of each id, those an object holds included: the index
        #: of *objects* itself has not all of them. Should several share one
        #: id, an object of the document comes first, then one held inline.
        self._by_id: dict[str, list[spdx3.SHACLObject]] = {}
        for obj in sorted(
            self._ordered(objects.foreach()), key=lambda o: id(o) not in own
        ):
            if getattr(obj, "_id", None):
                self._by_id.setdefault(_id_of(obj), []).append(obj)
        #: The names of :data:`REFERENCE_TYPES` that each class has.
        self._names: dict[type, tuple[str, ...]] = {}
        #: The objects of no element of their own that were looked at.
        self._seen: set[int] = set()
        self._objects = objects.objects

    def run(self) -> list[_Wrong]:
        """Each once, sorted. One in an object that several elements share is
        of the first of them by id; one in an object no element has, such as
        a ``CreationInfo`` nothing uses, is of that object."""
        found: set[_Wrong] = set()
        for obj in self._ordered(self._objects):
            if id(obj) not in self._seen and _is_written(obj):
                found.update(self._wrong_of(obj, _id_of(obj)))
        return sorted(found)

    @staticmethod
    def _ordered(objects: Iterable[spdx3.SHACLObject]) -> list[spdx3.SHACLObject]:
        """Elements first, by id and type: a document has no order."""
        return sorted(
            objects,
            key=lambda o: (not isinstance(o, spdx3.Element), _id_of(o), _type_of(o)),
        )

    def _wrong_of(self, holder: spdx3.SHACLObject, owner: str) -> Iterator[_Wrong]:
        """Those of *holder* (*owner*, or an object of it) and of the objects
        it has that are no elements, inline or by id."""
        self._seen.add(id(holder))
        for name, value in self._values_of(holder):
            named = [value]
            if isinstance(value, (str, spdx3.Element)):  # written as an id
                named = self._by_id.get(str(_endpoint_id(value)), [])
            expected = REFERENCE_TYPES[name]
            # Of several with one id, an object that is no element may be the
            # one meant, and the only one of them written.
            right = [obj for obj in named if isinstance(obj, expected)]
            plain = [obj for obj in right if not isinstance(obj, spdx3.Element)]
            if named and named[0] not in right and not plain:
                actual = _type_of(named[0])
                yield owner, name, _id_of(named[0]), actual, expected.__name__
                continue
            for obj in named:
                if not isinstance(obj, spdx3.Element) and id(obj) not in self._seen:
                    yield from self._wrong_of(obj, owner)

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


def _is_written(obj: spdx3.SHACLObject) -> bool:
    """Whether *obj*, an element or used by none, is in the SBOM: a
    ``CreationInfo`` that nothing can name is left out."""
    named = getattr(obj, "_id", None) or "_:"
    return not (isinstance(obj, spdx3.CreationInfo) and str(named).startswith("_:"))


def _id_of(obj: spdx3.SHACLObject) -> str:
    """The id of *obj*, else its type: an object may have none."""
    return str(getattr(obj, "_id", None) or _type_of(obj))


def _type_of(obj: spdx3.SHACLObject) -> str:
    """The SPDX 3 type name of *obj*, else the IRI of its custom type."""
    return compact_type(obj) or obj.get_type()


def raise_on_reference_types(exporter: Spdx3JsonExporter) -> None:
    """Say each reference of the merged document to an element of the wrong
    type (:data:`REFERENCE_TYPES`) as a ``WARNING:``, then fail the merge.

    Raises:
        pitloom.assemble.spdx3._fragments_errors.FragmentMergeError: There
            was one or more (``reference-type-invalid``).
    """
    found = _Search(exporter.object_set).run()
    for owner, name, target, actual, expected in found:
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
