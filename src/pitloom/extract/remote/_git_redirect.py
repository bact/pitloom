# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a Git URL lives: follow the server's redirects, checking each hop.

A Git server may answer ``<url>/info/refs`` with a redirect: GitLab sends
``https://host/group/project`` to ``https://host/group/project.git``, and a
renamed GitHub repository goes to its new name. ``git`` runs with
``http.followRedirects=false``, since a redirect to an internal host would
bypass the caller's address check, so git alone fails with ``error: 301``.

:func:`resolve_git_url` follows the redirects itself, one hop at a time, and
passes each target to the caller's URL check before requesting it. The clone
then uses the final URL, with redirects still off. The user information of the
URL given is carried to a target on the same scheme, host and port only.
"""

from __future__ import annotations

import http.client
import logging
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import SplitResult, urljoin, urlsplit, urlunsplit

from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.extract._redirects import Redirects
from pitloom.extract.remote._git_read_url import host_as_typed, names_host
from pitloom.extract.remote._http_errors import remote_error, shown_url
from pitloom.extract.remote.git_url import scheme_allowed
from pitloom.extract.remote.pypi_url import is_pypi_url
from pitloom.messages import GIT_FRAME, emit
from pitloom.messages.git import (
    GIT_REDIRECT_UNUSABLE,
    GIT_URL_INVALID,
    GIT_URL_PORT_LINE,
)
from pitloom.messages.network import (
    GIT_REDIRECT_OUTCOME,
    REDIRECT_REFUSED_WARNING_LINE,
    TOO_MANY_REDIRECTS_LINE,
    URL_REFUSED,
)

log = logging.getLogger(__name__)

__all__ = [
    "MAX_REDIRECTS",
    "git_redirects",
    "resolve_git_url",
]

#: Redirects followed before giving up.
MAX_REDIRECTS = 5

#: Seconds to wait for the server's answer to one socket operation of a probe.
PROBE_TIMEOUT_SECONDS = 20.0

#: Seconds for all the probes of one URL together: a server that answers a
#: byte at a time cannot hold the caller for longer.
PROBE_BUDGET_SECONDS = 60.0

_REDIRECT_CODES = frozenset({301, 302, 303, 307, 308})
_INFO_REFS = "/info/refs"
_PROBE_QUERY = "service=git-upload-pack"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Report a redirect as an error instead of following it."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: object,
        code: int,
        msg: str,
        headers: http.client.HTTPMessage,
        newurl: str,
    ) -> None:
        return None


def _shown_without_authority(parts: SplitResult) -> str:
    """The URL *parts*, whose port is no number, as a message shows it: the
    authority may be user information with its ``@`` forgotten
    (``user:password``), which no mask can tell, so it is left out."""
    return shown_url(urlunsplit((parts.scheme, "***", parts.path, "", "")))


def _probe_url(url: str) -> str:
    """The ``/info/refs`` URL of the repository *url*: its scheme, host and
    port, and its path without a query or fragment (user information is left
    out: the probe is anonymous)."""
    parts = urlsplit(url)
    host = parts.hostname or ""
    if ":" in host:
        host = f"[{host}]"
    try:
        port = "" if parts.port is None else f":{parts.port}"
    except ValueError as exc:
        reraise_internal(exc)
        # *exc* quotes the authority: it is dropped.
        raise remote_error(
            "git.url-invalid",
            GIT_URL_INVALID,
            GIT_URL_PORT_LINE,
            url=_shown_without_authority(parts),
        ) from None
    path = parts.path.rstrip("/") + _INFO_REFS
    return urlunsplit((parts.scheme, host + port, path, _PROBE_QUERY, ""))


def git_redirects() -> Redirects:
    """The redirects of one fetch of a Git URL, for :func:`resolve_git_url`."""
    return Redirects(log, frame=GIT_FRAME)


@dataclass(frozen=True)
class _Probe:
    """What a probe found: the ``Location`` of a redirect, or why nothing was
    found (``None``: the server simply did not redirect)."""

    location: str | None = None
    failure: str | None = None


def _probe_of_status(exc: urllib.error.HTTPError) -> _Probe:
    """What the HTTP status *exc* says: a redirect's ``Location``, a failure
    (4xx, 5xx), or nothing."""
    if exc.code in _REDIRECT_CODES:
        location = exc.headers.get("Location")
        if location is None:
            return _Probe(failure=f"HTTP {exc.code} without a Location")
        return _Probe(location=location)
    return _Probe(failure=f"HTTP {exc.code}") if exc.code >= 400 else _Probe()


def _probe_once(probe_url: str) -> _Probe:
    """Ask *probe_url* once: its redirect, or why it cannot be asked (git then
    reports the problem itself)."""
    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(
        probe_url, headers={"User-Agent": "pitloom-git-redirect-probe"}
    )
    try:
        with opener.open(request, timeout=PROBE_TIMEOUT_SECONDS):
            return _Probe()
    except urllib.error.HTTPError as exc:
        # The error holds the response body: closed here, not left to the
        # garbage collector (Python 3.14 reports its temporary file then).
        with exc:
            return _probe_of_status(exc)
    except (
        urllib.error.URLError,
        http.client.HTTPException,
        OSError,
        ValueError,
    ) as exc:
        reraise_internal(exc)
        # A ``URLError`` may carry a ``str`` as its reason: name the error then.
        reason = getattr(exc, "reason", exc)
        named = reason if isinstance(reason, BaseException) else exc
        return _Probe(failure=type(named).__name__)


def _probe_within(probe_url: str, seconds: float) -> _Probe:
    """:func:`_probe_once` with an overall limit: a probe still waiting after
    *seconds* is given up on (its thread ends with its socket timeout).

    Raises:
        pitloom.core.internal_error.InternalError: The probe's thread met a
            bug in Pitloom within *seconds* (one met later is not seen).
    """
    answer: list[_Probe | InternalError] = []

    def ask() -> None:
        try:
            answer.append(_probe_once(probe_url))
        except InternalError as exc:  # raised again in the caller's thread
            answer.append(exc)

    worker = threading.Thread(target=ask, daemon=True)
    worker.start()
    worker.join(max(seconds, 0.0))
    if not answer:
        return _Probe(failure="no answer in time")
    if isinstance(answer[0], InternalError):
        raise answer[0]
    return answer[0]


def resolve_git_url(
    url: str,
    check_url: Callable[[str], None] | None = None,
    redirects: Redirects | None = None,
) -> str:
    """The URL to clone for *url*: *url* itself, or where the Git server
    redirects its ``/info/refs`` to. Each hop is passed to *check_url*, which
    raises for an address that must not be fetched, before it is requested;
    *check_url* sees the hop without user information.

    The user information of the URL redirected from is kept on a target with
    the same scheme, host and port that has none of its own, and dropped on
    any other.

    A redirect that does not lead to another repository's ``/info/refs`` (a
    sign-in page), or whose host or port the first URL
    could not have, is not followed. All probes
    together take at most :data:`PROBE_BUDGET_SECONDS`. Each redirect is one
    line naming both URLs, said by *redirects* where one fetch asks for two
    URLs (:func:`git_redirects`).

    Raises:
        RemoteSourceError: ``git.too-many-redirects``, more than
            :data:`MAX_REDIRECTS` redirects, or ``git.url-invalid``.
    """
    current = url
    redirects = redirects or git_redirects()
    deadline = time.monotonic() + PROBE_BUDGET_SECONDS
    hop = 0
    while True:
        probe = _probe_url(current)
        found = _probe_within(probe, deadline - time.monotonic())
        if found.location is None:
            if found.failure:
                emit(
                    log,
                    GIT_REDIRECT_UNUSABLE,
                    logging.INFO,
                    frame=GIT_FRAME,
                    url=shown_url(current),
                    why=found.failure,
                )
            return current
        # A Location that is no valid URL is a failed probe: urllib refuses it.
        target = urlsplit(urljoin(probe, found.location))
        refusal = _not_followed(target)
        if refusal:
            emit(
                log,
                URL_REFUSED,
                logging.WARNING,
                line=REDIRECT_REFUSED_WARNING_LINE,
                frame=GIT_FRAME,
                url=shown_url(current),
                target=_shown_target(target),
                why=refusal,
                outcome=GIT_REDIRECT_OUTCOME,
            )
            return current
        if hop == MAX_REDIRECTS:
            raise remote_error(
                "git.too-many-redirects",
                URL_REFUSED,
                TOO_MANY_REDIRECTS_LINE,
                url=shown_url(url),
                number=MAX_REDIRECTS,
            )
        userinfo, _at, host_port = target.netloc.rpartition("@")
        path = target.path.removesuffix(_INFO_REFS)
        base = urlunsplit((target.scheme, host_port, path, "", ""))
        if check_url is not None:
            check_url(base)
        if not userinfo:
            userinfo = _carried_userinfo(current, target)
        following = base
        if userinfo:
            following = urlunsplit(
                (target.scheme, f"{userinfo}@{host_port}", path, "", "")
            )
        redirects.followed(current, following)
        current = following
        hop += 1


def _origin(parts: SplitResult) -> tuple[str, str, int | None] | None:
    """The scheme, host (lower case) and port (the scheme's default when none
    is written) of *parts*, or ``None`` for a port that is not valid."""
    try:
        port = parts.port
    except ValueError as exc:
        reraise_internal(exc)
        return None
    default = {"http": 80, "https": 443}.get(parts.scheme.lower())
    return (
        parts.scheme.lower(),
        (parts.hostname or ""),
        default if port is None else port,
    )


def _carried_userinfo(source: str, target: SplitResult) -> str:
    """The user information of *source* when *target* has the same origin,
    else ``""``."""
    # Credentials go only back to the server they were given for: never to
    # another host or port, and never from https down to http.
    parts = urlsplit(source)
    origin = _origin(parts)
    if origin is None or origin != _origin(target):
        return ""
    return parts.netloc.rpartition("@")[0]


def _shown_target(target: SplitResult) -> str:
    """The *target* of a redirect not followed, as a message shows it."""
    if _origin(target) is None:
        return _shown_without_authority(target)
    if not target.netloc and target.path.startswith("//"):
        # Older Pythons put ``https:////h/x`` back together as ``https://h/x``,
        # which names a host.
        return shown_url(f"{target.scheme}://{target.path}")
    return shown_url(target.geturl())


def _host_fault(target: SplitResult) -> str | None:
    """Why *target*'s host or port is not followed, or ``None``: the rules of
    the first URL's (:func:`~pitloom.extract.remote._git_read_url.read_git_url`)."""
    if not names_host(target):
        return "it names no host"
    if not host_as_typed(target):
        return "its host is not a plain host name"
    if is_pypi_url(target.geturl()):
        return "a PyPI host is never cloned"
    if _origin(target) is None:
        return "its port is not valid"
    return None


def _not_followed(target: SplitResult) -> str | None:
    """Why the redirect to *target* is not followed, or ``None`` when it is."""
    if not scheme_allowed(target.geturl()):
        return "only http and https are followed"
    fault = _host_fault(target)
    if fault is not None:
        return fault
    if not target.path.endswith(_INFO_REFS):
        return "it does not lead to a repository (a sign-in page?)"
    return None
