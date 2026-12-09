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

import time
from collections.abc import Callable

import pytest

from tests._linear_time import (
    CLEAR_RATIO,
    FACTOR,
    HANG_SECONDS,
    RATIO_BOUND,
    assert_ends_in_budget,
    assert_linear_time,
    floor_seconds,
    timed_size,
)

#: The helper times real runs on every OS (its floor reads the clock's step).
pytestmark = pytest.mark.platform

#: The short size given to :func:`tests._linear_time.assert_linear_time`.
_SHORT = 1_600
#: The runs of the search before it settles on *_SHORT*: one untimed at the
#: first size, then the best of three at each size under *_SHORT*.
_SEARCH = [100, *[100] * 3, *[400] * 3]


class _FakeRun:
    """A call whose run on a text of *n* characters moves a fake clock by
    ``cost(n, k)`` seconds, *k* the try (counted by the runs on the long
    text, three per try)."""

    def __init__(self, cost: Callable[[int, int], float]) -> None:
        self.now = 0.0
        self.cost = cost
        self.calls: list[int] = []

    def clock(self) -> float:
        """The fake time."""
        return self.now

    def __call__(self, text: str) -> None:
        size = len(text)
        long_runs = sum(1 for n in self.calls if n == size and n == FACTOR * _SHORT)
        self.calls.append(size)
        self.now += self.cost(size, long_runs // 3)


def _scaled(ratio_per_try: list[float]) -> Callable[[int, int], float]:
    """A cost of 5 ms per thousand characters (under the floor below the
    short size), but at sixteen times the short size the time of the short
    one times the ratio of the try (the last ratio for every later try)."""

    def cost(size: int, attempt: int) -> float:
        base = 0.005 * size / 1_000
        if size != FACTOR * _SHORT:
            return base
        ratio = ratio_per_try[min(attempt, len(ratio_per_try) - 1)]
        return 0.005 * _SHORT / 1_000 * ratio

    return cost


def _assert(run: _FakeRun) -> None:
    assert_linear_time(run, lambda n: "a" * n, _SHORT, run.clock)


def test_a_linear_call_passes_after_one_try() -> None:
    run = _FakeRun(_scaled([16.0]))
    _assert(run)
    assert run.calls == [*_SEARCH, *[_SHORT] * 3, *[FACTOR * _SHORT] * 3]


@pytest.mark.parametrize(
    ("ratio", "tries"),
    [(CLEAR_RATIO + 1, 1), (CLEAR_RATIO - 1, 3)],
    ids=["clear-fails-at-once", "noisy-tried-three-times"],
)
def test_a_ratio_over_twice_the_bound_is_not_tried_again(
    ratio: float, tries: int
) -> None:
    """One try (six runs) for a ratio over twice the bound, three for one
    just under it; each after the search's two runs."""
    run = _FakeRun(_scaled([ratio]))
    with pytest.raises(AssertionError, match="ratio"):
        _assert(run)
    assert len(run.calls) == len(_SEARCH) + 6 * tries


def test_a_noisy_ratio_is_tried_again_and_passes_under_the_bound() -> None:
    run = _FakeRun(_scaled([RATIO_BOUND + 5, RATIO_BOUND + 1, 16.0]))
    _assert(run)
    assert len(run.calls) == len(_SEARCH) + 6 * 3


def test_an_equal_term_quadratic_call_fails_at_once() -> None:
    """A call whose quadratic part equals its linear part at the measured
    size: (16 + 256) / 2 = 136 times the time, over twice the bound (at a
    factor of five and a bound of 15, it sat at the bound)."""

    def cost(size: int, _attempt: int) -> float:
        unit = size / 1_000
        return 0.005 * unit + 0.005 * unit * unit

    run = _FakeRun(cost)
    with pytest.raises(AssertionError, match="ratio 136.0"):
        assert_linear_time(run, lambda n: "a" * n, 16_000, run.clock)
    # Measured at 1 000 characters, the first size of 10 ms: one try only.
    assert run.calls == [1_000, *[1_000] * 3, *[1_000] * 3, *[16_000] * 3]


def test_a_first_call_cost_does_not_hide_a_quadratic_call() -> None:
    """A call that pays 10 ms once (an import, a cache) and is quadratic: the
    untimed first run absorbs the cost, the text is sized where the body
    takes the floor, and the ratio shows the quadratic body (sized from the
    first run alone, the 10 ms made the smallest text the short one, its
    time lifted to the floor, and the ratio passed)."""
    calls = 0

    def cost(size: int, _attempt: int) -> float:
        nonlocal calls
        calls += 1
        return (0.010 if calls == 1 else 0.0) + 0.005 * (size / 400) ** 2

    run = _FakeRun(cost)
    with pytest.raises(AssertionError, match="ratio 256.0"):
        _assert(run)


def test_the_short_text_is_the_first_size_long_enough_to_time() -> None:
    """A run as long as the floor is timed at that size, never under it."""
    run = _FakeRun(lambda size, _attempt: 0.006 * (size >= 400))
    assert timed_size(run, lambda n: "a" * n, _SHORT, run.clock) == 400
    assert run.calls == _SEARCH
    named = _FakeRun(lambda size, _attempt: 0.006 * (size >= 30))
    assert timed_size(named, lambda n: "a" * n, _SHORT, named.clock, 10) == 40
    assert named.calls == [10, *[10] * 3, *[40] * 3]


@pytest.mark.parametrize(
    ("long_seconds", "floor_ok", "fails"),
    [
        (0.001, True, None),
        (RATIO_BOUND * 0.005 - 0.001, True, None),
        (RATIO_BOUND * 0.005 + 0.001, True, "ratio"),
        (0.001, False, "too fast to time: under 5.0 ms at 1600 characters"),
    ],
    ids=["constant", "under", "over", "not-accepted"],
)
def test_a_call_too_fast_to_time_is_said_and_counts_as_the_floor(
    long_seconds: float, floor_ok: bool, fails: str | None
) -> None:
    """Under the floor even at the short size, the check fails unless the
    caller accepts it knowingly (*floor_ok*); then the short run counts as
    the floor: the long run must stay under the floor times the bound."""

    def cost(size: int, _attempt: int) -> float:
        return long_seconds if size == FACTOR * _SHORT else 0.001

    run = _FakeRun(cost)

    def check() -> None:
        make: Callable[[int], str] = lambda n: "a" * n  # noqa: E731
        assert_linear_time(run, make, _SHORT, run.clock, floor_ok=floor_ok)

    if fails is None:
        check()
    else:
        with pytest.raises(AssertionError, match=fails):
            check()


def test_a_short_run_timed_in_the_search_is_never_floored() -> None:
    """Sized below *_SHORT* where a run took the floor, a later best just
    under it is noise: the check does not say "too fast to time"."""
    times = iter([0.005] * 7 + [0.0049] * 3 + [0.0049 * 16] * 3)
    run = _FakeRun(lambda _size, _attempt: next(times))
    assert_linear_time(run, lambda n: "a" * n, 4 * 400, run.clock, first=400)


def test_no_try_starts_once_the_budget_is_spent() -> None:
    """A noisy ratio would be tried again, but the first try took the whole
    budget (three runs of a third of it at the short size): it fails before
    a second try."""
    noisy = _scaled([RATIO_BOUND + 1])

    def cost(size: int, attempt: int) -> float:
        scale = HANG_SECONDS / 3 / 0.008 if size >= _SHORT else 1.0
        return noisy(size, attempt) * scale

    run = _FakeRun(cost)
    with pytest.raises(AssertionError, match="too slow to measure"):
        _assert(run)
    assert len(run.calls) == len(_SEARCH) + 6


@pytest.mark.parametrize(
    ("seconds", "passes"), [(HANG_SECONDS - 1, True), (HANG_SECONDS, False)]
)
def test_a_call_ends_in_the_budget_or_fails(seconds: float, passes: bool) -> None:
    run = _FakeRun(lambda _size, _attempt: seconds)
    if passes:
        assert_ends_in_budget(lambda: run(""), run.clock)
    else:
        with pytest.raises(AssertionError, match="too slow"):
            assert_ends_in_budget(lambda: run(""), run.clock)


def test_the_floor_has_four_steps_of_the_real_clock_only() -> None:
    assert floor_seconds(lambda: 0.0) == 0.005
    assert floor_seconds(time.perf_counter) >= 0.005
