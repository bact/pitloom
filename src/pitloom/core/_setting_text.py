# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How the run record writes a size and a time: an exact number with its
unit, in one form.

See also: :mod:`pitloom.core.run_settings` (which re-exports these names)
and :mod:`pitloom.core.output_settings`, whose values they write.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Final

from pitloom.core.internal_error import InternalError

__all__ = ["SECONDS_PATTERN", "SIZE_PATTERN", "seconds_text", "size_text"]

#: The one form of a time in the run record (:func:`seconds_text`): a
#: decimal with no exponent, no sign, no leading zero, no trailing zero
#: after the point, then `` s``.
SECONDS_PATTERN: Final = r"(0|[1-9][0-9]{0,19})(\.[0-9]{0,19}[1-9])? s"
#: The one form of a size in the run record (:func:`size_text`). Of any
#: length: the options' own bound (:data:`pitloom.messages.config.SIZE_MAXIMUM`)
#: is not the record's, and a merge takes what a run wrote.
SIZE_PATTERN: Final = r"[0-9]+ B"


def seconds_text(seconds: float) -> str:
    """*seconds* as the run record writes a time: the shortest decimal that
    is the float (no exponent, nothing rounded), its trailing zeros and a
    bare point dropped, then `` s`` (``30.0`` is ``30 s``, ``1e-05`` is
    ``0.00001 s``).

    Raises:
        pitloom.core.internal_error.InternalError: *seconds* is negative
            or not finite: no time limit is.
    """
    value = Decimal(repr(float(seconds)))
    if not value.is_finite() or value.is_signed():
        raise InternalError(f"no time limit is {seconds!r} seconds")
    return f"{format(value.normalize(), 'f')} s"


def size_text(size: int) -> str:
    """*size*, in bytes, as the run record writes it: exact, then `` B``."""
    return f"{size} B"
