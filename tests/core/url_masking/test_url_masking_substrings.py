# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests that :func:`pitloom.core.url_masking._substrings.found_in` answers
exactly as ``in`` does, one by one and by its automaton.

See also: test_url_masking_hits.py in this folder (its time, through the
detector's views).
"""

from __future__ import annotations

import random

import pytest

from pitloom.core.url_masking._substrings import FEW_NEEDLES, found_in


def _expected(text: str, needles: list[str]) -> set[str]:
    return {needle for needle in needles if needle in text}


@pytest.mark.parametrize(
    "alphabet", ["ab", "abc", "a\U0001f600b"], ids=["two", "three", "wide"]
)
def test_found_in_answers_as_in_does(alphabet: str) -> None:
    """Seeded texts and needles over a small alphabet, so needles share
    prefixes and suffixes and the failure links are walked; more needles
    than :data:`FEW_NEEDLES` use the automaton, fewer the plain search."""
    rng = random.Random(741)
    automaton = 0
    for _ in range(300):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 40)))
        count = rng.choice([1, FEW_NEEDLES, FEW_NEEDLES + 1, 60])
        needles = list(
            dict.fromkeys(
                "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 8)))
                for _ in range(count)
            )
        )
        automaton += len(needles) > FEW_NEEDLES
        assert found_in(text, needles) == _expected(text, needles)
    assert automaton > 50


@pytest.mark.parametrize(
    ("text", "needles"),
    [
        ("", ["", *(f"x{i}" for i in range(FEW_NEEDLES))]),
        ("abc", ["", *(f"x{i}" for i in range(FEW_NEEDLES)), "abc", "abcd"]),
        ("aaab", [f"{'a' * i}b" for i in range(FEW_NEEDLES + 2)]),
        ("ab" * 30, [*("ab" * i for i in range(1, 32)), "ba", "bb"]),
    ],
    ids=["empty-text", "empty-needle", "suffix-chain", "longer-than-text"],
)
def test_found_in_edges(text: str, needles: list[str]) -> None:
    """The empty needle is in every text, the empty text too; a needle
    found only through a failure link (``ab`` inside ``aaab``) is found; a
    needle longer than the text is not."""
    assert len(needles) > FEW_NEEDLES
    assert found_in(text, needles) == _expected(text, needles)


def _related(rng: random.Random, alphabet: str, count: int) -> list[str]:
    """*count* needles over *alphabet*, many a prefix, a suffix or an inner
    part of another, overlapping, some repeated."""
    needles: list[str] = []
    while len(needles) < count:
        if needles and rng.random() < 0.6:
            other = rng.choice(needles)
            start = rng.randint(0, len(other))
            cut = other[start : rng.randint(start, len(other))]
            tail = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 2)))
            needles.append(rng.choice([cut, cut + tail, tail + cut, other]))
        else:
            size = rng.randint(1, 12)
            needles.append("".join(rng.choice(alphabet) for _ in range(size)))
    return needles


@pytest.mark.parametrize("count", [16, 17, 18, 33, 100, 1_000, 50_000])
@pytest.mark.parametrize(
    "alphabet",
    ["ab", "abc/:%", "a\U0001f600\U00010000b", "a\ud800b\udfff"],
    ids=["two", "url", "astral", "surrogates"],
)
def test_found_in_on_related_needles(count: int, alphabet: str) -> None:
    """Needles that are prefixes, suffixes or inner parts of one another,
    overlapping in the text, repeated, of astral characters or lone
    surrogates, at each count around :data:`FEW_NEEDLES` and up to 50,000:
    the answer is ``in``'s."""
    rng = random.Random(count)
    for _ in range(3):
        needles = _related(rng, alphabet, count)
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 600)))
        text += rng.choice(needles)
        assert found_in(text, needles) == _expected(text, needles)
