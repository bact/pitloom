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

import gc
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from tests._linear_time import (
    CLEAR_RATIO,
    FACTOR,
    HANG_SECONDS,
    MARGIN,
    MIN_FACTOR,
    RATIO_BOUND,
    Guard,
    assert_ends_in_budget,
    assert_linear_time,
    best_time,
    floor_seconds,
    timed_size,
)

#: The helper times real runs on every OS (its floor reads the clock's step).
pytestmark = pytest.mark.platform

#: The short size given to :func:`tests._linear_time.assert_linear_time`.
_SHORT = 1_600
#: The runs of the search of a call of 5 ms per thousand characters: one
#: untimed at the first size, then the best of three at each size until one
#: takes the floor (at *_SHORT*).
_SEARCH = [100, *[100] * 3, *[400] * 3, *[_SHORT] * 3]
#: The quick check before the tries: the short text three times, then one
#: run at the smaller factor (a linear one: no second run).
_QUICK = [*[_SHORT] * 3, MIN_FACTOR * _SHORT]
#: The largest short size of a text of "a"s: sixteen times its text stays
#: within :data:`tests._linear_time.MAX_LONG_BYTES`, four times more would not.
_CAP = 100 * 4**7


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
    """One run of the long text: under the bound, a second could only be
    shorter."""
    run = _FakeRun(_scaled([16.0]))
    _assert(run)
    assert run.calls == [*_SEARCH, *_QUICK, *[_SHORT] * 3, FACTOR * _SHORT]


@pytest.mark.parametrize(
    ("ratio", "tries"),
    [(CLEAR_RATIO + 1, 1), (CLEAR_RATIO - 1, 3)],
    ids=["clear-fails-at-once", "noisy-tried-three-times"],
)
def test_a_ratio_over_twice_the_bound_is_not_tried_again(
    ratio: float, tries: int
) -> None:
    """One try (six runs) for a ratio over twice the bound, three for one
    just under it; each after the search."""
    run = _FakeRun(_scaled([ratio]))
    with pytest.raises(AssertionError, match="ratio"):
        _assert(run)
    assert len(run.calls) == len(_SEARCH) + len(_QUICK) + 6 * tries


def test_a_noisy_ratio_is_tried_again_and_passes_under_the_bound() -> None:
    """Two tries of six runs over the bound, then a third whose first long
    run is under it."""
    run = _FakeRun(_scaled([RATIO_BOUND + 5, RATIO_BOUND + 1, 16.0]))
    _assert(run)
    assert len(run.calls) == len(_SEARCH) + len(_QUICK) + 6 * 2 + 4


def test_an_equal_term_quadratic_call_fails_at_once() -> None:
    """A call whose quadratic part equals its linear part at the measured
    size: 136 times at sixteen times passes the quick check (under twice its
    bound, 160); at sixty-four times a run takes 20.8 s, so after one the
    next may take 41.6 s even if linear, past the budget: refused."""

    def cost(size: int, _attempt: int) -> float:
        unit = size / 1_000
        return 0.005 * unit + 0.005 * unit * unit

    run = _FakeRun(cost)
    with pytest.raises(AssertionError, match="over budget: likely super-linear"):
        assert_linear_time(run, lambda n: "a" * n, 16_000, run.clock)
    # Measured at 1 000 characters, the first size of 10 ms.
    assert run.calls == [
        *[1_000] * 7,
        MIN_FACTOR * 1_000,
        *[1_000] * 3,
        FACTOR * 1_000,
    ]


def test_a_run_that_may_pass_the_budget_is_refused_before_it_starts() -> None:
    """A call with equal linear and quadratic parts of 0.1 s at the short
    size passes the quick check (136 times at sixteen times, 27.2 s); a run
    at sixty-four times would take 217.6 s even if linear, with the margin
    (four times, twice), so it never starts: the ratio is measured at
    sixteen times, where a second run may take 54.4 s, past the budget, so
    it never starts either, and the measurement ends inside the budget."""

    def cost(size: int, _attempt: int) -> float:
        unit = size / _SHORT
        return 0.1 * unit + 0.1 * unit * unit

    run = _FakeRun(cost)
    with pytest.raises(AssertionError, match="at 25600 characters may take 54.4 s"):
        assert_linear_time(run, lambda n: "a" * n, _SHORT, run.clock, first=_SHORT)
    assert FACTOR * _SHORT not in run.calls
    assert run.now < HANG_SECONDS


def test_a_linear_call_near_the_budget_is_not_refused() -> None:
    """A linear call of 0.15 s at the short size: its run at sixty-four
    times takes 9.6 s, predicted at most 19.2 s, and the measurement,
    13.5 s in all, ends inside the budget without a refusal."""
    run = _FakeRun(lambda size, _attempt: 0.15 * size / _SHORT)
    assert_linear_time(run, lambda n: "a" * n, _SHORT, run.clock, first=_SHORT)
    assert run.calls.count(FACTOR * _SHORT) == 1
    assert run.now == pytest.approx(13.5)


@pytest.mark.parametrize(
    ("short_seconds", "factor"), [(0.38, FACTOR), (0.39, MIN_FACTOR), (0.4, MIN_FACTOR)]
)
def test_a_slow_linear_call_is_measured_where_a_run_fits_the_budget(
    short_seconds: float, factor: int
) -> None:
    """A linear call whose run at sixty-four times would not end inside the
    budget even if linear (0.4 s at the short size: 10.4 s spent, a run
    predicted at 51.2 s) is measured at sixteen times, and passes; so is one
    that would fit but for the short runs of the try itself (0.39 s: 58.89 s
    without them, 60.06 s with); one just faster (0.38 s: 9.88 s spent,
    48.64 s predicted) at sixty-four times."""
    run = _FakeRun(lambda size, _attempt: short_seconds * size / _SHORT)
    assert_linear_time(run, lambda n: "a" * n, _SHORT, run.clock, first=_SHORT)
    long_runs = [size for size in run.calls if size > _SHORT]
    assert long_runs[-1] == factor * _SHORT
    assert run.now < HANG_SECONDS


def test_one_slow_run_at_sixteen_times_is_tried_again() -> None:
    """A linear call whose first run at sixteen times is slowed to 250
    times the short one (a pause of the machine) passes: the quick check
    takes the best of up to three runs, as a try does."""
    slowed = [False]

    def cost(size: int, _attempt: int) -> float:
        base = 0.005 * size / 1_000
        if size == MIN_FACTOR * _SHORT and not slowed[0]:
            slowed[0] = True
            return 0.005 * _SHORT / 1_000 * 250
        return base

    run = _FakeRun(cost)
    _assert(run)
    assert run.calls.count(MIN_FACTOR * _SHORT) == 2


def test_one_slow_short_run_does_not_refuse_the_run_after_it() -> None:
    """A linear call of 0.1 s at the short size whose second run there is
    slowed to 2 s (a pause of the machine): the run at sixteen times is
    predicted from the shorter one, 3.2 s with the margin; from the last run
    it would be 64 s, past the budget, and refused."""
    seconds = {_SHORT: iter([0.1, 2.0]), MIN_FACTOR * _SHORT: iter([1.6])}
    now = [0.0]

    def run(text: str) -> None:
        now[0] += next(seconds[len(text)])

    guard = Guard(lambda: now[0], 0.0)
    for _ in range(2):
        guard.timed(run, "a" * _SHORT)
    assert guard.predicted(MIN_FACTOR * _SHORT) == pytest.approx(3.2)
    assert guard.timed(run, "a" * MIN_FACTOR * _SHORT) == pytest.approx(1.6)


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
        return (0.010 if calls == 1 else 0.0) + 0.006 * (size / 400) ** 2

    # 0.006, not 0.005: at 0.005 the guard refuses the second 16x run as
    # over budget before a ratio is reported; the call fails either way.
    run = _FakeRun(cost)
    with pytest.raises(AssertionError, match="ratio 256.0 at 16 times"):
        _assert(run)


def test_the_short_text_is_the_first_size_long_enough_to_time() -> None:
    """A run as long as the floor is timed at that size, never under it."""
    run = _FakeRun(lambda size, _attempt: 0.006 * (size >= 400))
    assert timed_size(run, lambda n: "a" * n, _SHORT, run.clock) == (400, True)
    assert run.calls == [100, *[100] * 3, *[400] * 3]
    named = _FakeRun(lambda size, _attempt: 0.006 * (size >= 30))
    found = timed_size(named, lambda n: "a" * n, _SHORT, named.clock, 10)
    assert found == (40, True)
    assert named.calls == [10, *[10] * 3, *[40] * 3]


@pytest.mark.parametrize(
    ("per_char", "sized"),
    [(0.006 / 100_000, (102_400, True)), (0.0, (_CAP, False))],
    ids=["grows-past-the-caller", "stops-at-the-cap"],
)
def test_a_fast_call_is_sized_up_to_the_memory_cap(
    per_char: float, sized: tuple[int, bool]
) -> None:
    """Under the floor at the caller's size, the text grows by four times
    until a run takes the floor, or until sixteen times it would pass the
    memory cap: there it is untimed. Measured, not listed."""
    run = _FakeRun(lambda size, _attempt: per_char * size)
    assert timed_size(run, lambda n: "a" * n, _SHORT, run.clock) == sized


def test_a_quadratic_part_starting_above_the_short_size_fails() -> None:
    """Linear up to 3 000 characters, quadratic past them: timed at the
    short size, the long run shows the quadratic part."""

    def cost(size: int, _attempt: int) -> float:
        over = max(0, size - 3_000) / 1_000
        return 0.005 * size / 1_000 + 0.005 * over * over

    run = _FakeRun(cost)
    with pytest.raises(AssertionError, match="ratio"):
        assert_linear_time(run, lambda n: "a" * n, _SHORT, run.clock)


@pytest.mark.parametrize(
    ("long_seconds", "fails"),
    [
        (0.001, False),
        (MARGIN * MIN_FACTOR * 0.005 - 0.001, False),
        (MARGIN * MIN_FACTOR * 0.005 + 0.001, True),
    ],
    ids=["constant", "under", "over"],
)
def test_a_call_under_the_floor_at_the_cap_is_held_to_the_absolute_bound(
    long_seconds: float, fails: bool
) -> None:
    """Under the floor even at the size cap, the short run counts as the
    floor: the long run (sixteen times, the factor the memory cap leaves)
    must stay under the floor times the bound."""

    def cost(size: int, _attempt: int) -> float:
        return long_seconds if size == MIN_FACTOR * _CAP else 0.001

    run = _FakeRun(cost)
    if not fails:
        _assert(run)
        return
    with pytest.raises(AssertionError, match=f"under the floor at {_CAP} characters"):
        _assert(run)


def test_a_short_run_timed_in_the_search_is_never_floored() -> None:
    """Sized where a run took the floor, a later best just under it is
    noise: the ratio is the check, not the absolute bound."""
    times = iter(
        [0.006] * 7 + [0.0049 * MIN_FACTOR] + [0.0049] * 3 + [0.0049 * FACTOR] * 3
    )
    run = _FakeRun(lambda _size, _attempt: next(times))
    assert_linear_time(run, lambda n: "a" * n, 4 * 400, run.clock, first=400)


def test_no_try_starts_once_the_budget_is_spent() -> None:
    """The search's runs at the short size take a third of the budget
    each: after one, the next may take two thirds (the margin), past the
    budget, so it is refused, and no try of the ratio starts."""
    noisy = _scaled([RATIO_BOUND + 1])

    def cost(size: int, attempt: int) -> float:
        scale = HANG_SECONDS / 3 / 0.008 if size >= _SHORT else 1.0
        return noisy(size, attempt) * scale

    run = _FakeRun(cost)
    with pytest.raises(AssertionError, match="over budget"):
        _assert(run)
    assert len(run.calls) == len(_SEARCH) - 2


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


def test_a_quadratic_part_too_small_at_sixteen_times_fails_at_sixty_four() -> None:
    """A quadratic part a quarter of the time at the short size: about 65
    at sixteen times (passed the quick check, and at a bound of 64 it
    slipped one run in three), about 900 at sixty-four times: it fails."""

    def cost(size: int, _attempt: int) -> float:
        unit = size / _SHORT
        return 0.008 * unit + 0.002 * unit * unit

    run = _FakeRun(cost)
    with pytest.raises(AssertionError, match="at 64 times 1600"):
        _assert(run)


@pytest.mark.parametrize("fails", [False, True], ids=["returns", "raises"])
@pytest.mark.parametrize("before", [True, False], ids=["on", "off"])
def test_a_run_is_timed_with_the_collector_paused(before: bool, fails: bool) -> None:
    """A collection's time depends on the heap the earlier tests left, so
    it is no part of a run's; the collector is left as it was found."""
    seen: list[bool] = []

    def run(_text: str) -> None:
        seen.append(gc.isenabled())
        if fails:
            raise ValueError("run")

    was = gc.isenabled()
    try:
        (gc.enable if before else gc.disable)()
        if fails:
            with pytest.raises(ValueError, match="run"):
                best_time(run, "")
        else:
            best_time(run, "")
        assert gc.isenabled() is before
    finally:
        (gc.enable if was else gc.disable)()
    assert seen
    assert not any(seen)


#: The test files that read the processor clock themselves, each knowing that
#: its step is 16 ms on Windows, so that a short run can take no time at all.
_OWN_CLOCK = {
    "_linear_time.py",
    "test_linear_time.py",
    "test_spdx3_credentials_linear_time.py",
    "test_spdx3_credentials_unreadable.py",
}


def test_a_growth_is_measured_by_the_helper() -> None:
    """A ratio of two times taken by hand divides by zero, or is compared with
    it, on a coarse clock: use :func:`tests._linear_time.assert_linear_time`."""
    found = {
        path.name
        for path in Path(__file__).parent.rglob("*.py")
        if "process_time" in path.read_text(encoding="utf-8")
    }
    assert found <= _OWN_CLOCK
