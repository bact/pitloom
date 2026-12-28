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
  follows redirects itself: only one to ``http``.
"""

from __future__ import annotations

import http.client
import logging
import urllib.request
from typing import Any, cast

from pitloom.messages import Frame, emit, url_text
from pitloom.messages.url_moves import URL_DOWNGRADED, URL_MOVED

log = logging.getLogger(__name__)

__all__ = ["Redirects", "open_url"]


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
        if not self._downgraded and (_scheme(url), _scheme(target)) == (
            "https",
            "http",
        ):
            self._downgraded = True
            emit(self._log, URL_DOWNGRADED, logging.WARNING, frame=self._frame, **shown)
        elif say_move:
            emit(self._log, URL_MOVED, logging.INFO, frame=self._frame, **shown)


def open_url(url: str, timeout: float) -> http.client.HTTPResponse:
    """The response to *url* as :func:`urllib.request.urlopen` gives it (by
    the opener the caller installed, if any), its redirects followed, one from
    ``https`` to ``http`` said, also when what it leads to then fails."""
    request = urllib.request.Request(url)
    try:
        # The scheme is the caller's to check.
        return cast(
            http.client.HTTPResponse,
            urllib.request.urlopen(request, timeout=timeout),  # nosec B310
        )
    finally:
        _say_downgrade(url, request)


def _say_downgrade(url: str, request: urllib.request.Request) -> None:
    """Say the first redirect from ``https`` to ``http`` among those
    :mod:`urllib.request` followed from *url* for *request*. It keeps the URLs
    led to, each once and in order, in ``redirect_dict`` (undocumented; absent
    with no redirect, or with a redirect handler that does not keep it)."""
    redirects = Redirects(log)
    for target in getattr(request, "redirect_dict", None) or ():
        redirects.followed(url, target, say_move=False)
        url = target
