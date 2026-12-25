# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A merge reads a plain relationship of a lifecycle type as a
``LifecycleScopedRelationship``.

An SBOM of another tool, or of an earlier version of Pitloom, can hold a
``dependsOn`` as a plain ``Relationship``. Read as the class the type is
written as (:mod:`pitloom.core.relationship_class`), with no ``scope``, it is
the same statement as the one a newer SBOM holds, under one id or two.

See also: :mod:`pitloom.assemble.spdx3._fragments_relationships` (what makes
two relationships one statement).
"""

from __future__ import annotations

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_props import _class_properties
from pitloom.assemble.spdx3._fragments_rewrite import rewrite_references
from pitloom.core.relationship_class import relationship_class

__all__ = ["read_lifecycle_class"]


def read_lifecycle_class(fragment_set: spdx3.SHACLObjectSet) -> None:
    """Replace each plain ``Relationship`` of a lifecycle type in
    *fragment_set* by a ``LifecycleScopedRelationship`` of the same id and
    properties, and link each reference to it, which so follows it when a
    merge gives it another id."""
    objects = fragment_set.objects
    ids: dict[str, str] = {}
    for obj in list(objects):
        # The class itself: a subclass says more than the type does.
        # pylint: disable-next=unidiomatic-typecheck
        if type(obj) is not spdx3.Relationship:
            continue
        rel_class = relationship_class(str(obj.relationshipType))
        if rel_class is spdx3.Relationship:
            continue
        scoped = rel_class()
        for name in _class_properties(obj):
            value = getattr(obj, name, None)
            if value is not None:
                setattr(scoped, name, value)
        objects.remove(obj)
        objects.add(scoped)
        if obj.spdxId:
            ids[str(obj.spdxId)] = str(obj.spdxId)
    if ids:
        rewrite_references(objects, ids, mapped_only=True)
        fragment_set.link()
