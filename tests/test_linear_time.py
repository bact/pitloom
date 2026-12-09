# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests of the linear-time measurement (tests/_linear_time.py) on a fake
clock: each fake run moves the clock by a cost chosen for its text's length
and its try, so no test here reads real time.

See also: tests/core/url_masking/test_url_masking_linear_time.py (the retry
of a noisy ratio, on given ratios).
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from tests._linear_time import HANG_SECONDS, RATIO_BOUND, assert_linear_time

#: The short size given to :func:`tests._linear_time.assert_linear_time`.
_SHORT = 1_000


class _FakeRun:
    """A call whose run on a text of *n* characters moves a fake clock by
    ``cost(n, k)`` seconds, *k* the try (counted by the runs on the long
    text of the size measured last, three per try)."""

    def __init__(self, cost: Callable[[int, int], float]) -> None:
        self.now = 0.0
        self.cost = cost
        self.calls: list[int] = []

    def clock(self) -> float:
        """The fake time."""
        return self.now

    def __call__(self, text: str) -> None:
        size = len(text)
        long_runs = sum(1 for n in self.calls if n == size and n == 5 * _SHORT)
        self.calls.append(size)
        self.now += self.cost(size, long_runs // 3)


def _scaled(ratio_per_try: list[float]) -> Callable[[int, int], float]:
    """A cost of 10 ms per thousand characters, but at 5 x the short size
    the time of the short one times the ratio of the try (the last ratio
    for every later try)."""

    def cost(size: int, attempt: int) -> float:
        base = 0.01 * size / _SHORT
        if size != 5 * _SHORT:
            return base
        ratio = ratio_per_try[min(attempt, len(ratio_per_try) - 1)]
        return 0.01 * ratio

    return cost


def _assert(run: _FakeRun) -> None:
    assert_linear_time(run, lambda n: "a" * n, _SHORT, run.clock)


def test_a_linear_call_passes_after_one_try_per_size() -> None:
    run = _FakeRun(_scaled([5.0]))
    _assert(run)
    assert len(run.calls) == 2 * 6


@pytest.mark.parametrize(
    ("ratio", "tries"),
    [(2 * RATIO_BOUND + 1, 1), (2 * RATIO_BOUND - 1, 3)],
    ids=["clear-fails-at-once", "noisy-tried-three-times"],
)
def test_a_ratio_over_twice_the_bound_is_not_tried_again(
    ratio: float, tries: int
) -> None:
    """At the short size, after the twentieth's linear try: one try (six
    runs) for a ratio over twice the bound, three for one just under it."""
    run = _FakeRun(_scaled([ratio]))
    with pytest.raises(AssertionError, match="ratio"):
        _assert(run)
    assert len(run.calls) == 6 + 6 * tries


def test_a_noisy_ratio_is_tried_again_and_passes_under_the_bound() -> None:
    run = _FakeRun(_scaled([RATIO_BOUND + 5, RATIO_BOUND + 1, 5.0]))
    _assert(run)
    assert len(run.calls) == 6 + 6 * 3


def test_no_try_starts_once_the_budget_is_spent() -> None:
    """A noisy ratio would be tried again, but the first try at the short
    size took the whole budget (three runs of a third of it at the short
    size): it fails before a second try."""
    noisy = _scaled([RATIO_BOUND + 1])

    def cost(size: int, attempt: int) -> float:
        scale = HANG_SECONDS / 3 / 0.01 if size >= _SHORT else 1.0
        return noisy(size, attempt) * scale

    run = _FakeRun(cost)
    with pytest.raises(AssertionError, match="too slow to measure"):
        _assert(run)
    assert len(run.calls) == 6 + 6
