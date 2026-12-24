# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A package's second licence beside its declared one: whether the two are
a conflict, one naming only a family the other is a licence of, or neither.

See also: :mod:`pitloom.assemble.spdx3.deps_license` (the relationships
written) and :mod:`pitloom.extract._license_family` (the family rule).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3._license_elements import LicenseElement
from pitloom.assemble.spdx3.provenance import build_conflict_annotation
from pitloom.core import claim as cm
from pitloom.core.field_conflict import candidate_role, entry_role
from pitloom.core.models import generate_spdx_id
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license_classify import same_value
from pitloom.extract._license_family import Narrowing, narrowing

__all__ = [
    "CONCLUDED_ROLE",
    "DECLARED_ROLE",
    "LicenceSide",
    "differ",
    "emit_licence_conflict",
    "family_of_sides",
    "relate_pair",
]

#: The ``conflict/1`` roles of a package's two licence slots, for a licence
#: whose provenance is no single claim: the originator's stated licence and
#: the licence Pitloom matched from text (:func:`candidate_role`).
DECLARED_ROLE = candidate_role(cm.ORIGINATOR)
CONCLUDED_ROLE = candidate_role(cm.SBOM_TOOL)


class LicenceSide(NamedTuple):
    """One of the licences compared."""

    #: The element its value resolved to.
    element: LicenseElement
    #: The provenance it was given with (before any note).
    given: str | None
    #: Its role when *given* keeps no one claim.
    slot_role: str


def family_of_sides(
    first: LicenseElement | None, second: LicenseElement | None
) -> Narrowing | None:
    """The :class:`~pitloom.extract._license_family.Narrowing` of the two
    licences, when one names only a family and the other is a licence of
    it; ``None`` when either is absent."""
    if first is None or second is None:
        return None
    return narrowing(first.value, second.value)


def differ(first: LicenseElement, second: LicenseElement) -> bool:
    """Whether the two licences state different things: neither is
    ``NOASSERTION`` ("not known") and their values differ. A family beside
    its member differs too: :func:`family_of_sides` is asked first."""
    if first.is_noassertion or second.is_noassertion:
        return False
    return not same_value(first.value, second.value)


def relate_pair(
    pair: tuple[LicenseElement | None, LicenseElement | None],
    found: Narrowing | None,
    relate: Callable[..., spdx3.Relationship],
    exporter: Spdx3JsonExporter,
) -> tuple[spdx3.Relationship | None, spdx3.Relationship | None]:
    """The relationships to the two licences of *pair*, both declared.
    *found*, when one names the family of the other, is noted on one more,
    the conclusion to the member, added to *exporter*."""
    declare = spdx3.RelationshipType.hasDeclaredLicense
    first, second = (None if e is None else relate(e, declare) for e in pair)
    if found is not None:
        member = pair[1] if found.family_first else pair[0]
        conclude = spdx3.RelationshipType.hasConcludedLicense
        exporter.add_relationship(relate(member, conclude, narrowed=found.family))
    return first, second


def emit_licence_conflict(
    package_spdx_id: str,
    sides: Sequence[LicenceSide],
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
    escapes: StatementEscapes | None,
) -> None:
    """Add to *exporter* the ``conflict/1`` Annotation on *package_spdx_id*
    holding the *sides*, the declared ones first. *doc* is the creation
    info, document name and uuid."""
    creation_info, doc_name, doc_uuid = doc
    exporter.add_annotation(
        build_conflict_annotation(
            subject_spdx_id=package_spdx_id,
            field="license",
            candidates=[
                {
                    "value": side.element.value,
                    "role": entry_role(side.given, side.slot_role),
                    "source": side.element.provenance,
                    "ref": side.element.spdx_id,
                }
                for side in sides
            ],
            creation_info=creation_info,
            annotation_spdx_id=generate_spdx_id(
                "Annotation", doc_name=doc_name, doc_uuid=doc_uuid
            ),
            escapes=escapes,
        )
    )
