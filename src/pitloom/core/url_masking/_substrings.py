# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which of many strings occur in a text, in time linear in the text and
the strings and memory of a few bytes per character of the strings: the
detector asks it of each view a decode or a normalisation made
(:func:`pitloom.core.url_masking.find_url_credentials`), where one search
of the text per view would be quadratic.

See also: :mod:`pitloom.core.url_masking._detect` (its caller). Standard
library only.

Up to :data:`FEW_NEEDLES` strings are each searched for with ``in``; more
are found in one pass of the text by an Aho-Corasick automaton, which
answers exactly as ``in`` does. Its trie is held in flat arrays: the
states numbered breadth first, so the children of a state are a run,
sorted by code point, found by bisection.
"""

from __future__ import annotations

from array import array
from bisect import bisect_left
from collections.abc import Collection

__all__ = ["FEW_NEEDLES", "found_in"]

#: The most strings searched for one by one (a pass of the text each).
FEW_NEEDLES = 16


def found_in(text: str, needles: Collection[str]) -> set[str]:
    """Each of *needles* that occurs in *text* (``needle in text``)."""
    if len(needles) <= FEW_NEEDLES:
        return {needle for needle in needles if needle in text}
    return _Trie(sorted(set(needles))).found(text)


class _Trie:
    """The trie of sorted distinct *words* with a failure link per state:
    state 0 is the root; the children of state ``s`` are the states from
    ``first[s]`` to ``first[s + 1]``, their code points in ``codes``."""

    def __init__(self, words: list[str]) -> None:
        self.first = array("i")
        self.codes = array("i", [0])
        self.fail = array("i", [0])
        #: The last state of each word.
        self.ends: list[tuple[int, str]] = []
        # The words below each state (a run of *words*) and its depth, while
        # it is built.
        low, high, depths = array("i", [0]), array("i", [len(words)]), array("i", [0])
        state = 0
        while state < len(low):
            self.first.append(len(low))
            i, end, depth = low[state], high[state], depths[state]
            while i < end and len(words[i]) == depth:
                self.ends.append((state, words[i]))
                i += 1
            while i < end:
                char = words[i][depth]
                j = i + 1
                while j < end and words[j][depth] == char:
                    j += 1
                low.append(i)
                high.append(j)
                depths.append(depth + 1)
                self.codes.append(ord(char))
                self.fail.append(self._link(state, ord(char)))
                i = j
            state += 1
        self.first.append(len(low))

    def child(self, state: int, code: int) -> int:
        """The child of *state* by *code*, else -1."""
        low, high = self.first[state], self.first[state + 1]
        found = bisect_left(self.codes, code, low, high)
        return found if found < high and self.codes[found] == code else -1

    def found(self, text: str) -> set[str]:
        """The words in *text*, by one pass of it: a state reached is
        marked, then each mark is passed down its failure links (deeper
        states first), so a word whose last state is marked ends somewhere
        in *text*."""
        reached = bytearray(len(self.fail))
        reached[0] = 1
        state = 0
        for char in text:
            code = ord(char)
            found = self.child(state, code)
            while found < 0 and state:
                state = self.fail[state]
                found = self.child(state, code)
            state = max(found, 0)
            reached[state] = 1
        for state in range(len(reached) - 1, 0, -1):
            if reached[state]:
                reached[self.fail[state]] = 1
        return {word for state, word in self.ends if reached[state]}

    def _link(self, parent: int, code: int) -> int:
        """The failure link of the child of *parent* by *code*: every state
        shallower than it already has its children."""
        if parent == 0:
            return 0
        link = self.fail[parent]
        while True:
            found = self.child(link, code)
            if found >= 0 or link == 0:
                return max(found, 0)
            link = self.fail[link]
