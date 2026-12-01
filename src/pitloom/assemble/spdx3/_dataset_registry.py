# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The dataset packages and relationships one document holds, so a dataset a
model and its base model both name is one package with two relationships
(:func:`pitloom.assemble.spdx3.dataset.add_datasets_for_model`).

A dataset is the same only by its exact
:func:`~pitloom.core.dataset_names.dataset_identity` (its
:func:`~pitloom.core.dataset_names.dataset_key`, so any letter case, and the
version as stated): a dataset that states no version and one that states a
version are two packages, so a version is never lost to an unversioned
package, and which package an entry reuses never depends on the order the
packages were built in.

See also: :mod:`pitloom.assemble.spdx3._ai_lineage_datasets` (the caller).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from pitloom.core.dataset_names import DatasetIdentity, dataset_identity

__all__ = ["DatasetRegistry"]


@dataclass
class DatasetRegistry:
    """The dataset packages built in one document and the relationships
    drawn to them, in the order they were built."""

    #: A dataset's identity -> the spdxId of the first package built for it.
    packages: dict[DatasetIdentity, str] = field(default_factory=dict)
    #: The (from, to, relationship type) triples drawn.
    relationships: set[tuple[str, str, str]] = field(default_factory=set)

    def add(self, name: str, version: str | None, spdx_id: str) -> None:
        """Record the package *spdx_id* of the dataset *name* at *version*
        (the first one built for that identity is kept)."""
        self.packages.setdefault(dataset_identity(name, version), spdx_id)

    def find(self, name: str, version: str | None) -> str | None:
        """The spdxId of the first package built for the dataset *name* at
        exactly *version* (``None`` matches only ``None``); ``None`` when
        there is none."""
        return self.packages.get(dataset_identity(name, version))

    def draw(self, ends: tuple[str, str], rel_type: str, *, once: bool) -> bool:
        """Record the relationship *rel_type* from ``ends[0]`` to ``ends[1]``;
        whether to write it: always unless *once* and one of that type
        between them is drawn already."""
        key = (ends[0], ends[1], rel_type)
        fresh = key not in self.relationships
        self.relationships.add(key)
        return fresh or not once
