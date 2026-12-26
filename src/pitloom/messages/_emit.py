# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Saying a catalogued message: as a log record (:func:`emit`) or as an
exception (:class:`CodedValueError`, :class:`CodedImportError`,
:class:`CodedFileNotFoundError`, :class:`CodedRuntimeError`,
:class:`CodedTypeError`). Either way
the catalogue writes the text from the message's line and the caller's
values, and the code travels with it: on the record and on an exception
of any class, as its :data:`~pitloom.logging_config.CODE_ATTR` attribute
(:func:`code_of` reads it).

See also: :mod:`pitloom.messages` (the catalogue) and
:mod:`pitloom.logging_config` (which prints the code).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any, TypeVar, cast

from pitloom.core.internal_error import InternalError
from pitloom.logging_config import CODE_ATTR, escape_controls, log_once
from pitloom.messages._catalogue import MESSAGES
from pitloom.messages._frames import Frame
from pitloom.messages._lines import says
from pitloom.messages._surface import Twins
from pitloom.messages._templates import written
from pitloom.messages._types import Line, Message


# One keyword per optional part of the record; the values are the line's.
# pylint: disable-next=too-many-arguments
def emit(
    log: logging.Logger,
    message: Message,
    level: int,
    *,
    line: Line | Twins[Line] | None = None,
    once: str | None = None,
    extra: Mapping[str, object] | None = None,
    frame: Frame | None = None,
    frame_values: Mapping[str, object] | None = None,
    **values: object,
) -> None:
    """Log *message* at *level* on *log*, its code on the record: its line
    at that level that names *values* (*line*, when several do; a
    :class:`~pitloom.messages._surface.Twins` says the wording of the
    surface that runs), each value
    written by its field. *once*: through
    :func:`~pitloom.logging_config.log_once` with that key (``DEBUG``, and
    no printed code, after the first time). *extra*: more attributes for
    the record; the code is the message's own, whatever *extra* holds.
    *frame*: a frame put before the line, rendered from *frame_values*
    (``Git source: ``), which must allow the message's code at *level*.

    Raises:
        ValueError: No line of *message* at *level* names *values* (or
            *line* is not one), or a value does not have its field's shape.
        pitloom.core.internal_error.InternalError: *frame* does not allow
            the message's code at *level*, or *frame_values* is given
            without a *frame*.
    """
    name = logging.getLevelName(level)
    shape = message.line_for(name, values, line)
    texts = written(shape.template, values)
    args: tuple[object, ...] = (texts,) if texts else ()
    head = _framed(message, name, frame, frame_values, bool(args))
    attrs = {**(extra or {}), CODE_ATTR: message.code}
    if once is None:
        log.log(level, head + shape.template, *args, extra=attrs)
    else:
        log_once(log, level, once, head + shape.template, *args, extra=attrs)


def _framed(
    message: Message,
    level: str,
    frame: Frame | None,
    values: Mapping[str, object] | None,
    formatted: bool,
) -> str:
    """The text *frame* puts before a line of *message* at *level*, as a
    literal of a log template: each ``%`` doubled when the record is
    *formatted* (logging leaves a record with no arguments as it is).

    Raises:
        pitloom.core.internal_error.InternalError: *frame* does not allow
            *message*'s code at *level*, or *values* comes with no frame.
    """
    if frame is None:
        if values is not None:
            raise InternalError(f"{message.code}: frame values with no frame")
        return ""
    if not frame.allows(message.code, level):
        raise InternalError(
            f"{message.code}: the frame {frame.template!r} does not allow it at {level}"
        )
    head = frame.render(values or {})
    return head.replace("%", "%%") if formatted else head


def relay_extra(code: object, level: str, text: str) -> dict[str, object] | None:
    """The ``extra`` of a log call that says another record's message again
    at *level* (``"WARNING"``) with new *text* (a prefix added, a path
    replaced): the record's *code* only when *text* is still one of that
    message's lines (a frame before it allowed), else ``None``, so a relayed
    line never carries a code it would not be trusted with."""
    message = MESSAGES.get(code) if isinstance(code, str) else None
    if message is None or not says(message, level, escape_controls(text)):
        return None
    return {CODE_ATTR: message.code}


def code_of(exc: BaseException) -> str | None:
    """*exc*'s ``pitloom_code`` (:data:`~pitloom.logging_config.CODE_ATTR`,
    on the instance or its class) when it is a catalogued code, else
    ``None``. Any exception class can carry one; another attribute, such as
    the ``code`` of an HTTP error, an exit or a remote-source error
    (``git.too-large``), is never read. *exc*'s cause is not consulted: a
    wrapping exception states its own condition."""
    code = getattr(exc, CODE_ATTR, None)
    return code if isinstance(code, str) and code in MESSAGES else None


def code_extra_of(exc: BaseException) -> dict[str, object] | None:
    """The ``extra`` of a log call that reports *exc*: its catalogued code
    (:func:`code_of`), or ``None`` when it has none."""
    code = code_of(exc)
    return None if code is None else {CODE_ATTR: code}


class _CodedError(Exception):
    """What a coded exception class adds to its built-in base: a text the
    catalogue writes, the message's ``ERROR`` line that names *values*
    (*line*, when several do), and its ``pitloom_code``, which reaches the
    ``ERROR:`` line of every surface that reports it. A copy or a pickle
    keeps both.

    Raises:
        ValueError: (a plain one) No ``ERROR`` line of *message* names
            *values*, or a value does not have its field's shape.
    """

    def __init__(
        self,
        message: Message,
        /,
        *,
        line: Line | Twins[Line] | None = None,
        **values: object,
    ) -> None:
        super().__init__(message.line_for("ERROR", values, line).render(values))
        #: The catalogued code (:data:`~pitloom.logging_config.CODE_ATTR`).
        self.pitloom_code: str = message.code

    def __reduce__(
        self,
    ) -> tuple[
        Callable[[type[_CodedError], str, str], _CodedError],
        tuple[type[_CodedError], str, str],
    ]:
        return (_restored, (type(self), str(self), self.pitloom_code))


_C = TypeVar("_C", bound=_CodedError)


def _restored(cls: type[_C], text: str, code: str) -> _C:
    """A copied or unpickled coded error: its text as written then, not
    written again, through its built-in base."""
    exc: _CodedError = cls.__new__(cls)
    super(_CodedError, exc).__init__(text)
    exc.pitloom_code = code
    return cast(_C, exc)


def recoded(cls: type[_C], exc: BaseException) -> _C:
    """*exc*, a coded exception of any class, as one of the coded class
    *cls* with its text and code: ``raise recoded(CodedValueError, exc)
    from None`` keeps a library's documented exception class
    (:class:`ValueError`) for a coded error raised as another
    (``input-not-found``'s :class:`FileNotFoundError`).

    Raises:
        pitloom.core.internal_error.InternalError: *exc* carries no
            catalogued code.
    """
    code = code_of(exc)
    if code is None:
        raise InternalError(f"{type(exc).__name__} carries no code to keep")
    return _restored(cls, str(exc), code)


class CodedValueError(_CodedError, ValueError):
    """A :class:`ValueError` that says a catalogued *message*
    (``CodedValueError(LFS_POINTER_MALFORMED, path=...)``; with
    ``line=`` when several ``ERROR`` lines name the same values).

    Raises:
        ValueError: (a plain one) No ``ERROR`` line of *message* names
            *values*, or a value does not have its field's shape.
    """


class CodedFileNotFoundError(_CodedError, FileNotFoundError):
    """A :class:`FileNotFoundError` that says a catalogued *message*: a
    path named for Pitloom to read does not exist (``input-not-found``).
    Its ``errno`` and ``filename`` are ``None``: the text names the path.

    Raises:
        ValueError: (a plain one) No ``ERROR`` line of *message* names
            *values*, or a value does not have its field's shape.
    """


class CodedImportError(_CodedError, ImportError):
    """An :class:`ImportError` that says a catalogued *message*: a library
    Pitloom needs for a step is not installed (``library-missing``).

    Raises:
        ValueError: (a plain one) No ``ERROR`` line of *message* names
            *values*, or a value does not have its field's shape.
    """


class CodedOSError(_CodedError, OSError):
    """An :class:`OSError` that says a catalogued *message*: a file the
    system would not let Pitloom write (``file-unwritable``) or read
    (``file-unreadable``, where an ``OSError`` was documented). Its
    ``errno``, ``strerror`` and ``filename`` are those of the refused read
    (:func:`system_error`), else ``None``; the text is the message's.

    Raises:
        ValueError: (a plain one) No ``ERROR`` line of *message* names
            *values*, or a value does not have its field's shape.
    """

    def __str__(self) -> str:
        return str(self.args[0])

    def __reduce__(self) -> tuple[Any, ...]:
        system = {name: getattr(self, name) for name in _SYSTEM_VALUES}
        return (*super().__reduce__(), system)


class CodedPermissionError(CodedOSError, PermissionError):
    """A :class:`CodedOSError` for a read the system refused with a
    :class:`PermissionError`: still one, so a caller that catches it does."""


#: What an :class:`OSError` says of the system's answer.
_SYSTEM_VALUES = ("errno", "strerror", "filename")


def system_error(coded: BaseException, exc: OSError) -> CodedOSError:
    """The coded *coded* as the error of the class of *exc*, what the system
    raised, with its ``errno``, ``strerror`` and ``filename``."""
    refused = isinstance(exc, PermissionError)
    error = recoded(CodedPermissionError if refused else CodedOSError, coded)
    for name in _SYSTEM_VALUES:
        setattr(error, name, getattr(exc, name))
    return error


class CodedRuntimeError(_CodedError, RuntimeError):
    """A :class:`RuntimeError` that says a catalogued *message*: a program
    Pitloom runs failed, or printed what it cannot read
    (``environment-unreadable``).

    Raises:
        ValueError: (a plain one) No ``ERROR`` line of *message* names
            *values*, or a value does not have its field's shape.
    """


class CodedTypeError(_CodedError, TypeError):
    """A :class:`TypeError` that says a catalogued *message*: a library
    caller gave a value of the wrong type (``option-invalid``, a loom SDK
    argument). A wrong type inside Pitloom stays a plain one.

    Raises:
        ValueError: (a plain one) No ``ERROR`` line of *message* names
            *values*, or a value does not have its field's shape.
    """
