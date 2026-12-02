# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What poetry-core says while it reads a target project's config, relayed
as tagged ``pitloom`` records.

``poetry.core.factory.Factory.create_poetry`` validates ``[tool.poetry]``
and logs each finding (a deprecated ``dev-dependencies`` section) with
``logging.getLogger("poetry.core.factory").warning``. With no handler on that
logger's chain, :data:`logging.lastResort` writes the bare text to
``sys.stderr``, an untagged line. What this thread writes to ``sys.stderr``
is captured, per thread
(:func:`pitloom.extract.stderr_capture.capture_stderr`), and each non-blank
line is logged again at ``WARNING`` after :data:`_PREFIX`
(``poetry-core: ``). It describes the target project's own config, as
``poetry build`` would print it, not a Pitloom deviation; poetry-core's own
words, so no code: the message inventory knows this shape as a ``prefixed``
relay. Not covered: a handler the host put on the root logger (poetry-core's
record then reaches that handler, not ``sys.stderr``), the output of a
subprocess and a write to file descriptor 2.

See also: :mod:`pitloom.core._models_wheel_poetry` (sole caller),
:mod:`pitloom.core._models_wheel_setuptools_relay` (the same shape, for
setuptools).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from pitloom.core._models_wheel_setuptools_relay import STDERR_KEEP
from pitloom.log_masking import masked_lines
from pitloom.logging_config import one_line
from pitloom.messages import RELAY_EXTRA

log = logging.getLogger(__name__)

#: The sub-prefix of every line said for poetry-core.
_PREFIX = "poetry-core: "


def _say_stderr(line: str) -> None:
    """Log *line*, which poetry-core wrote to stderr, at ``WARNING``, as one
    escaped line after :data:`_PREFIX`, the record's kind a relay."""
    # The prefix is a constant, the text a %s argument: the shape the
    # message inventory reads as a prefixed relay.
    # pylint: disable-next=logging-not-lazy
    log.warning(_PREFIX + "%s", one_line(line), extra=RELAY_EXTRA)


def relay_stderr_text(text: str, dropped: int = 0) -> None:
    """Log each non-blank line of *text*, which poetry-core wrote to stderr,
    as one tagged ``WARNING``; then, when *dropped* characters were not
    kept, one ``DEBUG`` line saying how many. *text* is masked whole before
    it is split (:func:`~pitloom.log_masking.masked_lines`)."""
    for line in masked_lines(text):
        if line.strip():
            _say_stderr(line)
    if dropped:
        log.debug("poetry-core: %d more characters not kept", dropped)


@contextmanager
def relay_poetry_core_output() -> Iterator[None]:
    """Capture this thread's ``sys.stderr`` writes in the block, then relay
    them once the capture is left (a ``pitloom`` record logged while it is
    on could itself land in the sink), also when the block raises."""
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.stderr_capture import BoundedStderr, capture_stderr

    sinks: list[BoundedStderr] = []
    try:
        with capture_stderr(STDERR_KEEP) as sink:
            sinks.append(sink)
            yield
    finally:
        for sink in sinks:
            relay_stderr_text(sink.text(), sink.dropped)
