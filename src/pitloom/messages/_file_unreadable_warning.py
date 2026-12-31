# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one ``WARNING:`` for a file Pitloom could not read
(:func:`warn_file_unreadable`) and for a directory it could not list
(:func:`warn_dir_unlistable`), and the one error for a file whose read
raises (:func:`file_unreadable_error`), a directory whose listing raises
(:func:`dir_unlistable_error`), a file whose write raises
(:func:`file_unwritable_error`) and the current directory
(:func:`current_dir_error`): the entry chosen by the exception, and never
for one that is absent (but the current directory).

See also: :mod:`pitloom.messages._file_unreadable` (the entries).
"""

from __future__ import annotations

import logging
import os

from pitloom.core.internal_error import InternalError
from pitloom.core.path_confine import OutsideRootError
from pitloom.core.path_probe import is_missing_errno
from pitloom.messages._emit import CodedOSError, CodedValueError, emit, system_error
from pitloom.messages._field_tables import CWD_USE
from pitloom.messages._file_unreadable import (
    DIR_ERROR_LINE,
    DIR_READ_ERROR_LINE,
    DIR_UNLISTABLE,
    FILE_ERROR_LINE,
    FILE_UNREADABLE,
    FILE_UNREADABLE_NOT_DECLARED_ENCODING,
    FILE_UNREADABLE_NOT_UTF8,
    FILE_UNREADABLE_OUTSIDE,
    HEADER_ERROR_LINE,
    NOT_UTF8_ERROR_LINE,
    PAYLOAD_DIR_LINE,
    PAYLOAD_LINE,
    SBOM_ENCODING_LINE,
    SBOM_NOT_UTF8_LINE,
)
from pitloom.messages._file_unreadable_licence import (
    LICENSE_LINE,
    OUTSIDE_LICENSE_LINE,
)
from pitloom.messages._file_unwritable import FILE_UNWRITABLE, WRITE_ERROR_LINE
from pitloom.messages._types import Message


def system_failure(exc: BaseException) -> BaseException:
    """*exc* as a ``failure`` value says it: an :class:`OSError` the system
    raised with no description of its own (``FileNotFoundError('gone
    /abs/x.whl')``, whose text quotes a path) stands as a bare one of its
    class, said by the class name; any other exception as it is."""
    if not isinstance(exc, OSError) or exc.strerror:
        return exc
    try:
        return type(exc)()
    except TypeError:
        return OSError()


def sbom_not_utf8_error(
    file: str | os.PathLike[str], *, encoding: str | None, again: str
) -> CodedValueError:
    """The error to raise for the SBOM *file* (as the line names it), not in
    UTF-8 (``file-unreadable/not-utf8``) but in *encoding*
    (:func:`pitloom.core.json_encoding.proven_encoding`; ``None``: not
    known). *again*: what the user does once it is saved as UTF-8, one of
    :data:`~pitloom.messages._field_tables.SBOM_AGAIN`."""
    if encoding is None:
        return CodedValueError(
            FILE_UNREADABLE_NOT_UTF8, line=SBOM_NOT_UTF8_LINE, file=file, again=again
        )
    return CodedValueError(
        FILE_UNREADABLE_NOT_UTF8,
        line=SBOM_ENCODING_LINE,
        file=file,
        text_encoding=encoding,
        again=again,
    )


def sbom_not_utf8_text(*, encoding: str | None, again: str) -> str:
    """What :func:`sbom_not_utf8_error` says, without the file: the failure
    of a line of its own that names it."""
    line = SBOM_NOT_UTF8_LINE if encoding is None else SBOM_ENCODING_LINE
    values = {"file": "", "text_encoding": encoding, "again": again}
    return (line.template % values).removeprefix("FILE=: ")


def file_unwritable_error(
    exc: OSError, *, file: str | os.PathLike[str], use: str
) -> CodedOSError:
    """The error to raise for the file *file* (as the line names it) that
    *exc* stopped Pitloom writing for *use* (one of
    :data:`~pitloom.messages._field_tables.READ_USES`), ``file-unwritable``:
    what *exc* reports, never its text. The caller raises it ``from exc``."""
    return CodedOSError(
        FILE_UNWRITABLE,
        line=WRITE_ERROR_LINE,
        file=file,
        use=use,
        failure=system_failure(exc),
    )


def _refuse_absent(exc: BaseException) -> None:
    """Raise when *exc* says the path is absent
    (:func:`~pitloom.core.path_probe.is_missing_errno`): absent data is
    quiet, so it never carries an unreadable code. The caller asks first.

    Raises:
        pitloom.core.internal_error.InternalError: It does.
    """
    if isinstance(exc, OSError) and is_missing_errno(exc):
        raise InternalError(f"an absent path is not unreadable (errno {exc.errno})")


def _entry(exc: BaseException, *, by_cookie: bool = False) -> Message:
    """The entry *exc* says: a path out of the project, a text not UTF-8
    (*by_cookie*: or not of the other encoding its coding cookie names),
    else the file's own failure."""
    if isinstance(exc, OutsideRootError):
        return FILE_UNREADABLE_OUTSIDE
    if isinstance(exc, UnicodeDecodeError):
        if by_cookie and exc.encoding != "utf-8":
            return FILE_UNREADABLE_NOT_DECLARED_ENCODING
        return FILE_UNREADABLE_NOT_UTF8
    return FILE_UNREADABLE


# pylint: disable-next=too-many-arguments
def warn_file_unreadable(
    log: logging.Logger,
    exc: BaseException,
    *,
    file: str | os.PathLike[str],
    use: str | None = None,
    field: str | None = None,
    model_format: str | None = None,
    once: str | None = None,
    by_cookie: bool = False,
    licence_open: bool = False,
) -> None:
    """The one ``WARNING:`` on *log* for the file *file* (as the line names
    it) that *exc* stopped Pitloom reading, for exactly one of: *use* (one
    of :data:`~pitloom.messages._field_tables.READ_USES`), *field* (the project
    setting that lists the file) or *model_format* (the header read to
    confirm a model of that format).

    The entry is *exc*'s: :class:`~pitloom.core.path_confine.OutsideRootError`
    is ``file-unreadable/outside-project``, :class:`UnicodeDecodeError`
    ``file-unreadable/not-utf8``, anything else ``file-unreadable``; the line
    says what *exc* reports (an :class:`OSError`'s ``strerror``), never its
    text, which quotes the path. *by_cookie*: the file is a Python script
    decoded as its coding cookie says, read for a *use*, so a
    :class:`UnicodeDecodeError` of a codec other than UTF-8 (the one the
    cookie names) is ``file-unreadable/not-declared-encoding``. *licence_open*:
    it is a licence file of the package whose SBOM is made, which then has no
    concluded licence, as the line says. *once*: said
    once per key and process (a repeat is ``DEBUG``); the key names the
    file, as one run may read it twice.

    Raises:
        pitloom.core.internal_error.InternalError: *exc* says the file is
            absent (the caller stays quiet about that), or not exactly one of
            *use*, *field* and *model_format* is given.
    """
    _refuse_absent(exc)
    named = {
        key: value
        for key, value in (("use", use), ("field", field), ("format", model_format))
        if value is not None
    }
    if len(named) != 1:
        raise InternalError(f"one of use, field, model_format, not {sorted(named)}")
    entry = (
        FILE_UNREADABLE
        if model_format is not None
        else _entry(exc, by_cookie=by_cookie)
    )
    values: dict[str, object] = {"file": file, **named}
    if entry is not FILE_UNREADABLE_OUTSIDE:
        values["failure"] = exc
    line = None
    if licence_open:
        is_outside = entry is FILE_UNREADABLE_OUTSIDE
        line = OUTSIDE_LICENSE_LINE if is_outside else LICENSE_LINE
        values.pop("use")  # the line says it
    # The keywords bound by name: no value can take their place.
    emit(
        log,
        entry,
        logging.WARNING,
        line=line,
        once=once,
        extra=None,
        frame=None,
        frame_values=None,
        **values,
    )


def warn_payload_unreadable(log: logging.Logger, exc: OSError, *, file: str) -> None:
    """The one ``WARNING:`` on *log* for *file*, one a package holds, that
    *exc* stopped a file scan reading, when the package's hash is not
    written for want of it: the line says so, unlike
    :func:`warn_file_unreadable`'s.

    Raises:
        pitloom.core.internal_error.InternalError: *exc* says the file is
            absent.
    """
    _refuse_absent(exc)
    emit(
        log,
        FILE_UNREADABLE,
        logging.WARNING,
        line=PAYLOAD_LINE,
        file=file,
        failure=exc,
    )


def warn_dir_unlistable(
    log: logging.Logger,
    exc: BaseException,
    *,
    directory: str | os.PathLike[str],
    use: str,
    once: str | None = None,
) -> None:
    """The one ``WARNING:`` on *log* for the directory *directory* (as the
    line names it) that *exc* stopped Pitloom listing for *use* (one of
    :data:`~pitloom.messages._field_tables.READ_USES`), ``dir-unlistable``: what
    *exc* reports, never its text. *once*: as for
    :func:`warn_file_unreadable`.

    Raises:
        pitloom.core.internal_error.InternalError: *exc* says the directory
            is absent.
    """
    _refuse_absent(exc)
    emit(
        log,
        DIR_UNLISTABLE,
        logging.WARNING,
        once=once,
        dir=directory,
        use=use,
        failure=exc,
    )


def warn_payload_dir_unlistable(
    log: logging.Logger, exc: OSError, *, directory: str
) -> None:
    """The one ``WARNING:`` on *log* for *directory*, which *exc* stopped a
    file scan listing, when the package's hash is not written for want of
    it: the line says so, unlike :func:`warn_dir_unlistable`'s.

    Raises:
        pitloom.core.internal_error.InternalError: *exc* says the directory
            is absent.
    """
    _refuse_absent(exc)
    emit(
        log,
        DIR_UNLISTABLE,
        logging.WARNING,
        line=PAYLOAD_DIR_LINE,
        dir=directory,
        failure=exc,
    )


def file_unreadable_error(
    exc: BaseException,
    *,
    file: str | os.PathLike[str],
    use: str | None = None,
    model_format: str | None = None,
) -> CodedValueError:
    """The error to raise for the file *file* (as the line names it) that
    *exc* stopped Pitloom reading for exactly one of: *use* (one of
    :data:`~pitloom.messages._field_tables.READ_USES`) or *model_format* (the
    header read to confirm a model of that format), ``file-unreadable``
    (``file-unreadable/not-utf8`` for a :class:`UnicodeDecodeError`, with
    *use* only): what *exc* reports, never its text. The caller raises it
    ``from exc``.

    Raises:
        pitloom.core.internal_error.InternalError: *exc* says the file is
            absent, or is a path out of the project (only a ``WARNING:``
            says it), or not exactly one of *use* and *model_format* is
            given, or a text not UTF-8 is given *model_format*.
    """
    _refuse_absent(exc)
    entry = _entry(exc)
    if entry is FILE_UNREADABLE_OUTSIDE:
        raise InternalError(f"no ERROR line for {type(exc).__name__}")
    if (use is None) == (model_format is None):
        raise InternalError("one of use and model_format")
    if entry is FILE_UNREADABLE_NOT_UTF8:
        if use is None:
            raise InternalError("a text not UTF-8 is read for a use")
        return CodedValueError(
            entry,
            line=NOT_UTF8_ERROR_LINE,
            file=file,
            use=use,
            failure=system_failure(exc),
        )
    if model_format is not None:
        return CodedValueError(
            FILE_UNREADABLE,
            line=HEADER_ERROR_LINE,
            file=file,
            format=model_format,
            failure=system_failure(exc),
        )
    return CodedValueError(
        FILE_UNREADABLE,
        line=FILE_ERROR_LINE,
        file=file,
        use=use,
        failure=system_failure(exc),
    )


def file_unreadable_os_error(
    exc: OSError,
    *,
    file: str | os.PathLike[str],
    use: str | None = None,
    model_format: str | None = None,
) -> CodedOSError:
    """:func:`file_unreadable_error` where an :class:`OSError` is the
    documented class: still one, and a :class:`PermissionError` when *exc*
    is, with its ``errno`` and ``filename``."""
    return system_error(
        file_unreadable_error(exc, file=file, use=use, model_format=model_format), exc
    )


def dir_unlistable_error(
    exc: BaseException, *, directory: str | os.PathLike[str], use: str
) -> CodedValueError:
    """The error to raise for the directory *directory* (as the line names
    it) that *exc* stopped Pitloom listing for *use* (one of
    :data:`~pitloom.messages._field_tables.READ_USES`), ``dir-unlistable``:
    what *exc* reports, never its text. The caller raises it ``from exc``.

    Raises:
        pitloom.core.internal_error.InternalError: *exc* says the directory
            is absent.
    """
    _refuse_absent(exc)
    return CodedValueError(
        DIR_UNLISTABLE, line=DIR_ERROR_LINE, dir=directory, use=use, failure=exc
    )


def dir_unlistable_os_error(
    exc: OSError, *, directory: str | os.PathLike[str], use: str
) -> CodedOSError:
    """:func:`dir_unlistable_error` where an :class:`OSError` is the
    documented class, as :func:`file_unreadable_os_error`."""
    return system_error(dir_unlistable_error(exc, directory=directory, use=use), exc)


def current_dir_error(exc: OSError) -> CodedValueError:
    """The error to raise when the current directory could not be read
    where a path is resolved against it (*exc*, from
    :func:`os.getcwd`: gone, or not readable): ``file-unreadable``, named
    ``DIR=.``, what *exc* reports. Unlike a file, a current directory gone
    is no absent input: the user named nothing, Pitloom cannot go on. The
    caller raises it ``from exc``."""
    return CodedValueError(
        FILE_UNREADABLE,
        line=DIR_READ_ERROR_LINE,
        dir=".",
        use=CWD_USE,
        failure=system_failure(exc),
    )
