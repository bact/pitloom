# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Generic utility functions for metadata extractors."""

from __future__ import annotations

import email.message
import http.client
import json
import os
import re
import stat
import time
from importlib.metadata import PackageMetadata
from pathlib import Path, PureWindowsPath
from typing import TYPE_CHECKING, Any
from urllib.error import HTTPError
from urllib.parse import urlparse

from pitloom.core.given_file import FETCH_MAX_BYTES
from pitloom.core.http_status import is_denied
from pitloom.core.internal_error import reraise_internal
from pitloom.core.json_encoding import failed_as_utf8
from pitloom.core.path_confine import NotRegularFileError
from pitloom.core.path_probe import is_missing_errno
from pitloom.extract._redirects import open_url
from pitloom.messages import CodedValueError, recoded, url_text, whole_seconds
from pitloom.messages.files import OVER_CAP, SOURCE_LINE, Cap, file_unreadable_error
from pitloom.messages.network import (
    ACCESS_DENIED,
    ACCESS_DENIED_LINE,
    DOWNLOAD_FAILED,
    DOWNLOAD_FAILED_LINE,
    DOWNLOAD_TIMEOUT,
    DOWNLOAD_TIMEOUT_LINE,
)
from pitloom.messages.targets import input_not_found
from pitloom.messages.text import JSON_MALFORMED, NOT_OBJECT_LINE, json_failure

if TYPE_CHECKING:
    #: An installed or archived package's Core Metadata: parsed from its raw
    #: text (``email``), or :mod:`importlib.metadata`'s view of it.
    CoreMetadata = email.message.Message[str, str] | PackageMetadata


def field_declared(container: Any, key: str) -> bool:
    """Return whether *key* is present in *container*, never the resolved
    value's truthiness.

    The one canonical presence check for the provenance-gating pattern
    documented in AGENTS.md's "Recurring bug patterns": a metadata
    producer must record provenance for a container field (``keywords``,
    ``dependencies``, ``authors``, ...) based on whether its raw source
    key was declared at all, not on whether the parsed value is truthy --
    ``dependencies = []`` is a declared, authoritative empty list, not an
    absent field. A bare ``key in container`` is enough for a plain
    ``dict``; some sources (e.g. Hatchling's ``core.config``) can raise
    ``OSError`` from the same underlying access their property accessors
    do, so that failure is treated as "not declared" rather than
    propagating.
    """
    try:
        return key in container
    except OSError:
        return False


def get_first(d: dict[str, Any], *keys: str) -> Any:
    """Return the value for the first matching key in *d*, or ``None``."""
    return d.get(first_key(d, *keys))


def first_key(d: dict[str, Any], *keys: str) -> str:
    """The first of *keys* that *d* has, the one :func:`get_first` reads,
    else the first of them."""
    return next((key for key in keys if key in d), keys[0])


def pkg_meta_get(pkg_meta: CoreMetadata, key: str, default: str = "") -> str:
    """Return *pkg_meta*'s value for *key*, or *default* when absent.

    ``PackageMetadata`` has no ``.get()`` in its ``Protocol`` (only
    ``__getitem__``/``__contains__``/``get_all``), so guard with ``in``
    instead -- also avoids ``__getitem__``'s missing-key path, deprecated
    in Python 3.14+.
    """
    return pkg_meta[key] if key in pkg_meta else default


def to_str_list(value: Any) -> list[str]:
    """Normalise *value* to a non-empty list of strings.

    Handles:

    - ``None`` -> ``[]``
    - a single string -> ``[value]`` (splits on commas when the string looks
      like a CSV: contains a comma, no semicolons, and is short enough to be
      a keyword list rather than a sentence)
    - a list -> each element converted to ``str``, ``None`` elements dropped
    """
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value if v is not None]
    # Single string: split on commas only when it reads like a keyword list.
    s = str(value).strip()
    if "," in s and ";" not in s and len(s) < 200:
        return [part.strip() for part in s.split(",") if part.strip()]
    return [s] if s else []


def close_http_error(exc: BaseException) -> None:
    """Close *exc* if it is an :class:`urllib.error.HTTPError`.

    An ``HTTPError`` is also the open HTTP response. Left unclosed, Python
    3.14 emits ``ResourceWarning: Implicitly cleaning up <HTTPError ...>``
    when it is garbage-collected. Call this in every handler that catches
    an ``urlopen()`` failure (``URLError``, ``OSError``) and does not re-raise
    the exception itself.
    """
    if isinstance(exc, HTTPError):
        exc.close()


# A JSON string (skipped whole, escapes included; one never closed runs to the
# end, so it is scanned once; unrolled, so a long string is not matched one
# character at a time) or a bracket.
_JSON_TOKEN = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"?|[\[\]{}]', re.DOTALL)


def json_nests_over(raw: bytes, limit: int) -> bool:
    """Whether the JSON text *raw* nests arrays and objects deeper than
    *limit*, counted without parsing it (so on every Python version the
    parser's own depth limit is out of the answer). Text that does not
    decode is not over: the parser reports it."""
    try:
        text = raw.decode(json.detect_encoding(raw), "surrogatepass")
    except UnicodeDecodeError:
        return False
    # Every nesting level is an opening bracket: fewer cannot be over.
    if text.count("[") + text.count("{") <= limit:
        return False
    depth = 0
    for token in _JSON_TOKEN.finditer(text):
        char = token.group()
        if char in "[{":
            depth += 1
            if depth > limit:
                return True
        elif char in "]}":
            depth = max(depth - 1, 0)
    return False


def _download_error(url: str, exc: BaseException, timeout: float) -> CodedValueError:
    """The error for *exc*, which stopped the fetch of *url*: ``download-
    timeout`` when a socket operation timed out, ``access-denied`` for an
    HTTP 401 or 403, else ``download-network-failed``. *url* is attacker
    text: masked in the line."""
    reason = getattr(exc, "reason", exc)
    if isinstance(reason, TimeoutError):
        return CodedValueError(
            DOWNLOAD_TIMEOUT,
            line=DOWNLOAD_TIMEOUT_LINE,
            url=url_text(url),
            duration=whole_seconds(timeout),
        )
    if is_denied(exc):
        return CodedValueError(
            ACCESS_DENIED, line=ACCESS_DENIED_LINE, url=url_text(url), failure=exc
        )
    return CodedValueError(
        DOWNLOAD_FAILED,
        line=DOWNLOAD_FAILED_LINE,
        url=url_text(url),
        failure=reason if isinstance(reason, BaseException) else exc,
    )


#: The most bytes one read of a body in a limited time asks for.
_READ_BYTES = 64 * 1024


class _BodyTimeoutError(TimeoutError):
    """A body not whole in the seconds it was given."""


def _read_body(resp: http.client.HTTPResponse, size: int, seconds: float) -> bytes:
    """At most *size* bytes of *resp*, one read of its socket at a time.

    Raises:
        _BodyTimeoutError: It is not whole after *seconds*, however steadily
            it comes; a read that waits then ends at the socket's timeout.
    """
    until = time.monotonic() + seconds
    parts: list[bytes] = []
    while size > 0 and (part := resp.read1(min(size, _READ_BYTES))):
        if time.monotonic() >= until:
            raise _BodyTimeoutError
        parts.append(part)
        size -= len(part)
    return b"".join(parts)


def _read_url(
    url: str, size: int, timeout: float, total_seconds: float | None = None
) -> bytes:
    """At most *size* bytes of *url*, the body in *total_seconds* if given.

    Raises:
        pitloom.messages.CodedValueError: *url*, or a redirect's target, is no
            valid URL (``download-network-failed``), or the target answers
            over ``ftp`` (``url-unsafe``).
        OSError: The fetch failed, or an :class:`http.client.HTTPException`.
    """
    try:
        with open_url(url, timeout) as resp:
            if total_seconds is None:
                return resp.read(size)
            try:
                return _read_body(resp, size, total_seconds)
            except _BodyTimeoutError as exc:
                raise _download_error(url, exc, total_seconds) from exc
    except CodedValueError:
        raise
    except ValueError as exc:
        reraise_internal(exc)
        raise _download_error(url, exc, timeout) from exc


def _read_local(source: str | Path, size: int, input_kind: str) -> bytes:
    """At most *size* bytes of the regular file *source*.

    Raises:
        pitloom.messages.CodedValueError: A NUL in the name: no file has it
            (``input-not-found``, named as *input_kind*).
        OSError: The look or the read failed; a FIFO or device, which would
            block it, is a
            :class:`~pitloom.core.path_confine.NotRegularFileError`.
    """
    try:
        mode = os.stat(source).st_mode
    except ValueError as exc:
        reraise_internal(exc)
        raise recoded(CodedValueError, input_not_found(input_kind, source)) from None
    if not stat.S_ISREG(mode):
        raise NotRegularFileError
    with Path(source).open("rb") as fh:
        return fh.read(size)


# pylint: disable-next=too-many-arguments
def fetch_json(
    source: str | Path,
    timeout: float = 30.0,
    max_bytes: int = FETCH_MAX_BYTES,
    max_nesting: Cap | None = None,
    *,
    use: str,
    input_kind: str = "PATH",
    total_seconds: float | None = None,
) -> dict[str, Any]:
    """Fetch and parse JSON from a local file path or an HTTP/HTTPS URL.

    Args:
        source: A URL string (``http://`` or ``https://``) or a
            :class:`~pathlib.Path` to a local file.
        timeout: Socket timeout in seconds for a URL *source* (ignored for a
            local file); default 30.
        max_bytes: Maximum allowed byte size for the response or file;
            default 50 MiB.
        max_nesting: The most levels of arrays and objects the document may
            nest (:func:`json_nests_over`); none by default.
        use: What *source* is read for, as its lines say it (one of
            :data:`pitloom.messages.READ_USES`).
        input_kind: What a file that is absent is named as (one of
            :data:`pitloom.messages.INPUT_KINDS`).
        total_seconds: The most seconds the body of a URL *source* may take
            in all, which *timeout* does not bound; none by default.

    Returns:
        Parsed JSON as a ``dict``.

    Raises:
        ValueError: If the data cannot be fetched, is not valid JSON or is
            over *max_bytes* or *max_nesting*, or if the top-level value is
            not a JSON object. Each carries its ``pitloom_code``
            (``input-not-found``, ``file-unreadable``, for a local file not
            UTF-8 ``file-unreadable/not-utf8``, ``download-timeout``,
            ``download-network-failed``, ``url-unsafe``, ``over-cap``,
            ``json-malformed``).
    """
    url: str | None = None
    if isinstance(source, str) and source.startswith(("http://", "https://")):
        url = source
    try:
        if url is not None:
            raw = _read_url(url, max_bytes + 1, timeout, total_seconds)
        else:
            raw = _read_local(source, max_bytes + 1, input_kind)
    except (OSError, http.client.HTTPException) as exc:
        close_http_error(exc)
        # http.client.HTTPException (e.g. IncompleteRead on a connection that
        # closes mid-response) is not an OSError subclass, so it needs its
        # own arm here -- without it, a transient network glitch would raise
        # out of what every caller treats as a "fetch failed" ValueError path.
        # An absent file is never unreadable.
        if url is not None or not isinstance(exc, OSError):
            raise _download_error(str(source), exc, timeout) from exc
        if is_missing_errno(exc):
            raise recoded(
                CodedValueError, input_not_found(input_kind, source)
            ) from None
        raise file_unreadable_error(exc, file=source, use=use) from exc

    if len(raw) > max_bytes:
        cap = Cap(max_bytes, "byte", "JSON-document")
        raise CodedValueError(
            OVER_CAP, line=SOURCE_LINE, file=source, use=use, **cap.reason_values()
        )
    if max_nesting is not None and json_nests_over(raw, max_nesting.limit):
        raise CodedValueError(
            OVER_CAP,
            line=SOURCE_LINE,
            file=source,
            use=use,
            **max_nesting.reason_values(),
        )

    try:
        data = json.loads(raw)
    # Any ValueError: a JSONDecodeError, bytes that are not UTF-8 (or
    # -16/-32), an integer over Python's digit limit; a RecursionError:
    # nesting too deep to parse.
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        if url is None and failed_as_utf8(exc):
            raise file_unreadable_error(exc, file=source, use=use) from exc
        raise CodedValueError(
            JSON_MALFORMED, file=source, use=use, **json_failure(exc)
        ) from exc

    if not isinstance(data, dict):
        raise CodedValueError(
            JSON_MALFORMED, line=NOT_OBJECT_LINE, file=source, use=use
        )
    return data


def filename_from_url(url: str) -> str | None:
    """Extract a clean basename from a URL, stripping any query string
    and fragment (e.g. ``https://host/pkg-1.0.whl?sig=...#sha256=...`` ->
    ``pkg-1.0.whl``).

    Returns ``None`` when *url* has no path component or ends in a trailing
    slash. Handles both POSIX and Windows-style path separators.
    """
    clean_url = url.split("?", 1)[0].split("#", 1)[0]
    path = urlparse(clean_url).path
    if not path or path.endswith(("/", "\\")):
        return None
    return PureWindowsPath(path).name or None
