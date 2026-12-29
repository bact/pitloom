# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Many calls to one host, bounded in time however the host behaves.

:func:`bounded_calls` makes one call for each key, a few at once. A call has a
total limit, its name lookup and every address tried included, which no socket
timeout gives. When several calls in a row, or many in all, get no answer, no
other is started.

Each call runs in a daemon thread of its own, not in a
:class:`concurrent.futures.ThreadPoolExecutor`, whose threads the interpreter
waits for at its exit: one past its limit is left behind, its outcome unread.

See also: :mod:`pitloom.assemble.spdx3.deps_pypi` and
:mod:`pitloom.extract.remote.authors_file` (two callers).
"""

from __future__ import annotations

import queue
import threading
import time
from collections import deque
from collections.abc import Callable, Hashable, Sequence
from dataclasses import dataclass, field
from typing import Generic, NamedTuple, NoReturn, TypeVar

__all__ = ["CallLimits", "Calls", "NoAnswerError", "Silence", "bounded_calls"]

K = TypeVar("K", bound=Hashable)
R = TypeVar("R")


class NoAnswerError(Exception):
    """The host gave a call no answer."""


class CallLimits(NamedTuple):
    """The bounds of :func:`bounded_calls`: how many calls run *at_once*, the
    *seconds* one may take in all, and the calls without an answer to stop
    after: *stop_after* in a row, or *stop_after_all* whatever comes between,
    which bounds a host that answers now and then."""

    at_once: int
    seconds: float
    stop_after: int
    stop_after_all: int


@dataclass
class Silence:
    """The calls to a host that got no answer: so many *in_a_row*, up to the
    last, and *in_all*. Several :func:`bounded_calls` may share one."""

    in_a_row: int = 0
    in_all: int = 0
    #: The limit after which no other call was started; 0 for none reached.
    stopped_after: int = 0

    def one_more(self, limits: CallLimits) -> None:
        """Count a call without an answer; stop at one of *limits*."""
        self.in_a_row += 1
        self.in_all += 1
        if self.stopped_after:
            return
        if self.in_a_row >= limits.stop_after:
            self.stopped_after = limits.stop_after
        elif self.in_all >= limits.stop_after_all:
            self.stopped_after = limits.stop_after_all


@dataclass
class Calls(Generic[K, R]):
    """What came of the calls of :func:`bounded_calls`."""

    #: What each call that returned gave.
    answers: dict[K, R] = field(default_factory=dict)
    #: What each call that failed raised, :class:`NoAnswerError` left out.
    errors: dict[K, BaseException] = field(default_factory=dict)


def bounded_calls(
    keys: Sequence[K],
    call: Callable[[K], R],
    limits: CallLimits,
    silence: Silence | None = None,
) -> Calls[K, R]:
    """Make *call* for each of *keys* (each once), in their order, within
    *limits*, *silence* the calls without an answer made before.

    A call that raises :class:`NoAnswerError`, or is not done in its seconds,
    got no answer. Any other end, an error too, is an answer and starts the
    count of calls in a row again; the row is in the order calls end. Once
    stopped, the calls that run are still waited for, each to its limit. A
    key in neither :attr:`Calls.answers` nor :attr:`Calls.errors` got no
    answer or was not asked for.
    """
    found: Calls[K, R] = Calls()
    ended: queue.SimpleQueue[tuple[K, Callable[[], R]]] = queue.SimpleQueue()
    waiting = deque(keys)
    #: The calls that run, and when each is past its limit; the oldest first.
    until: dict[K, float] = {}
    silence = Silence() if silence is None else silence

    def run(key: K) -> None:
        ended.put((key, _outcome(call, key)))

    while until or (waiting and not silence.stopped_after):
        while waiting and not silence.stopped_after and len(until) < limits.at_once:
            key = waiting.popleft()
            until[key] = time.monotonic() + limits.seconds
            threading.Thread(target=run, args=(key,), daemon=True).start()
        oldest = next(iter(until))
        try:
            left = max(until[oldest] - time.monotonic(), 0.0)
            key, outcome = ended.get(timeout=left)
        except queue.Empty:
            key, outcome = oldest, _no_answer
        if until.pop(key, None) is None:
            continue  # past its limit already
        try:
            found.answers[key] = outcome()
        except NoAnswerError:
            silence.one_more(limits)
            continue
        # A thread's error is the caller's to raise.
        # pylint: disable-next=broad-exception-caught
        except BaseException as exc:
            found.errors[key] = exc
        silence.in_a_row = 0
    return found


def _outcome(call: Callable[[K], R], key: K) -> Callable[[], R]:
    """What gives, or raises, again what *call* of *key* does."""
    try:
        answer = call(key)
    # pylint: disable-next=broad-exception-caught
    except BaseException as exc:
        error = exc

        def fail() -> R:
            raise error

        return fail
    return lambda: answer


def _no_answer() -> NoReturn:
    raise NoAnswerError
