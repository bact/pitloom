# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The part of a stderr relay that every relay of a project-config reader
shares: capture this thread's ``sys.stderr`` writes in a block, then hand
the masked, non-blank lines to the relay's own writer. What the project's own
code writes in a process of its own is passed on as it comes instead, whole
(:func:`pass_on`).

What a line is logged as (its level, its prefix, a project directory named
in a ``DEBUG`` note) stays with the relay: it passes a *say* function for
a line and an *on_dropped* function for the count of characters not kept.

See also: :mod:`pitloom.core._models_wheel_setuptools_relay`,
:mod:`pitloom.core._models_wheel_poetry_relay` and
:mod:`pitloom.core.own_process` (the callers).
"""

from __future__ import annotations

import codecs
import io
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from locale import getpreferredencoding
from typing import IO, Final, TextIO

from pitloom.core._bounded_read import blocks
from pitloom.core.internal_error import reraise_internal
from pitloom.log_masking import masked_lines

#: Characters of a tool's stderr kept for relaying; the rest is counted.
STDERR_KEEP = 64 * 1024

#: What a line ends with in a program's output here.
_LINE_END: Final = os.linesep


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


def pass_on(stream: IO[bytes], to: TextIO | None) -> None:
    """Write what *stream*, the standard error of a Python process with this
    one's locale, holds to *to* as it comes, to its end: none of it is kept.
    It is read to its end too when *to* is ``None`` or refuses a write, as the
    process would else wait for a reader."""
    decoder = io.IncrementalNewlineDecoder(
        codecs.getincrementaldecoder(getpreferredencoding(False))("backslashreplace"),
        translate=False,  # a "\r" alone redraws a line
    )

    def write(block: bytes, *, final: bool = False) -> None:
        nonlocal to
        text = decoder.decode(block, final)
        if to is None or not text:
            return
        try:
            to.write(text if _LINE_END == "\n" else text.replace(_LINE_END, "\n"))
            to.flush()
        except (OSError, ValueError) as exc:  # closed, or a reader that is gone
            reraise_internal(exc)
            to = None

    for block in blocks(stream):
        write(block)
    write(b"", final=True)
