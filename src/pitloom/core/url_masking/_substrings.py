# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which of many strings occur in a text, in time linear in the text and
the strings: the detector asks it of each view it masks
(:func:`pitloom.core.url_masking.find_url_credentials`), and one search of
the text per view would be quadratic on a text holding many distinct
tokens or decoded values.

See also: :mod:`pitloom.core.url_masking._detect` (its caller). Standard
library only.

Up to :data:`FEW_NEEDLES` strings are each searched for with ``in``; more
are found in one pass of the text by an Aho-Corasick automaton, which
answers exactly as ``in`` does.
"""

from __future__ import annotations

from collections.abc import Collection

__all__ = ["FEW_NEEDLES", "found_in"]

#: The most strings searched for one by one (a pass of the text each).
FEW_NEEDLES = 16
#: Every code point fits in this many bits: a transition's key is its
#: state shifted by it, or-ed with the code point.
_CODE_BITS = 21


def found_in(text: str, needles: Collection[str]) -> set[str]:
    """Each of *needles* that occurs in *text* (``needle in text``)."""
    if len(needles) <= FEW_NEEDLES:
        return {needle for needle in needles if needle in text}
    return _automaton_found(text, needles)


def _automaton_found(text: str, needles: Collection[str]) -> set[str]:
    """:func:`found_in` by one pass of *text*: a trie of *needles* with a
    failure link per state; a state reached is marked, then each mark is
    passed down its failure links, so a needle whose last state is marked
    ends somewhere in *text*."""
    goto, parent, ends = _trie(needles)
    order = _breadth_first(parent)
    fail = [0] * len(parent)
    for state in order:
        up, key = parent[state]
        if up == 0:
            continue
        link = fail[up]
        while link and (link << _CODE_BITS | key) not in goto:
            link = fail[link]
        fail[state] = goto.get(link << _CODE_BITS | key, 0)
    reached = bytearray(len(parent))
    reached[0] = 1
    state = 0
    for char in text:
        key = ord(char)
        child = goto.get(state << _CODE_BITS | key)
        while child is None and state:
            state = fail[state]
            child = goto.get(state << _CODE_BITS | key)
        state = 0 if child is None else child
        reached[state] = 1
    for state in reversed(order):
        if reached[state]:
            reached[fail[state]] = 1
    return {needle for state, needle in ends if reached[state]}


def _trie(
    needles: Collection[str],
) -> tuple[dict[int, int], list[tuple[int, int]], list[tuple[int, str]]]:
    """The trie of *needles*: its transitions (state and code point to
    state), each state's parent and code point (the root's are 0), and the
    last state of each needle."""
    goto: dict[int, int] = {}
    parent = [(0, 0)]
    ends: list[tuple[int, str]] = []
    for needle in needles:
        state = 0
        for char in needle:
            key = state << _CODE_BITS | ord(char)
            child = goto.get(key)
            if child is None:
                child = goto[key] = len(parent)
                parent.append((state, ord(char)))
            state = child
        ends.append((state, needle))
    return goto, parent, ends


def _breadth_first(parent: list[tuple[int, int]]) -> list[int]:
    """Each state but the root, shallower first: a state is made after its
    parent, so its depth is its parent's plus one."""
    depth = [0] * len(parent)
    levels: list[list[int]] = []
    for state in range(1, len(parent)):
        depth[state] = depth[parent[state][0]] + 1
        if depth[state] > len(levels):
            levels.append([])
        levels[depth[state] - 1].append(state)
    return [state for level in levels for state in level]
