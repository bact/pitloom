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
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, NamedTuple

from pitloom.core.claim import SourceRef
from pitloom.core.claim_entry import place_entry
from pitloom.core.passed_over_room import PassedOverRoom, written_chars

if TYPE_CHECKING:
    from pitloom.core.dataset_metadata import FurtherLicences

__all__ = ["PassedOver", "PassedOverValues"]


class PassedOver(NamedTuple):
    """One value not kept: *field*, of
    :class:`~pitloom.core.dataset_metadata.DatasetMetadata`; *text*, the value
    (one that is no text as JSON); *entry*, its provenance (``""``: none);
    *further*, the licences listed after a licence."""

    field: str
    text: str
    entry: str = ""
    further: FurtherLicences | None = None

    @property
    def texts(self) -> tuple[str, ...]:
        """The value; of a licence, with those listed after it."""
        return (self.text, *(self.further.texts if self.further else ()))

    def of(self, texts: Sequence[str]) -> PassedOver:
        """This with *texts*, some of its own, as its value."""
        first, *rest = texts
        further = self.further and replace(self.further, texts=tuple(rest))
        return PassedOver(self.field, first, self.entry, further if rest else None)


@dataclass
class PassedOverValues:
    """The values of one dataset not kept, in the order met."""

    #: Each value met, once.
    met: dict[PassedOver, None] = field(default_factory=dict)
    #: Those that had :attr:`room`: of a list of licences, each that had.
    held: dict[PassedOver, None] = field(default_factory=dict)
    #: How many of the values met are not held, by field.
    more: Counter[str] = field(default_factory=Counter)
    #: The room of the values held.
    room: PassedOverRoom = field(default_factory=PassedOverRoom, compare=False)

    def add(self, found: PassedOver) -> None:
        """Hold *found*, or count it, the first time it is met."""
        found = found.of(found.texts)  # a caller can give the texts as a list
        if found in self.met:
            return
        self.met[found] = None
        texts = [text for text in found.texts if self.room.take(written_chars(text))]
        if texts:
            self.held[found.of(texts)] = None
        if over := len(found.texts) - len(texts):
            self.more[found.field] += over

    def add_all(self, other: PassedOverValues) -> None:
        """Hold or count what *other* met."""
        for found in other.met:
            self.add(found)

    def place(self, old: str, target: SourceRef) -> None:
        """Name the file read under the label *old* as *target* does, in each
        provenance (:func:`~pitloom.core.claim_entry.place_entry`)."""
        self.met, self.held = (
            {
                one._replace(entry=place_entry(one.entry, old, target)): None
                for one in found
            }
            for found in (self.met, self.held)
        )

    def by_field(self) -> Iterable[tuple[str, list[PassedOver]]]:
        """The values held of each field, in the order the fields were met."""
        found: dict[str, list[PassedOver]] = {}
        for one in self.held:
            found.setdefault(one.field, []).append(one)
        return found.items()
