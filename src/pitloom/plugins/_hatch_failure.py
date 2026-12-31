# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a failed run of the Hatchling hook leaves Pitloom.

The build tool prints the traceback of what the hook raises, outside
Pitloom's log and its masker: the exception's text, its notes and every
exception it is chained to. So one leaves with a text the ``ERROR:`` line
could show, and with no chain.

See also: :mod:`pitloom.plugins.hatch` (the build hook that calls it).
"""

from __future__ import annotations

import traceback
from typing import Final

from pitloom.core.internal_error import InternalError
from pitloom.log_masking import masked_text
from pitloom.logging_config import CODE_ATTR, escape_controls
from pitloom.messages import code_of

__all__ = ["shown_failure"]

#: The classes a failure whose text is not shown as it is leaves as, the
#: first that it is one of, so that a caller who catches the class still does.
_CLASSES: Final[tuple[type[Exception], ...]] = (
    InternalError,
    FileNotFoundError,
    PermissionError,
    OSError,
    ImportError,
    ValueError,
)


def _is_plain(exc: Exception) -> bool:
    """Whether a traceback ends with *exc* on one line that the masker and
    the escape leave as it is: no note, no quoted source line, no member of a
    group."""
    if hasattr(exc, "exceptions"):  # a group: its members are printed too
        return False
    said = "".join(traceback.format_exception_only(type(exc), exc))[:-1]
    return escape_controls(masked_text(said)) == said


def shown_failure(exc: Exception) -> Exception:
    """What the hook raises for *exc*, ``from None``: *exc* itself when its
    text is plain (:func:`_is_plain`), else a new exception of the first of
    :data:`_CLASSES` it is one of (a :class:`RuntimeError` for none), with
    its text masked and escaped on one line and its code."""
    if _is_plain(exc):
        return exc
    text = escape_controls(masked_text(str(exc) or type(exc).__name__))
    cls = next((c for c in _CLASSES if isinstance(exc, c)), RuntimeError)
    shown = cls(text)
    if (code := code_of(exc)) is not None:
        setattr(shown, CODE_ATTR, code)
    return shown
