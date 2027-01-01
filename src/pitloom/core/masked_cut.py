# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The start of a value too long to keep whole, no credential cut in two.

Every place that keeps only the start of a value read from a source, for the
SBOM or for a message whose writer masks later, cuts it here: the masker, and
the check of the SBOM, read the cut value only, and a credential cut in two no
longer reads as one. One that stands whole before the cut, or still reads as
one, is kept as written, for the check to treat as in any other value.

See also: :func:`pitloom.logging_config.cut_text`,
:func:`pitloom.logging_config.one_line` and
:func:`pitloom.messages._field_writers.cut_name` (a message's own cuts, which
mask first too).
"""

from __future__ import annotations

import os
from typing import Final

from pitloom.log_masking import masked_text

__all__ = ["MASKED_AHEAD", "masked_start", "masked_window"]

#: Characters past the cut the masker reads, to find the end of a credential
#: that starts before it: more than a server takes in a request's headers. It
#: bounds the time spent on a value of megabytes.
MASKED_AHEAD: Final = 16 * 1024

#: What stands for a credential the cut would split.
_MASK: Final = "***"


def masked_window(text: str, keep: int) -> tuple[str, str]:
    """*text* in two parts: its first *keep* characters and
    :data:`MASKED_AHEAD` more, the credentials in them masked
    (:func:`~pitloom.log_masking.masked_text`), and the rest as written."""
    end = keep + MASKED_AHEAD
    return masked_text(text[:end]), text[end:]


def masked_start(text: str, keep: int) -> str:
    """The first *keep* characters of *text*, as written; where they would
    end inside a credential that then no longer reads as one, they end before
    it, with ``***`` in its place (what stands before it is then masked too in
    the rare text the masker reads in another way with the credential whole)."""
    start = text[:keep]
    if len(text) <= keep:
        return start
    window = text[: keep + MASKED_AHEAD]
    whole = masked_text(window)
    if whole == window:
        return start
    shown = masked_text(start)
    same = os.path.commonprefix([whole, shown])
    # What stands before the split credential, as written; all of *start*
    # when there is none, and the mask is past *keep*.
    before = start[: len(start) - (len(shown) - len(same))]
    if masked_text(before) != same:
        before = same
    return f"{before}{_MASK}"[:keep]
