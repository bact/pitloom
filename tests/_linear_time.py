# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Measure that a call's time grows linearly with its text's length: the
ratio of the time on a text five times as long, not a wall-clock bound, so
a slow or loaded runner, or coverage tracing, cancels out.

See also: tests/core/url_masking/test_url_masking_linear_time.py,
tests/test_log_text.py, tests/export/test_spdx3_credentials_linear_time.py,
tests/core/test_model_originators.py and
tests/core/url_masking/test_url_masking_checkout.py, which use it;
tests/test_linear_time.py (its own tests);
``_growth`` in tests/core/url_masking/test_url_masking_hits.py, a second
helper for the same job (factor 16, bound 64, the size chosen by the clock).
"""

from __future__ import annotations

import time
from collections.abc import Callable

#: The ratio of five times the text that a linear call stays under (about 5,
#: up to 15 on a loaded runner; a quadratic one gives about 25, one with a
#: linear part as large at 100k characters 15.3). Counting the characters
#: the masker's patterns scan would be deterministic (roadmap follow-up).
RATIO_BOUND = 15

#: A ratio over this is not noise: it fails without a further try.
CLEAR_RATIO = 2 * RATIO_BOUND

#: Seconds :func:`assert_linear_time` may spend: no try starts after them
#: (a linear call's whole measurement takes under a second); the ratio
#: carries the meaning.
HANG_SECONDS = 60

#: The shortest time a measurement counts as, so a run too fast to time does
#: not make the ratio noise.
_FLOOR_SECONDS = 0.005

#: A clock in seconds, :func:`time.perf_counter` unless a test fakes it.
Clock = Callable[[], float]


def best_time(
    run: Callable[[str], object], text: str, clock: Clock = time.perf_counter
) -> float:
    """The shortest of three runs of *run* on *text*."""
    times = []
    for _ in range(3):
        started = clock()
        run(text)
        times.append(clock() - started)
    return min(times)


def check_budget(clock: Clock, started: float | None) -> None:
    """Fail when :data:`HANG_SECONDS` have passed on *clock* since
    *started*; nothing when *started* is ``None`` (no budget)."""
    if started is None:
        return
    spent = clock() - started
    if spent >= HANG_SECONDS:
        raise AssertionError(
            f"too slow to measure: {spent:.0f} s spent, the budget is {HANG_SECONDS} s"
        )


def settled_ratio(
    measure: Callable[[], float],
    tries: int = 3,
    clock: Clock = time.perf_counter,
    started: float | None = None,
) -> float:
    """The least of up to *tries* measured ratios, stopping at the first under
    :data:`RATIO_BOUND`: a loaded runner slows one measurement, and a quadratic
    call is over the bound on every try. A ratio over :data:`CLEAR_RATIO` is
    returned at once, without a further try. With *started*, the budget
    (:func:`check_budget`) is checked before each try."""
    ratio = float("inf")
    for _ in range(tries):
        check_budget(clock, started)
        ratio = min(ratio, measure())
        if ratio < RATIO_BOUND or ratio > CLEAR_RATIO:
            break
    return ratio


def linear_ratio(
    run: Callable[[str], object],
    make: Callable[[int], str],
    short: int = 100_000,
    clock: Clock = time.perf_counter,
    started: float | None = None,
) -> float:
    """The settled ratio of *run*'s best time on ``make(5 * short)`` to its
    best time on ``make(short)`` (at least 5 ms)."""

    def measure() -> float:
        first = max(best_time(run, make(short), clock), _FLOOR_SECONDS)
        return best_time(run, make(5 * short), clock) / first

    return settled_ratio(measure, clock=clock, started=started)


def assert_linear_time(
    run: Callable[[str], object],
    make: Callable[[int], str],
    short: int = 100_000,
    clock: Clock = time.perf_counter,
) -> None:
    """Fail unless :func:`linear_ratio` of *run* is under :data:`RATIO_BOUND`
    (a quadratic call: about 25), measured at a twentieth of *short* first,
    then at *short*. A try (the best of three runs at each size) is repeated
    only for a ratio between the bound and :data:`CLEAR_RATIO`; no try starts
    once :data:`HANG_SECONDS` are spent, and a measurement still running then
    fails when it ends ("too slow to measure"). So a call failing costs at
    most the budget and one try.

    Two limits of the measure. A run at *short* under the floor (5 ms) counts
    as 5 ms, so the check is in effect only that the run at five times
    *short* takes under 75 ms (floor times bound): choose *short* so that one
    run takes 5 ms or more where the call allows. And a quadratic term as
    large as the linear part at *short* gives a ratio of 15 (linear 5,
    quadratic 25), at the bound: only a quadratic part that dominates
    fails surely."""
    started = clock()
    for size in (short // 20, short):
        ratio = linear_ratio(run, make, size, clock, started)
        assert ratio < RATIO_BOUND, f"ratio {ratio:.1f} at {size} characters"
    check_budget(clock, started)
