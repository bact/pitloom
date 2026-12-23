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
import logging
import re
import urllib.error
from typing import Final, NamedTuple
from urllib.parse import unquote, urlsplit

from pitloom.core import claim as cm
from pitloom.core.http_status import DENIED_STATUSES
from pitloom.extract.remote._http_errors import (
    NotFoundError,
    remote_error,
    shown_url,
    warn_instead,
)
from pitloom.extract.remote._http_fetch import FileStart, Policy, fetch_start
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
#: Seconds for one authors file, redirects included.
DEADLINE_SECONDS: float = 10.0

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
    status = error.__cause__
    if isinstance(status, urllib.error.HTTPError) and status.code in DENIED_STATUSES:
        return cm.REASON_ACCESS_DENIED
    part = error.code.rpartition(".")[2]
    return _REASONS.get(part, cm.REASON_DOWNLOAD_NETWORK_FAILED)


def fetch_authors_text(
    host: str, project_path: str, filename: str, limit: int
) -> AuthorsText:
    """At most *limit* bytes of *filename* of the project at *project_path*
    of the known *host* (:func:`raw_file_url`). A failure is said once, as
    a ``WARNING:``; an absent file and an empty one say nothing."""
    url = raw_file_url(host, project_path, filename)
    tail = _tail(host, filename)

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

    policy = Policy(
        frozenset({urlsplit(url).netloc}), check_url=stays_on_the_file, route=_ROUTE
    )
    try:
        start = fetch_start(url, policy, limit=limit, deadline=DEADLINE_SECONDS)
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
