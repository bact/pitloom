# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A line another program wrote for a terminal, as plain text.

No Pitloom imports.

See also: :mod:`pitloom.core.untrusted_text` (display controls in what an
SBOM holds) and :func:`pitloom.logging_config.one_line` (the log writer).
"""

from __future__ import annotations

import re

__all__ = ["terminal_text"]

# String sequences (OSC hyperlinks/titles, DCS, SOS, PM, APC) up to their
# BEL/ST terminator or the end of the line, CSI sequences (colours, cursor
# moves), then any other C0/C1 control. 7-bit and 8-bit introducers both.
_ANSI_STRING_RE = re.compile(
    r"(?:\x1b[\]PX^_]|[\x90\x98\x9d\x9e\x9f])[^\x07\x1b\x9c]*(?:\x07|\x1b\\|\x9c)?"
)
_ANSI_CSI_RE = re.compile(r"(?:\x1b\[|\x9b)[0-?]*[ -/]*[@-~]")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def terminal_text(line: str) -> str:
    """*line*, one line another program wrote for a terminal, without its
    ANSI sequences (colours, cursor moves, ``ESC[2K``, OSC titles), each
    other control character a space (a word boundary a credential masker
    needs, ``abc<BEL>ghp_...``, stays), stripped. Display controls and the
    masking of credentials are the log writer's
    (:func:`pitloom.logging_config.one_line`)."""
    line = _ANSI_CSI_RE.sub("", _ANSI_STRING_RE.sub("", line))
    return _CONTROL_CHARS_RE.sub(" ", line).strip()
