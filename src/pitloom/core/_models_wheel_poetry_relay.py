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
setuptools), :mod:`pitloom.core._stderr_relay` (the shared capture).
"""

from __future__ import annotations

import logging
from contextlib import AbstractContextManager

from pitloom.core._stderr_relay import (
    STDERR_KEEP,
    relay_captured_stderr,
    relayed_stderr,
)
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
    kept, one ``DEBUG`` line saying how many
    (:func:`pitloom.core._stderr_relay.relay_captured_stderr`)."""
    relay_captured_stderr(
        text,
        dropped,
        _say_stderr,
        lambda count: log.debug("poetry-core: %d more characters not kept", count),
    )


def relay_poetry_core_output() -> AbstractContextManager[None]:
    """Capture this thread's ``sys.stderr`` writes in the block, then relay
    them once the capture is left, also when the block raises."""
    return relayed_stderr(STDERR_KEEP, relay_stderr_text)
