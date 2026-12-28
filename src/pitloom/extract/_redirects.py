# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a redirect that is followed is said, on every route that follows one:
an ``INFO:`` that names both URLs (``url-moved``), or, for one from ``https``
to ``http``, a ``WARNING:`` (``url-moved/downgrade``), once for each fetch.

A route decides itself whether a redirect is followed. Which routes say one:

- PyPI, Hugging Face files, a dependency's authors file
  (:mod:`pitloom.extract.remote._http_fetch`): each redirect; one to
  ``http`` is refused there.
- A Git URL (:mod:`pitloom.extract.remote._git_redirect`): each redirect.
- A JSON document's URL (:func:`open_url`) and ``huggingface_hub``'s API
  requests (:mod:`pitloom.extract.remote._hub_api`), whose HTTP client
  follows redirects itself: only one to ``http``. What :func:`open_url` is
  led to over ``ftp``, which :mod:`urllib.request` follows too, is not read:
  :class:`RedirectUnread`.

Fetches that run at once keep their lines apart (:func:`lines_kept_in`), to
be said in an order that does not depend on which is done first.
"""

from __future__ import annotations

import contextlib
import functools
import http.client
import logging
import urllib.request
from collections.abc import Callable, Iterator
from contextvars import ContextVar
from typing import Any, cast

from pitloom.messages import CodedValueError, Frame, emit, url_text
from pitloom.messages.network import REDIRECT_UNREAD_LINE, URL_REFUSED
from pitloom.messages.url_moves import URL_DOWNGRADED, URL_MOVED

log = logging.getLogger(__name__)

__all__ = ["RedirectUnread", "Redirects", "lines_kept_in", "open_url", "say_or_keep"]

#: The lines kept for later in this context, or ``None``: said at once.
_KEPT: ContextVar[list[Callable[[], object]] | None] = ContextVar("kept", default=None)


@contextlib.contextmanager
def lines_kept_in(lines: list[Callable[[], object]]) -> Iterator[None]:
    """Keep the block's lines (:func:`say_or_keep`) in *lines*, each a call
    that says it."""
    token = _KEPT.set(lines)
    try:
        yield
    finally:
        _KEPT.reset(token)


def say_or_keep(line: Callable[[], object]) -> None:
    """Call *line*, which says a line, or keep it for the caller of
    :func:`lines_kept_in`."""
    kept = _KEPT.get()
    if kept is None:
        line()
    else:
        kept.append(line)


class RedirectUnread(CodedValueError):
    """*url* led to *target*, an ``ftp`` URL, not read (``url-unsafe``)."""

    def __init__(self, url: str, target: str) -> None:
        super().__init__(
            URL_REFUSED,
            line=REDIRECT_UNREAD_LINE,
            url=url_text(url),
            target=url_text(target),
        )
        self.target = target


def _scheme(url: str) -> str:
    """The scheme of *url*, lower case."""
    return url.partition(":")[0].strip().lower()


# One method: an object, as a fetch says its first downgrade only.
# pylint: disable-next=too-few-public-methods
class Redirects:
    """The redirects of one fetch, said as they are followed on the
    caller's *logger* after its *frame*."""

    def __init__(self, logger: logging.Logger, *, frame: Frame | None = None) -> None:
        self._log = logger
        self._frame = frame
        self._downgraded = False

    def followed(self, url: str, target: str, *, say_move: bool = True) -> None:
        """Say the redirect of *url* to *target*, which is followed: the
        first from ``https`` to ``http`` as a ``WARNING:``, any other as an
        ``INFO:``, unless *say_move* is off. Credentials are masked."""
        shown: dict[str, Any] = {"url": url_text(url), "target": url_text(target)}
        say = functools.partial(emit, self._log, frame=self._frame, **shown)
        if not self._downgraded and (_scheme(url), _scheme(target)) == (
            "https",
            "http",
        ):
            self._downgraded = True
            say_or_keep(functools.partial(say, URL_DOWNGRADED, logging.WARNING))
        elif say_move:
            say_or_keep(functools.partial(say, URL_MOVED, logging.INFO))


def open_url(url: str, timeout: float) -> http.client.HTTPResponse:
    """The response to *url* as :func:`urllib.request.urlopen` gives it (by
    the opener the caller installed, if any), its redirects followed, one from
    ``https`` to ``http`` said, also when what it leads to then fails.

    Raises:
        RedirectUnread: It was led to ``ftp``, which no first URL may be.
            :mod:`urllib.request` has asked that address by then; its answer
            is closed unread, which may wait for that server, up to *timeout*.
    """
    request = urllib.request.Request(url)
    try:
        # The scheme is the caller's to check.
        # Closed below, or by the caller.
        response = cast(
            http.client.HTTPResponse,
            # pylint: disable-next=consider-using-with
            urllib.request.urlopen(request, timeout=timeout),  # nosec B310
        )
    finally:
        _say_downgrade(url, request)
    # A caller's opener may answer with any URL, or none.
    final = getattr(response, "url", None)
    if isinstance(final, str) and _scheme(final) == "ftp":
        response.close()
        raise RedirectUnread(url, final)
    return response


def _say_downgrade(url: str, request: urllib.request.Request) -> None:
    """Say the first redirect from ``https`` to ``http`` among those
    :mod:`urllib.request` followed from *url* for *request*. It keeps the URLs
    led to, each once and in order, in ``redirect_dict`` (undocumented; absent
    with no redirect, or with a redirect handler that does not keep it)."""
    redirects = Redirects(log)
    for target in getattr(request, "redirect_dict", None) or ():
        redirects.followed(url, target, say_move=False)
        url = target
