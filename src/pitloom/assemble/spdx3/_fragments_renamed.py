# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The id an element has once merged, for a text that names it: a conflict
record's value, which no rewrite of the references reaches.

See also: :mod:`pitloom.assemble.spdx3._fragments_conflicts`.
"""

from __future__ import annotations

__all__ = ["RenamedIds"]


class RenamedIds:
    """The ids a merge gave up for others."""

    def __init__(self) -> None:
        #: Fragment -> the id of each of its elements that folded into
        #: another -> that one's, when it folded.
        self.folded: dict[str, dict[str, str]] = {}
        #: The id of each element a fragment folded, which no other has -> that
        #: of the one kept, once every fragment is folded.
        self.gone: dict[str, str] = {}
        #: The id of each relationship that folded into another -> that one's.
        self.relationships: dict[str, str] = {}
        #: The id of each conflict record another replaced -> that one's.
        self.replaced: dict[str, str] = {}
        #: An id of the document -> the one its element took later, and when.
        self._promoted: dict[str, tuple[int, str]] = {}
        self._steps = 0

    def promoted(self, old: str, new: str) -> None:
        """The element with the id *old* now has *new*."""
        self._steps += 1
        self._promoted[old] = self._steps, new

    def follow(self, moved: dict[str, str]) -> None:
        """Each conflict record of *moved* was replaced, after those of
        :attr:`replaced`."""
        before = {old: moved.get(new, new) for old, new in self.replaced.items()}
        self.replaced = {**before, **moved}

    def now(self, text: str, fragment: str | None = None) -> str:
        """The id now of the element *text* names, in *fragment*'s own words
        when given; any other text as it is."""
        if fragment is not None:
            text = self.folded.get(fragment, {}).get(text, text)
        last = 0
        while text in self._promoted and self._promoted[text][0] > last:
            last, text = self._promoted[text]
        return self.gone.get(text, text)
