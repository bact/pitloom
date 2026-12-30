# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What later references to a dataset state, where the first one's value
stands: the candidates passed over of its conflict records.

See also: :mod:`pitloom.core.dataset_merge` (which holds them) and
:mod:`pitloom.assemble.spdx3._dataset_conflicts` (the records).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, NamedTuple

if TYPE_CHECKING:
    from pitloom.core.dataset_metadata import FurtherLicences

__all__ = ["MAX_PASSED_OVER", "PassedOver", "PassedOverValues"]

#: The most values held for one dataset: a file can state a dataset any
#: number of times, and each value is a candidate of a record.
MAX_PASSED_OVER: Final = 1000


class PassedOver(NamedTuple):
    """One value not kept: *field*, of
    :class:`~pitloom.core.dataset_metadata.DatasetMetadata`; *text*, the value
    (one that is no text as JSON); *entry*, its provenance (``""``: none);
    *further*, the licences listed after a licence."""

    field: str
    text: str
    entry: str = ""
    further: FurtherLicences | None = None


@dataclass
class PassedOverValues:
    """The values of one dataset not kept, in the order met."""

    #: Each value once, at most :data:`MAX_PASSED_OVER`.
    held: dict[PassedOver, None] = field(default_factory=dict)
    #: How many more were met, by field.
    more: Counter[str] = field(default_factory=Counter)

    def add(self, found: PassedOver) -> None:
        """Hold *found*, or count it."""
        if found in self.held or len(self.held) < MAX_PASSED_OVER:
            self.held[found] = None
        else:
            self.more[found.field] += 1

    def add_all(self, other: PassedOverValues) -> None:
        """Hold what *other* holds, and count what it counts."""
        for found in other.held:
            self.add(found)
        self.more.update(other.more)

    def by_field(self) -> Iterable[tuple[str, list[PassedOver]]]:
        """The values held of each field, in the order the fields were met."""
        found: dict[str, list[PassedOver]] = {}
        for one in self.held:
            found.setdefault(one.field, []).append(one)
        return found.items()
