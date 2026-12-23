# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The body of an HTTP answer in chunks: a read that ends at the deadline or
short of the declared length is an error, a cap is counted on the bytes
received.

See also: :mod:`pitloom.extract.remote._http_fetch` (the client).
"""

from __future__ import annotations

import http.client
from collections.abc import Callable, Iterator
from typing import Final

from pitloom.core.internal_error import reraise_internal
from pitloom.extract.remote._http_errors import (
    CutShortError,
    failed_error,
    timeout_error,
)
from pitloom.extract.remote._http_watch import Watch
from pitloom.extract.remote.errors import RemoteSourceError

__all__ = ["CHUNK_BYTES", "body_chunks", "capped"]

#: Bytes asked of the socket per read.
CHUNK_BYTES: Final = 8192
#: The most digits of a ``Content-Length`` that is read as a number (2**64
#: has 20); ``int()`` itself refuses a text of thousands.
_LENGTH_DIGITS: Final = 20


def _check_complete(
    response: http.client.HTTPResponse,
    url: str,
    total: int,
    watch: Watch,
    route: str,
) -> None:
    """Raise when the body ended before its declared ``Content-Length``
    (``read1`` reads the early end of the connection as the end of the
    body). The declared length only tells a cut answer; it gates no read,
    and one of more than :data:`_LENGTH_DIGITS` digits says nothing.

    Raises:
        RemoteSourceError: ``<route>.download-failed``.
    """
    declared = response.headers.get("Content-Length", "")
    if not (declared.isascii() and declared.isdigit()):
        return
    if len(declared) <= _LENGTH_DIGITS and total < int(declared):
        cut = CutShortError(f"the answer ended after {total} of {declared} bytes")
        raise failed_error(url, cut, watch, route)


def body_chunks(
    response: http.client.HTTPResponse,
    url: str,
    watch: Watch,
    route: str,
) -> Iterator[bytes]:
    """The body of *response* in chunks of at most :data:`CHUNK_BYTES`,
    each from one socket read. Uncapped: the caller stops
    (:func:`capped`,
    :func:`~pitloom.extract.remote._http_fetch.fetch_start`).

    Raises:
        RemoteSourceError: Past the deadline, or a failed read.
    """
    total = 0
    while True:
        try:
            chunk = response.read1(CHUNK_BYTES)
        except (http.client.HTTPException, OSError, ValueError) as exc:
            reraise_internal(exc)
            raise failed_error(url, exc, watch, route) from exc
        # A socket shut at the deadline reads as the end of the body on POSIX;
        # on Windows the read waits for its timeout, which failed_error names.
        if watch.fired.is_set():
            raise timeout_error(url, watch, route)
        if not chunk:
            _check_complete(response, url, total, watch, route)
            return
        total += len(chunk)
        yield chunk


def capped(
    chunks: Iterator[bytes], max_bytes: int, over: Callable[[], RemoteSourceError]
) -> Iterator[bytes]:
    """*chunks*; over *max_bytes* received, *over*'s error is raised."""
    total = 0
    for chunk in chunks:
        total += len(chunk)
        if total > max_bytes:
            raise over()
        yield chunk
