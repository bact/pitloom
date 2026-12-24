# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The references of a merged document that may name one type of element
only: ``suppliedBy`` an ``Agent``, ``createdUsing`` a ``Tool``.

A fragment alone is checked when it is read, where the bindings refuse such
a reference (``fragment-invalid``). One that names an element of another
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
from typing import Any, Final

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

#: Each property that names an element of one type, and the type.
REFERENCE_TYPES: Final[Mapping[str, type[spdx3.SHACLObject]]] = MappingProxyType(
    {
        "createdBy": spdx3.Agent,
        "createdUsing": spdx3.Tool,
        "dataLicense": spdx3.simplelicensing_AnyLicenseInfo,
        "definingArtifact": spdx3.Artifact,
        "expandedlicensing_member": spdx3.simplelicensing_AnyLicenseInfo,
        "expandedlicensing_subjectAddition": spdx3.expandedlicensing_LicenseAddition,
        "expandedlicensing_subjectExtendableLicense": (
            spdx3.expandedlicensing_ExtendableLicense
        ),
        "expandedlicensing_subjectLicense": spdx3.expandedlicensing_License,
        "originatedBy": spdx3.Agent,
        "security_assessedElement": spdx3.software_SoftwareArtifact,
        "software_snippetFromFile": spdx3.software_File,
        "suppliedBy": spdx3.Agent,
    }
)


def _wrong_of(
    holder: Any, objects: spdx3.SHACLObjectSet
) -> Iterator[tuple[str, str, str]]:
    """``(property, id named, the type it should be)`` for each reference of
    *holder* to an element of *objects* of another type."""
    for name, expected in REFERENCE_TYPES.items():
        value = getattr(holder, name, None)
        named = value if isinstance(value, spdx3.ListProxy) else (value,)
        for one in named:
            target = _endpoint_id(one)
            element = objects.find_by_id(target) if target else None
            if element is not None and not isinstance(element, expected):
                yield name, str(target), expected.__name__


def _find_wrong(
    objects: spdx3.SHACLObjectSet,
) -> list[tuple[str, str, str, str]]:
    """``(element id, property, id named, the type it should be)``, sorted.
    What a ``CreationInfo`` names is said once, of the first element by id
    that has it."""
    found: list[tuple[str, str, str, str]] = []
    infos: dict[int, tuple[str, Any]] = {}
    for obj in objects.objects:
        owner = str(getattr(obj, "spdxId", None) or "")
        if not owner:
            continue
        info = getattr(obj, "creationInfo", None)
        first = infos.get(id(info))
        if info is not None and (first is None or owner < first[0]):
            infos[id(info)] = (owner, info)
        for holder in (obj, *(getattr(obj, "import_", None) or ())):
            found.extend((owner, *wrong) for wrong in _wrong_of(holder, objects))
    for owner, info in infos.values():
        found.extend((owner, *wrong) for wrong in _wrong_of(info, objects))
    return sorted(found)


def raise_on_reference_types(exporter: Spdx3JsonExporter) -> None:
    """Say each reference of the merged document to an element of the wrong
    type (:data:`REFERENCE_TYPES`) as a ``WARNING:``, then fail the merge.

    Raises:
        pitloom.assemble.spdx3._fragments_errors.FragmentMergeError: There
            was one or more (``reference-type-invalid``).
    """
    found = _find_wrong(exporter.object_set)
    for owner, name, target, expected in found:
        warn_reference_type(
            log, spdx_id=owner, prop=name, reference=target, expected=expected
        )
    if found:
        raise FragmentMergeError(
            REFERENCE_TYPE_INVALID, line=REFERENCE_TYPES_LINE, number=len(found)
        )
