# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read a file the user named, with the coded error for each failure
(:func:`read_given_bytes`), or only ask that it opens
(:func:`require_readable`).

See also: :func:`pitloom._sbom_format.read_given_sbom` (an SBOM file read
through it for ``loom id import`` and ``embed-wheel --sbom``, so both
surfaces code a failure alike).
"""

from __future__ import annotations

import os
import stat
from typing import IO

from pitloom.core.path_confine import open_nonblocking
from pitloom.core.path_probe import is_directory_error, is_missing_errno
from pitloom.messages import CodedValueError
from pitloom.messages.files import (
    OVER_CAP,
    SOURCE_LINE,
    Cap,
    file_unreadable_error,
    file_unreadable_os_error,
)
from pitloom.messages.targets import input_not_found

__all__ = [
    "FETCH_MAX_BYTES",
    "JSON_MAX_VALUES",
    "document_cap",
    "exceeded_cap",
    "json_values_cap",
    "read_given_bytes",
    "require_readable",
]

#: Largest file or response read whole for parsing (an SBOM, a JSON source,
#: a lock or pin file); a caller over it fails with its own ``WARNING:`` or
#: error.
FETCH_MAX_BYTES = 50 * 1024 * 1024
#: Most values of a JSON document that is parsed: what they take in memory is
#: many times their size in the file.
JSON_MAX_VALUES = 20_000_000
#: The size of one read.
_CHUNK_BYTES = 8192


def document_cap() -> Cap:
    """:data:`FETCH_MAX_BYTES`, looked up now (a test lowers it), as an
    ``over-cap`` line names it."""
    return Cap(FETCH_MAX_BYTES, "byte", "JSON-document")


def exceeded_cap(document: bytes) -> Cap | None:
    """The cap *document*, a JSON document, is over: :func:`document_cap`, else
    :func:`json_values_cap`; ``None`` for none."""
    cap = document_cap()
    return cap if len(document) > cap.limit else json_values_cap(document)


def json_values_cap(document: bytes | str) -> Cap | None:
    """The cap *document*, a JSON text, is over by the number of its values, or
    ``None``. Counted without a parse, by the characters that part them, also
    those in a string: one of :data:`JSON_MAX_VALUES` bytes or fewer is never
    over."""
    cap = Cap(JSON_MAX_VALUES, "value", "JSON-document")
    if len(document) <= cap.limit:
        return None
    if isinstance(document, str):
        values = sum(map(document.count, ",:[{"))
    else:
        values = sum(map(document.count, (b",", b":", b"[", b"{")))
    return cap if values > cap.limit else None


def _read_capped(handle: IO[bytes], path: str | os.PathLike[str], use: str) -> bytes:
    """The bytes of *handle*, a JSON document, read in chunks up to
    :data:`FETCH_MAX_BYTES`.

    Raises:
        pitloom.messages.CodedValueError: There are more, or too many values
            (:func:`json_values_cap`; ``over-cap``).
    """
    data = bytearray()
    while len(data) <= FETCH_MAX_BYTES and (chunk := handle.read(_CHUNK_BYTES)):
        data += chunk
    document = bytes(data)
    if (cap := exceeded_cap(document)) is not None:
        raise CodedValueError(
            OVER_CAP, line=SOURCE_LINE, file=path, use=use, **cap.reason_values()
        )
    return document


def read_given_bytes(path: str | os.PathLike[str], *, kind: str, use: str) -> bytes:
    """The bytes of the regular file at *path*, named *kind* (one of
    :data:`~pitloom.messages._field_tables.INPUT_KINDS`) when it is not
    there or not a regular file, and read *use* (one of
    :data:`~pitloom.messages._field_tables.READ_USES`) when it cannot be
    read. A FIFO opens without waiting for a writer and, like a device or a
    directory, is refused before any read.

    Raises:
        pitloom.messages.CodedFileNotFoundError: Nothing is there, or it is
            not a regular file (``input-not-found``).
        pitloom.messages.CodedValueError: The system refused the read
            (``file-unreadable``), or it is over a cap
            (:func:`exceeded_cap`; ``over-cap``).
    """
    try:
        with open(path, "rb", opener=open_nonblocking) as handle:
            if stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                return _read_capped(handle, path, use)
    except OSError as exc:
        if is_missing_errno(exc) or is_directory_error(exc, path):
            raise input_not_found(kind, path) from None
        raise file_unreadable_error(exc, file=path, use=use) from exc
    raise input_not_found(kind, path)


def require_readable(
    path: str | os.PathLike[str],
    *,
    use: str,
    shown: str | os.PathLike[str] | None = None,
) -> None:
    """Refuse the file at *path*, to be read *use* (one of
    :data:`~pitloom.messages._field_tables.READ_USES`), when the system will
    not open it, naming it *shown* (default: *path*): for a caller that goes
    on with a resolved form of what the user named. A path that is gone or a
    directory is left to the read, which says so.

    Raises:
        pitloom.messages.CodedOSError: The system refused the open
            (``file-unreadable``).
    """
    try:
        with open(path, "rb", opener=open_nonblocking):
            return
    except OSError as exc:
        if is_missing_errno(exc) or is_directory_error(exc, path):
            return
        named = path if shown is None else shown
        raise file_unreadable_os_error(exc, file=named, use=use) from exc
