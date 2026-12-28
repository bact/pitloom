# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Git URL a fetch is given, read and refused before any request.

See also: :mod:`pitloom.extract.remote.git_url` (what the URL names) and
:mod:`pitloom.extract.remote.git` (the fetch) and
:mod:`pitloom.extract.remote._git_redirect` (which holds the target of a
redirect to the same rules of a host).
"""

from __future__ import annotations

import posixpath
from urllib.parse import SplitResult, urlsplit

from pitloom.core.asked_address import asked_address, asked_target
from pitloom.core.hub_areas import hub_area_url_short, hub_url_dot_segment
from pitloom.core.internal_error import reraise_internal
from pitloom.core.run_settings import RUN_RECORD_TEXT_MAX
from pitloom.extract.remote._git_credentials import host_is_plain
from pitloom.extract.remote._git_state import ignored_version
from pitloom.extract.remote._http_errors import remote_error
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.extract.remote.git_url import GitPage, parse_git_page, scheme_allowed
from pitloom.messages.git import (
    GIT_URL_HOST_LINE,
    GIT_URL_HUB_AREA_LINE,
    GIT_URL_INVALID,
    GIT_URL_INVISIBLE_LINE,
    GIT_URL_LONG_LINE,
    GIT_URL_MALFORMED_LINE,
    GIT_URL_NO_REPOSITORY_LINE,
    GIT_URL_PATH_LINE,
    GIT_URL_SCHEME_LINE,
)
from pitloom.messages.network import GIT_HOST_SPELLING_LINE, URL_HOST_SPELLING

__all__ = ["host_as_typed", "names_host", "read_git_url"]


def read_git_url(url: str, shown: str) -> GitPage:
    """The page *url* names.

    Raises:
        RemoteSourceError: ``git.url-invalid``, a character that is not
            printable, a text that is no valid URL, a scheme other than
            http(s), an address over
            :data:`~pitloom.core.run_settings.RUN_RECORD_TEXT_MAX`
            characters (its query and fragment aside), no host, no
            repository path, a Hugging Face URL with a ``.`` or ``..`` path
            part or an area URL short of
            ``<area>/<owner>/<name>`` (``git-url-invalid``), a host that
            is not plain
            (:func:`host_as_typed`, ``url-unsafe/host-spelling``) or a path
            that leaves the checkout.
    """
    if not url.strip().isprintable():
        # A look-alike name must not be fetched, and the run record keeps
        # the address asked for (run_record_text).
        raise remote_error(
            "git.url-invalid", GIT_URL_INVALID, GIT_URL_INVISIBLE_LINE, url=shown
        )
    if not _parses(url.strip()):
        raise remote_error(
            "git.url-invalid", GIT_URL_INVALID, GIT_URL_MALFORMED_LINE, url=shown
        )
    if not scheme_allowed(url.strip()):
        raise remote_error(
            "git.url-invalid", GIT_URL_INVALID, GIT_URL_SCHEME_LINE, url=shown
        )
    if not names_host(urlsplit(url.strip())):
        raise remote_error(
            "git.url-invalid", GIT_URL_INVALID, GIT_URL_HOST_LINE, url=shown
        )
    if not host_as_typed(urlsplit(url.strip())):
        raise RemoteSourceError(
            "git.url-invalid",
            GIT_HOST_SPELLING_LINE.render({"url": shown}),
            pitloom_code=URL_HOST_SPELLING.code,
        )
    page = parse_git_page(url)
    # As typed and as kept: masking may lengthen it.
    kept = (asked_address(url), asked_target(url), ignored_version(url, page) or "")
    if any(len(text) > RUN_RECORD_TEXT_MAX for text in kept):
        # The run record keeps the address asked for, within its bound.
        raise remote_error(
            "git.url-invalid",
            GIT_URL_INVALID,
            GIT_URL_LONG_LINE,
            url=shown,
            limit=RUN_RECORD_TEXT_MAX,
        )
    # A host alone (https://github.com/, or /./ and /.. that a client
    # collapses to the root) names no repository to clone.
    if not posixpath.normpath(urlsplit(page.plain_url).path or "/").strip("/"):
        raise remote_error(
            "git.url-invalid", GIT_URL_INVALID, GIT_URL_NO_REPOSITORY_LINE, url=shown
        )
    # A Hub path's parts decide its route and whether it is short, so a
    # client's collapsing of /./ or /../ must not change what they name.
    if hub_url_dot_segment(url):
        raise remote_error(
            "git.url-invalid", GIT_URL_INVALID, GIT_URL_PATH_LINE, url=shown
        )
    # /kernels/<org> (which the Hub redirects to /<org>/kernels) or
    # /spaces alone names no Space, dataset or kernel to clone.
    if hub_area_url_short(url):
        raise remote_error(
            "git.url-invalid", GIT_URL_INVALID, GIT_URL_HUB_AREA_LINE, url=shown
        )
    return page


def _parses(url: str) -> bool:
    """Whether :func:`urllib.parse.urlsplit` reads *url*; not one with an
    unclosed ``[`` (``https://[::1/o/r``)."""
    try:
        urlsplit(url)
    except ValueError as exc:
        reraise_internal(exc)
        return False
    return True


def names_host(parts: SplitResult) -> bool:
    """Whether the URL *parts* names a host, or is a ``file:`` URL, which names none
    by design (allowed by tests alone): git would resolve a host a URL with
    none (``https://``, ``https://u@/o/r``) does not spell. The parts, not
    a text rebuilt from them, which may differ."""
    return bool(parts.hostname) or parts.scheme.lower() == "file"


def host_as_typed(parts: SplitResult) -> bool:
    """Whether the host of the URL *parts* is plain (:func:`host_is_plain`); a
    ``file:`` URL, which names none (:func:`names_host`), is. curl maps
    another spelling (``pypi%2Eorg``, a full-width dot) to a host the URL's
    text does not name, which no check of that text (a PyPI host is never
    cloned) would see; a host holding ``=``, ``!`` or white space, or
    starting with ``-``, names none; and a bracketed name (``[v1.x]``)
    would lose its brackets in the clone URL and name a DNS host."""
    if not parts.hostname:
        return parts.scheme.lower() == "file"
    return host_is_plain(parts)
