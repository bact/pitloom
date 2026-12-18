# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Relay what a run of the Model Provenance Kit wrote to its standard
error: another program's text, never read for a decision. Relayed after
:data:`STDERR_PREFIX`: a partial first line of a cut tail dropped, its ANSI
sequences taken out, one line each, credentials masked (the whole text
first, so one spread over lines is still known), escaped, cut, at most
:data:`STDERR_LINES` lines.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (its caller).
"""

from __future__ import annotations

import logging
from typing import Final

from pitloom.core.terminal_text import terminal_text
from pitloom.log_masking import masked_lines
from pitloom.logging_config import one_line
from pitloom.messages import RELAY_EXTRA

__all__ = [
    "STDERR_KEEP",
    "STDERR_LINES",
    "STDERR_PREFIX",
    "relay_stderr",
    "whole_lines",
]

log = logging.getLogger(__name__)

#: Bytes of a run's standard error kept, its last ones (the rest is drained
#: and counted).
STDERR_KEEP: Final = 64 * 1024
#: What each relayed line of the kit's standard error starts with.
STDERR_PREFIX = "provenancekit: "
#: Characters of one relayed line, and lines relayed, of a run.
_STDERR_LINE_CHARS = 300
STDERR_LINES: Final = 20


def _relay_stderr_line(line: str, level: int) -> None:
    """Say *line*, one line the kit wrote to its standard error, at *level*
    after :data:`STDERR_PREFIX`, the record's kind a relay."""
    # The prefix is a constant, the text a %s argument: the shape the
    # message inventory reads as a prefixed relay.
    # pylint: disable-next=logging-not-lazy
    log.log(
        level,
        STDERR_PREFIX + "%s",
        one_line(line, _STDERR_LINE_CHARS),
        extra=RELAY_EXTRA,
    )


def whole_lines(raw: bytes, dropped: int) -> bytes:
    """*raw*, the last bytes of a standard error whose first *dropped* bytes
    were not kept, from its first whole line: a line cut at its start (a
    credential its masking would no longer know) is not relayed."""
    if not dropped:
        return raw
    _, newline, rest = raw.partition(b"\n")
    return rest if newline else b""


def relay_stderr(raw: bytes, level: int) -> None:
    """Relay the last :data:`STDERR_LINES` lines of *raw* not blank once
    their terminal sequences are out: those taken out of each line first, so
    a sequence inside a credential (``Bearer abc<ESC>[0mdef``) cannot split
    it from its masking; then masked whole
    (:func:`~pitloom.log_masking.masked_lines`), so a credential spread over
    two lines is masked too."""
    plain = "\n".join(
        terminal_text(line) for line in raw.decode("utf-8", "replace").splitlines()
    )
    shown = [line for line in masked_lines(plain) if line][-STDERR_LINES:]
    for line in shown:
        _relay_stderr_line(line, level)
