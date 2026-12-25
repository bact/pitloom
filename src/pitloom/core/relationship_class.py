# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The class of a relationship by its type.

SPDX 3.0.1 defines some relationship types as holding "during a
LifecycleScopeType period". One of them is a ``LifecycleScopedRelationship``,
its ``scope`` left out where no source states it, in every SBOM Pitloom
writes: :func:`pitloom.core.models.build_relationship` asks here, and a merge
reads a plain ``Relationship`` of such a type as one
(:mod:`pitloom.assemble.spdx3._fragments_lifecycle`).
"""

from __future__ import annotations

from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

__all__ = ["LIFECYCLE_TYPES", "relationship_class"]

#: The relationship types whose definition names a LifecycleScopeType.
LIFECYCLE_TYPES: Final[frozenset[str]] = frozenset(
    {
        spdx3.RelationshipType.configures,
        spdx3.RelationshipType.delegatedTo,
        spdx3.RelationshipType.dependsOn,
        spdx3.RelationshipType.hasDynamicLink,
        spdx3.RelationshipType.hasHost,
        spdx3.RelationshipType.hasInput,
        spdx3.RelationshipType.hasOptionalDependency,
        spdx3.RelationshipType.hasOutput,
        spdx3.RelationshipType.hasPrerequisite,
        spdx3.RelationshipType.hasProvidedDependency,
        spdx3.RelationshipType.hasRequirement,
        spdx3.RelationshipType.hasSpecification,
        spdx3.RelationshipType.hasStaticLink,
        spdx3.RelationshipType.hasTest,
        spdx3.RelationshipType.invokedBy,
        spdx3.RelationshipType.usesTool,
    }
)


def relationship_class(rel_type: str) -> type[spdx3.Relationship]:
    """The class to write a relationship of *rel_type* as."""
    if rel_type in LIFECYCLE_TYPES:
        return spdx3.LifecycleScopedRelationship
    return spdx3.Relationship
