# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The start of a repository's authors file, read from its host through the
hardened HTTP client.

Only the file itself is taken. A redirect is followed only to the same
file of a repository on the same host (a renamed project's), and refused
before it is requested when it leaves the file's path (a private GitLab
project's sign-in page); an HTML page is a failed fetch, never the text.
A file the host does not have (HTTP 404 or 410) is absent, silently; any
other failure is one catalogued ``WARNING:``.

See also: :mod:`pitloom.assemble.spdx3._deps_authors_file` (the caller,
which records what happened), :mod:`pitloom.extract.remote._http_fetch`
(the client) and :mod:`pitloom.extract.remote._hub_files` (the Hugging
Face route, which says its failures the same way).
"""

from __future__ import annotations

import codecs
import contextvars
import logging
import re
from collections.abc import Callable
from typing import Final, NamedTuple
from urllib.parse import unquote, urlsplit

from pitloom.core import claim as cm
from pitloom.core.bounded_calls import CallLimits, NoAnswerError, Silence, bounded_calls
from pitloom.extract._redirects import lines_kept_in, say_or_keep
from pitloom.extract.remote._http_errors import (
    NotFoundError,
    got_no_answer,
    remote_error,
    shown_url,
    timeout_error,
    warn_instead,
)
from pitloom.extract.remote._http_fetch import FileStart, Policy, fetch_start
from pitloom.extract.remote._http_watch import Watch
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.messages.network import (
    DOWNLOAD_FAILED,
    DOWNLOAD_FAILED_LINE,
    REDIRECT_REFUSED_LINE,
    URL_REFUSED,
)

__all__ = ["AuthorsText", "HtmlPageError", "fetch_authors_text", "raw_file_url"]

log = logging.getLogger(__name__)

#: The host that serves the files of a repository of each known host.
RAW_BASES: dict[str, str] = {
    "github.com": "https://raw.githubusercontent.com",
    "gitlab.com": "https://gitlab.com",
}
#: Seconds for one authors file: the host's name, every address of it and
#: every redirect included.
DEADLINE_SECONDS: float = 10.0
#: The fetches without an answer in a row, and in all, after which a host is
#: asked for no other file in the run.
_STOP_AFTER: Final = 3
_STOP_AFTER_ALL: Final = 10

_ROUTE: Final = "authors-file"
_BRANCH: Final = "HEAD"
#: What a failure's ``WARNING:`` ends in.
_OUTCOME: Final = "no attribution text read from it"
_HTML_TYPES: Final = frozenset({"text/html", "application/xhtml+xml"})
#: What may stand before the first tag of an HTML page: white space, an XML
#: declaration, a comment. Matched one at a time, so no input backtracks.
_BEFORE_TAG: Final = re.compile(rb"\s+|<\?.*?\?>|<!--.*?-->", re.DOTALL)
_HTML_TAG: Final = re.compile(
    rb"<(?:!doctype\s+html|html|head|body)(?=[\s/>])", re.IGNORECASE
)
#: The reason behind the last part of an error's code; any other part is
#: ``download-network-failed``.
_REASONS: Final = {
    "access-denied": cm.REASON_ACCESS_DENIED,
    "url-refused": cm.REASON_ADDRESS_REFUSED,
    "download-timeout": cm.REASON_DOWNLOAD_TIMEOUT,
}


class AuthorsText(NamedTuple):
    """The *content* of an authors file, up to the size asked for
    (``None``: not read), whether it was *cut* there, and the *failure*
    reason of a fetch that failed or was refused (``None`` for a file the
    host does not have)."""

    content: bytes | None
    cut: bool = False
    failure: str | None = None


class HtmlPageError(ValueError):
    """An answer that is an HTML page, not the file asked for."""


def _tail(host: str, filename: str) -> str:
    """How the path of *filename* ends on *host*, whatever the project."""
    raw = "/-/raw" if host == "gitlab.com" else ""
    return f"{raw}/{_BRANCH}/{filename}"


def raw_file_url(host: str, project_path: str, filename: str) -> str:
    """The URL that serves *filename* of the project at *project_path*
    (``owner/name``) of the known *host*, at its default branch. Always
    ``https``, whatever scheme the project's own URL has.

    Raises:
        KeyError: *host* is not in :data:`RAW_BASES`.
    """
    return f"{RAW_BASES[host]}/{project_path.strip('/')}{_tail(host, filename)}"


def _is_html(start: FileStart) -> bool:
    """Whether the answer is an HTML page: by its media type, or by its
    first tag (``raw.githubusercontent.com`` serves every text file as
    ``text/plain``)."""
    if start.media_type in _HTML_TYPES:
        return True
    at = len(codecs.BOM_UTF8) if start.content.startswith(codecs.BOM_UTF8) else 0
    while (skipped := _BEFORE_TAG.match(start.content, at)) is not None:
        at = skipped.end()
    return _HTML_TAG.match(start.content, at) is not None


def _failure_reason(error: RemoteSourceError) -> str:
    """The claim model's reason for *error*: ``access-denied`` for HTTP 401
    or 403, ``address-refused`` for a redirect not followed,
    ``download-timeout``, else ``download-network-failed``."""
    part = error.code.rpartition(".")[2]
    return _REASONS.get(part, cm.REASON_DOWNLOAD_NETWORK_FAILED)


def _start_in_time(
    asked: list[str], policy: Policy, limit: int, silence: Silence
) -> FileStart:
    """:func:`~pitloom.extract.remote._http_fetch.fetch_start` in
    :data:`DEADLINE_SECONDS` in all: its own deadline does not end a look-up
    of the host's name, nor a connection being made. One without an answer is
    counted in *silence*. The caller's context goes with it. *asked* is the URL,
    then each it redirected to so far: a timeout names the last, whichever of
    the two deadlines passed first. The lines of a fetch left are not said.

    Raises:
        RemoteSourceError: As ``fetch_start``.
    """
    url, seconds = asked[0], DEADLINE_SECONDS
    kept: list[Callable[[], object]] = []
    with lines_kept_in(kept):
        context = contextvars.copy_context()
    unanswered: list[RemoteSourceError] = []

    def fetch(_url: str) -> FileStart:
        try:
            return context.run(fetch_start, url, policy, limit=limit, deadline=seconds)
        except RemoteSourceError as exc:
            if not got_no_answer(exc):
                raise
            unanswered.append(exc)
            raise NoAnswerError from exc

    limits = CallLimits(1, seconds, _STOP_AFTER, _STOP_AFTER_ALL)
    found = bounded_calls([url], fetch, limits, silence)
    # A copy: a fetch past its limit may still add one.
    for say in tuple(kept):
        say_or_keep(say)
    if url in found.answers:
        return found.answers[url]
    if url in found.errors:
        raise found.errors[url]
    if unanswered and not unanswered[0].code.endswith(".download-timeout"):
        raise unanswered[0]
    raise timeout_error(asked[-1], Watch(seconds), _ROUTE)


def fetch_authors_text(
    host: str,
    project_path: str,
    filename: str,
    limit: int,
    silence: Silence | None = None,
) -> AuthorsText:
    """At most *limit* bytes of *filename* of the project at *project_path*
    of the known *host* (:func:`raw_file_url`). A failure is said once, as
    a ``WARNING:``; an absent file and an empty one say nothing. *silence*:
    the fetches from *host* without an answer before, not yet stopped."""
    url = raw_file_url(host, project_path, filename)
    tail = _tail(host, filename)
    asked = [url]

    def stays_on_the_file(target: str) -> None:
        if not unquote(urlsplit(target).path).endswith(tail):
            raise remote_error(
                f"{_ROUTE}.url-refused",
                URL_REFUSED,
                REDIRECT_REFUSED_LINE,
                url=shown_url(url),
                target=shown_url(target),
                why="it is not the file asked for",
            )
        asked.append(target)

    policy = Policy(
        frozenset({urlsplit(url).netloc}), check_url=stays_on_the_file, route=_ROUTE
    )
    try:
        start = _start_in_time(asked, policy, limit, silence or Silence())
        if start.content and _is_html(start):
            raise remote_error(
                f"{_ROUTE}.download-failed",
                DOWNLOAD_FAILED,
                DOWNLOAD_FAILED_LINE,
                url=shown_url(url),
                failure=HtmlPageError("the answer is an HTML page, not the file"),
            )
    except NotFoundError:
        return AuthorsText(None)
    except RemoteSourceError as exc:
        warn_instead(log, exc, _OUTCOME)
        return AuthorsText(None, failure=_failure_reason(exc))
    return AuthorsText(start.content, start.cut)
