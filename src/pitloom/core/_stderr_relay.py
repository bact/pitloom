# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The part of a stderr relay that every relay of a project-config reader
shares: capture this thread's ``sys.stderr`` writes in a block, then hand
the masked, non-blank lines to the relay's own writer.

What a line is logged as (its level, its prefix, a project directory named
in a ``DEBUG`` note) stays with the relay: it passes a *say* function for
a line and an *on_dropped* function for the count of characters not kept.

See also: :mod:`pitloom.core._models_wheel_setuptools_relay` and
:mod:`pitloom.core._models_wheel_poetry_relay` (the callers).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager

from pitloom.log_masking import masked_lines

#: Characters of a tool's stderr kept for relaying; the rest is counted.
STDERR_KEEP = 64 * 1024


def relay_captured_stderr(
    text: str,
    dropped: int,
    say: Callable[[str], None],
    on_dropped: Callable[[int], None],
) -> None:
    """Call *say* with each non-blank line of *text*, then, when *dropped*
    characters were not kept, *on_dropped* with the count. *text* is masked
    whole before it is split (:func:`~pitloom.log_masking.masked_lines`), so
    a password holding a line break is not relayed in pieces."""
    for line in masked_lines(text):
        if line.strip():
            say(line)
    if dropped:
        on_dropped(dropped)


@contextmanager
def relayed_stderr(keep: int, relay: Callable[[str, int], None]) -> Iterator[None]:
    """Capture this thread's ``sys.stderr`` writes in the block, then call
    *relay* with the text kept (at most *keep* characters) and the count
    dropped once the capture is left (a ``pitloom`` record logged while it
    is on could itself land in the sink), also when the block raises."""
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.stderr_capture import BoundedStderr, capture_stderr

    sinks: list[BoundedStderr] = []
    try:
        with capture_stderr(keep) as sink:
            sinks.append(sink)
            yield
    finally:
        for sink in sinks:
            relay(sink.text(), sink.dropped)
