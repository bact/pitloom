# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Measure that a call's time grows linearly with its text's length: the
ratio of the time on a text sixteen times as long, not a wall-clock bound,
so a slow or loaded runner, or coverage tracing, cancels out.

The long text is 64 times the short one (16 times where 64 would pass the
memory cap, or where a run at 64 times would not end inside the budget even
if linear), and the bound scales with the factor used: 16 catches less (an
exponent over about 1.58 fails, against 1.39 at 64). A time is the best of
up to three runs, at every size: one run slowed by the machine is not a
slow call. At 16 a planted quadratic rescan whose quadratic part was a
quarter of the time at the short size (the claim parser's ``backslashes``
case, measured: 1.3 ms of 6.1 ms at 100k characters) gave ratios of 63-69
against a bound of 64 and slipped one run in three; at 64 such a part gives
about 900.

The shorter text is sized by the clock: from a sixteenth of the size a
caller gives (or the first size it names), four times larger each step,
until the best of three runs takes long enough to time (5 ms and four steps
of the clock), so a run too fast to time does not make the ratio noise. The
size grows past the caller's while the long text stays within
:data:`MAX_LONG_BYTES`; only a call still under the floor there (a scan in
C over a text it barely reads) is checked by the absolute bound alone: its
long run must take under the floor times :data:`RATIO_BOUND`. That fall-back
is decided by measurement on the machine that runs the test, never by a
list of cases.

See also: tests/core/url_masking/test_url_masking_linear_time.py,
tests/core/url_masking/test_url_masking_hits.py,
tests/core/url_masking/test_url_masking_modes.py,
tests/core/url_masking/test_url_masking_query.py,
tests/core/url_masking/test_url_masking_checkout.py, tests/test_log_text.py,
tests/export/test_spdx3_credentials_linear_time.py,
tests/core/test_model_originators.py and
tests/extract/scanner/test_usage_ast_edges.py, which use it;
tests/test_linear_time.py (its own tests).
"""

from __future__ import annotations

import functools
import gc
import sys
import time
from collections.abc import Callable
from typing import NamedTuple

#: How many times longer the long text is than the short one; the smaller
#: factor only where the long text would pass :data:`MAX_LONG_BYTES`, or a
#: run on it would pass the budget (:meth:`Guard.admits`).
FACTOR = 64
MIN_FACTOR = 16

#: The ratio a linear call stays under, as a multiple of the factor used,
#: set from measurement (2026-12-10, macOS, every user of this module): the
#: highest a linear call gave was 3.09 times the factor (three runs, four
#: busy cores, the floor at a quarter and at four times); the lowest a
#: planted quadratic rescan gave was 8.43 times (nine faults in the masker,
#: the credential check and the claim parser, ten runs). 5 leaves a margin
#: of about 1.6 on each side.
MARGIN = 5

#: The bound at :data:`FACTOR`, and the ratio over which a try is not
#: repeated (a quadratic call: the factor squared).
RATIO_BOUND = MARGIN * FACTOR
CLEAR_RATIO = 2 * RATIO_BOUND

#: How many times a linear prediction a run may take before
#: :class:`Guard` refuses it.
GUARD_MARGIN = 2

#: Seconds a measurement may spend: no try starts after them (a linear
#: call's whole measurement takes about a second); the ratio carries the
#: meaning. Also the bound of :func:`assert_ends_in_budget`.
HANG_SECONDS = 60

#: The least time one run of the short text must take to count as timed.
#: Lower makes the check cheaper but times smaller texts, where a quadratic
#: part is too small a share to show: at 2.5 ms two seeded quadratic
#: rescans passed.
_FLOOR_SECONDS = 0.005

#: The most memory the long text may take (``sys.getsizeof``): the short
#: text grows no further than a sixteenth of it.
MAX_LONG_BYTES = 64 * 1024 * 1024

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
    """The time of one run, with the garbage collector paused, as
    :mod:`timeit` does: how often it runs, and over how large a heap,
    depends on the tests before this one, not on how the call grows."""
    collecting = gc.isenabled()
    gc.disable()
    try:
        started = clock()
        run(text)
        return clock() - started
    finally:
        if collecting:
            gc.enable()


class Guard:
    """The hard stop of a measurement: a run is refused, before it starts,
    when it would pass :data:`HANG_SECONDS` since *started* even if the call
    were linear: predicted from the shortest run at the largest size already
    run no larger than it (a run slowed by the machine must not refuse the
    next), times the size ratio, times :data:`GUARD_MARGIN`. A refused run
    marks a call slower than linear (or a budget spent); a call super-linear
    past the prediction overruns by that one run only."""

    def __init__(self, clock: Clock, started: float) -> None:
        self.clock = clock
        self.started = started
        #: The shortest run's time at each size.
        self.seen: dict[int, float] = {}

    def note(self, size: int, seconds: float) -> None:
        """Keep the time of a run at *size* when it is the shortest there."""
        self.seen[size] = min(seconds, self.seen.get(size, seconds))

    def predicted(self, size: int) -> float:
        """What a run at *size* may take if the call is linear, with the
        margin; 0 with no run seen at a size no larger."""
        below = [known for known in self.seen if known <= size]
        if not below:
            return 0.0
        known = max(below)
        return self.seen[known] * size / max(known, 1) * GUARD_MARGIN

    def admits(self, size: int) -> bool:
        """Whether a run at *size* may start: it would end inside the budget
        even at :meth:`predicted`."""
        return self.clock() - self.started + self.predicted(size) <= HANG_SECONDS

    def timed(self, run: Callable[[str], object], text: str) -> float:
        """The time of one run of *run* on *text*, refused when it may pass
        the budget."""
        size = len(text)
        predicted = self.predicted(size)
        spent = self.clock() - self.started
        if not self.admits(size):
            raise AssertionError(
                f"over budget: likely super-linear: a run at {size} characters "
                f"may take {predicted:.1f} s, {spent:.1f} s of {HANG_SECONDS} s "
                "spent"
            )
        seconds = _timed(run, text, self.clock)
        self.note(size, seconds)
        return seconds


def best_time(
    run: Callable[[str], object],
    text: str,
    clock: Clock = time.perf_counter,
    guard: Guard | None = None,
    enough: float | None = None,
) -> float:
    """The shortest of three runs of *run* on *text*, each through *guard*
    when given; with *enough*, the runs stop at the first shorter than it
    (a check that passes on a time under *enough* passes on any shorter
    one, so a further run could not change it)."""
    best = float("inf")
    for _ in range(3):
        if guard is not None:
            best = min(best, guard.timed(run, text))
        else:
            best = min(best, _timed(run, text, clock))
        if enough is not None and best < enough:
            break
    return best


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


class Sized(NamedTuple):
    """The short *size* :func:`timed_size` chose, and whether a run there
    took the floor (*timed*); untimed only at the size cap."""

    size: int
    timed: bool


def timed_size(
    run: Callable[[str], object],
    make: Callable[[int], str],
    short: int,
    clock: Clock = time.perf_counter,
    first: int | None = None,
    guard: Guard | None = None,
) -> Sized:
    """The first size, from *first* (default a sixteenth of *short*) up by
    four times, at which the best of three runs of *run* on ``make(size)``
    takes :func:`floor_seconds` or longer; else the largest size whose text,
    :data:`MIN_FACTOR` times as long, stays within :data:`MAX_LONG_BYTES`,
    untimed.
    One run first, untimed: a cost paid once (an import, a cache filled)
    would size the text too small. With *guard*, each run goes through
    it and its budget (:func:`check_budget`) is checked at each size."""
    floor = floor_seconds(clock)
    size = max(1, short // _SPAN if first is None else first)
    if guard is None:
        run(make(size))
    else:
        guard.timed(run, make(size))
    while True:
        if guard is not None:
            check_budget(guard.clock, guard.started)
        text = make(size)
        if best_time(run, text, clock, guard) >= floor:
            return Sized(size, True)
        if sys.getsizeof(text) * _STEP * MIN_FACTOR > MAX_LONG_BYTES:
            return Sized(size, False)
        size *= _STEP


def factor_for(text: str) -> int:
    """The factor for a short *text*: :data:`FACTOR` while the long text
    stays within :data:`MAX_LONG_BYTES`, else :data:`MIN_FACTOR`."""
    if sys.getsizeof(text) * FACTOR <= MAX_LONG_BYTES:
        return FACTOR
    return MIN_FACTOR


def settled_ratio(
    measure: Callable[[], float],
    tries: int = 3,
    clock: Clock = time.perf_counter,
    started: float | None = None,
    factor: int = FACTOR,
) -> float:
    """The least of up to *tries* measured ratios, stopping at the first under
    the bound (:data:`MARGIN` times *factor*): a loaded runner slows one
    measurement, and a quadratic call is over the bound on every try. A
    ratio over twice the bound is returned at once, without a further try.
    With *started*, the budget (:func:`check_budget`) is checked before
    each try."""
    bound = MARGIN * factor
    ratio = float("inf")
    for _ in range(tries):
        check_budget(clock, started)
        ratio = min(ratio, measure())
        if ratio < bound or ratio > 2 * bound:
            break
    return ratio


class Timing(NamedTuple):
    """What :func:`linear_ratio` measured: the *ratio*, the short *size*, and
    whether the search reached the size cap with no run as long as the floor
    and the short run stayed under it on every try (*floored*): the ratio is
    then the long run's time over the floor, so the check is only that the
    long run takes under the floor times the bound."""

    ratio: float
    size: int
    floored: bool
    factor: int = FACTOR


def _quick_ratio(
    run: Callable[[str], object],
    make: Callable[[int], str],
    size: int,
    guard: Guard,
) -> float:
    """The ratio at :data:`MIN_FACTOR`: best times, the long one of up to
    three runs as for a ratio, since one run slowed by the machine (a
    collection of the whole heap, a busy runner) is not a quadratic call;
    the runs stop at the first under twice the bound."""
    check_budget(guard.clock, guard.started)
    clock = guard.clock
    small = max(best_time(run, make(size), clock, guard), floor_seconds(clock))
    clear = 2 * MARGIN * MIN_FACTOR * small
    return best_time(run, make(MIN_FACTOR * size), clock, guard, clear) / small


def linear_ratio(
    run: Callable[[str], object],
    make: Callable[[int], str],
    short: int,
    clock: Clock,
    started: float,
    first: int | None = None,
) -> Timing:
    """The settled ratio of *run*'s best time on ``make(factor * size)`` to
    its best time on ``make(size)`` (at least the floor), *size* from
    :func:`timed_size`, the factor from :func:`factor_for`, within the
    budget from *started*, each run refused by a :class:`Guard` when it may
    pass the budget."""
    guard = Guard(clock, started)
    check_budget(clock, started)
    size, timed = timed_size(run, make, short, clock, first, guard)
    floor = floor_seconds(clock)
    factor = factor_for(make(size))
    waiting: list[float] = []
    if factor > MIN_FACTOR:
        # The smaller factor first: a call quadratic there fails now, not
        # after runs sixteen times as long again.
        quick = _quick_ratio(run, make, size, guard)
        if quick > 2 * MARGIN * MIN_FACTOR:
            return Timing(quick, size, False, MIN_FACTOR)
        # Timed before the choice: its runs spend from the same budget.
        waiting.append(best_time(run, make(size), clock, guard))
        if not guard.admits(factor * size):
            # A run at the larger factor would not end inside the budget
            # even if linear (a slow call on a slow machine): measure at
            # the smaller one, as where the memory cap leaves no room.
            factor = MIN_FACTOR
    smalls: list[float] = []

    def measure() -> float:
        smalls.append(
            waiting.pop() if waiting else best_time(run, make(size), clock, guard)
        )
        small = max(smalls[-1], floor)
        long = best_time(
            run, make(factor * size), clock, guard, factor * MARGIN * small
        )
        return long / small

    ratio = settled_ratio(measure, clock=clock, started=started, factor=factor)
    floored = not timed and all(small < floor for small in smalls)
    return Timing(ratio, size, floored, factor)


def assert_linear_time(
    run: Callable[[str], object],
    make: Callable[[int], str],
    short: int = 100_000,
    clock: Clock = time.perf_counter,
    first: int | None = None,
) -> None:
    """Fail unless :func:`linear_ratio` of *run* is under :data:`MARGIN`
    times the factor used.
    A try (the best of three runs at each size) is repeated only for a ratio
    between the bound and :data:`CLEAR_RATIO`; no try starts once
    :data:`HANG_SECONDS` are spent, and no run starts that may pass them
    (:class:`Guard`: "over budget: likely super-linear"). So a call failing
    costs at most the budget. A call under the floor even at the size
    cap is held to the absolute bound alone (the module says why)."""
    started = clock()
    timing = linear_ratio(run, make, short, clock, started, first)
    bound = MARGIN * timing.factor
    if timing.floored:
        seconds = floor_seconds(clock) * bound
        assert timing.ratio < bound, (
            f"under the floor at {timing.size} characters, and the run at "
            f"{timing.factor} times that took over {seconds:.2f} s"
        )
    assert timing.ratio < bound, (
        f"ratio {timing.ratio:.1f} at {timing.factor} times {timing.size} "
        f"characters (bound {bound})"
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
