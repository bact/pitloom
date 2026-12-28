# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Saying the option families: the code of ``argparse``'s own refusal
(:func:`usage_code`), the one line for an option that has no effect
(:func:`warn_option_no_effect`), and the refusal of a document namespace
(:func:`namespace_invalid`).

See also: :mod:`pitloom.messages._options` (the entries).
"""

from __future__ import annotations

import logging

from pitloom.core.internal_error import InternalError
from pitloom.logging_config import escape_controls
from pitloom.messages._emit import CodedValueError, emit
from pitloom.messages._lines import says
from pitloom.messages._options import (
    BUILD_NO_EFFECT_LINE,
    NAMESPACE_EMPTY_LINE,
    NAMESPACE_INVALID_LINE,
    OPTION_CONFLICT,
    OPTION_INVALID,
    OPTION_MISSING,
    OPTION_NO_EFFECT,
    OPTIONS_NO_EFFECT_INFO_LINE,
    OPTIONS_NO_EFFECT_LINE,
)


def usage_code(text: str) -> str | None:
    """The code of ``argparse``'s refusal *text* (an
    :meth:`argparse.ArgumentParser.error` message): ``option-missing``,
    ``option-conflict`` or ``option-invalid`` when *text*, as the line prints
    it, is one of that entry's lines, else ``None``: a wording a later Python
    changes carries no code it would not be trusted with. The entries' lines
    do not overlap: ``option-invalid``'s ``argument X: ...`` excludes the
    other two's wording."""
    shown = escape_controls(text)
    return next(
        (
            entry.code
            for entry in (OPTION_MISSING, OPTION_CONFLICT, OPTION_INVALID)
            if says(entry, "ERROR", shown)
        ),
        None,
    )


def not_with(option: str) -> str:
    """What an :class:`argparse.ArgumentError` says of an option given with
    *option*, in ``argparse``'s own words for a mutually exclusive group
    (``option-conflict``, by :func:`usage_code`)."""
    return f"not allowed with argument {option}"


# pylint: disable-next=too-many-arguments
def warn_option_no_effect(
    log: logging.Logger,
    *,
    build: bool,
    subject: str,
    option: str,
    when: str,
    level: int = logging.WARNING,
    once: str | None = None,
) -> None:
    """The one line on *log*, ``option-no-effect``, for *option* (as the
    command or the library names it) given for *subject* (the target, its
    credentials already masked by the caller,
    :func:`pitloom.core.no_effect.warn_no_effect`; the ``name`` field escapes
    a control character in it) that has no effect *when*
    (``without --allow-build``; no trailing punctuation). *build*: a build
    flag (``Build: ``), else ``Options: ``. *level*: ``logging.INFO`` for a
    setting the surface never acts on (``Options:`` only). *once*: the
    said-once key (:func:`~pitloom.logging_config.log_once`).

    Raises:
        pitloom.core.internal_error.InternalError: *level* is neither
            ``WARNING`` nor ``INFO``, or ``INFO`` with *build*.
    """
    if level == logging.WARNING:
        line = BUILD_NO_EFFECT_LINE if build else OPTIONS_NO_EFFECT_LINE
    elif level == logging.INFO and not build:
        line = OPTIONS_NO_EFFECT_INFO_LINE
    else:
        raise InternalError(f"no option-no-effect line at level {level} ({build=})")
    emit(
        log,
        OPTION_NO_EFFECT,
        level,
        once=once,
        line=line,
        name=subject,
        option=option,
        when=when,
    )


def namespace_invalid(value: str, problem: str) -> CodedValueError:
    """The ``option-invalid`` error for *value*, which cannot be a document
    namespace for *problem* (one of
    :data:`~pitloom.core.iri.NAMESPACE_PROBLEMS`): the empty line for an
    empty *value*, else the namespace line, the value last with a URL's
    credentials masked.

    Raises:
        pitloom.core.internal_error.InternalError: *problem* is not one
            the line can say.
    """
    if not value:
        return CodedValueError(OPTION_INVALID, line=NAMESPACE_EMPTY_LINE)
    return CodedValueError(
        OPTION_INVALID,
        line=NAMESPACE_INVALID_LINE,
        namespace=value,
        namespace_problem=problem,
    )
