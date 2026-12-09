# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Measure that a call's time grows linearly with its text's length: the
ratio of the time on a text sixteen times as long, not a wall-clock bound,
so a slow or loaded runner, or coverage tracing, cancels out.

The shorter text is sized by the clock: from a sixteenth of the size a
caller gives (or the first size it names), four times larger each step,
until one run takes long enough to time (5 ms and four steps of the
clock), so a run too fast to time does not make the ratio noise.

See also: tests/core/url_masking/test_url_masking_linear_time.py,
tests/core/url_masking/test_url_masking_hits.py,
tests/core/url_masking/test_url_masking_modes.py,
tests/core/url_masking/test_url_masking_query.py,
tests/core/url_masking/test_url_masking_checkout.py, tests/test_log_text.py,
tests/export/test_spdx3_credentials_linear_time.py and
tests/core/test_model_originators.py, which use it; tests/test_linear_time.py
(its own tests).
"""

from __future__ import annotations

import functools
import time
from collections.abc import Callable
from typing import NamedTuple

#: How many times longer the long text is than the short one.
FACTOR = 16

#: The ratio a linear call stays under: about 16, up to about 65 on a loaded
#: runner (a try is repeated); a quadratic call gives about 256, one whose
#: quadratic part is as large as its linear part at the short size 136, both
#: over :data:`CLEAR_RATIO`. A call passes only while its quadratic part is
#: under a quarter of its linear part at the short size.
RATIO_BOUND = 64

#: A ratio over this is not noise: it fails without a further try.
CLEAR_RATIO = 2 * RATIO_BOUND

#: Seconds a measurement may spend: no try starts after them (a linear
#: call's whole measurement takes about a second); the ratio carries the
#: meaning. Also the bound of :func:`assert_ends_in_budget`.
HANG_SECONDS = 60

#: The least time one run of the short text must take to count as timed.
#: Lower makes the check cheaper but times smaller texts, where a quadratic
#: part is too small a share to show: at 2.5 ms two seeded quadratic
#: rescans passed.
_FLOOR_SECONDS = 0.005

#: The step between two sizes tried for the short text, and how far below
#: the size a caller gives the first one is.
_STEP = 4
_SPAN = 16

#: A clock in seconds, :func:`time.perf_counter` unless a test fakes it.
Clock = Callable[[], float]


@functools.cache
def clock_step() -> float:
    """The step of :func:`time.perf_counter`: what two readings differ by at
    least (100 ns on Windows, 15.6 ms on a coarse clock)."""
    steps = []
    for _ in range(3):
        started = now = time.perf_counter()
        while now == started:
            now = time.perf_counter()
        steps.append(now - started)
    return min(steps)


def floor_seconds(clock: Clock) -> float:
    """The least time a run counts as: 5 ms, and four steps of the real
    clock when *clock* is it (a fake clock has no step)."""
    if clock is time.perf_counter:
        return max(_FLOOR_SECONDS, 4 * clock_step())
    return _FLOOR_SECONDS


def _timed(run: Callable[[str], object], text: str, clock: Clock) -> float:
    started = clock()
    run(text)
    return clock() - started


def best_time(
    run: Callable[[str], object], text: str, clock: Clock = time.perf_counter
) -> float:
    """The shortest of three runs of *run* on *text*."""
    return min(_timed(run, text, clock) for _ in range(3))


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


def timed_size(
    run: Callable[[str], object],
    make: Callable[[int], str],
    short: int,
    clock: Clock = time.perf_counter,
    first: int | None = None,
) -> int:
    """The first size, from *first* (default a sixteenth of *short*) up by
    four times, at which the best of three runs of *run* on ``make(size)``
    takes :func:`floor_seconds` or longer; *short* when none under it does.
    One run first, untimed: a cost paid once (an import, a cache filled)
    would size the text too small."""
    floor = floor_seconds(clock)
    size = max(1, short // _SPAN if first is None else first)
    run(make(size))
    while size < short:
        if best_time(run, make(size), clock) >= floor:
            return size
        size *= _STEP
    return short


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


class Timing(NamedTuple):
    """What :func:`linear_ratio` measured: the *ratio*, the short *size*, and
    whether the search reached *short* with no run as long as the floor and
    the short run stayed under it on every try (*floored*):
    the ratio is then the long run's time over the floor, so the check is
    only that the long run takes under the floor times the bound."""

    ratio: float
    size: int
    floored: bool


def linear_ratio(
    run: Callable[[str], object],
    make: Callable[[int], str],
    short: int,
    clock: Clock,
    started: float,
    first: int | None = None,
) -> Timing:
    """The settled ratio of *run*'s best time on ``make(16 * size)`` to its
    best time on ``make(size)`` (at least the floor), *size* from
    :func:`timed_size`, within the budget from *started*."""
    check_budget(clock, started)
    size = timed_size(run, make, short, clock, first)
    floor = floor_seconds(clock)
    smalls: list[float] = []

    def measure() -> float:
        smalls.append(best_time(run, make(size), clock))
        return best_time(run, make(FACTOR * size), clock) / max(smalls[-1], floor)

    ratio = settled_ratio(measure, clock=clock, started=started)
    # Sized at *short* without reaching the floor in the search: untimed.
    floored = size == short and all(small < floor for small in smalls)
    return Timing(ratio, size, floored)


def assert_linear_time(
    run: Callable[[str], object],
    make: Callable[[int], str],
    short: int = 100_000,
    clock: Clock = time.perf_counter,
    first: int | None = None,
    *,
    floor_ok: bool = False,
) -> None:
    """Fail unless :func:`linear_ratio` of *run* is under :data:`RATIO_BOUND`.
    A try (the best of three runs at each size) is repeated only for a ratio
    between the bound and :data:`CLEAR_RATIO`; no try starts once
    :data:`HANG_SECONDS` are spent, and a measurement still running then
    fails when it ends ("too slow to measure"). So a call failing costs at
    most the budget and one try.

    A short run still under the floor at *short* fails too ("too fast to
    time"): give a larger *short*, or, for a call that ends without scanning
    its text, *floor_ok* to accept knowingly that the check is then only the
    absolute one (the long run under the floor times the bound)."""
    started = clock()
    timing = linear_ratio(run, make, short, clock, started, first)
    assert timing.ratio < RATIO_BOUND, f"ratio {timing.ratio:.1f}"
    assert floor_ok or not timing.floored, (
        f"too fast to time: under {floor_seconds(clock) * 1000:.1f} ms at "
        f"{timing.size} characters; give a larger short size"
    )
    check_budget(clock, started)


def assert_ends_in_budget(
    call: Callable[[], object], clock: Clock = time.perf_counter
) -> None:
    """Fail unless *call* ends within :data:`HANG_SECONDS`: a guard against
    a hang on one large input, where a scan once took minutes; how its time
    grows is :func:`assert_linear_time`'s check."""
    started = clock()
    call()
    check_budget(clock, started)
