# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Say a failed ``huggingface_hub`` API request (``model_info()``,
``dataset_info()``) as one catalogued ``WARNING:``, by what failed:
offline mode, a timeout, a failed request, or an answer that could not be
read; or, for the model a run reads, the error that the Hub knows no such
model (:func:`is_repository_not_found`, :func:`model_not_found`). Also the
id the Hub names a repository by (:func:`hub_named_id`), and the id a model
is named by in the SBOM (:func:`hub_model_name`).

``huggingface_hub`` raises its own HTTP errors and passes on its HTTP
client's: ``httpx`` from 1.0, ``httpx2`` in 2.x. Both are recognised, each
only once it is imported (an error of a client that is not imported cannot
be raised).

See also: :mod:`pitloom.extract.remote.huggingface_fetch` and
:mod:`pitloom.extract.remote.huggingface_dataset` (the requests),
:mod:`pitloom.extract.remote._hub_files` (the Hub's files, said by
:func:`~pitloom.extract.remote._http_errors.warn_instead`).
"""

from __future__ import annotations

import logging
import os
import re
import sys
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any, Final
from urllib.parse import urljoin

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import model_file_suffixes
from pitloom.core.claim.outcome_names import REASON_SOURCE_MALFORMED
from pitloom.core.http_status import is_denied
from pitloom.core.hub_areas import is_hub_model_id
from pitloom.core.hub_repo_id import hub_repo_key
from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.extract._redirects import Redirects
from pitloom.extract.remote._http_errors import remote_error, shown_url
from pitloom.extract.remote._hub_files import ROUTE, hub_endpoint
from pitloom.extract.remote._hub_outcomes import api_outcome
from pitloom.extract.remote._hub_url import CANONICAL_PREFIX
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.messages import emit, whole_seconds
from pitloom.messages.network import (
    ACCESS_DENIED,
    DOWNLOAD_FAILED,
    DOWNLOAD_TIMEOUT,
    HUB_RESPONSE_INVALID,
    OFFLINE_UNUSABLE,
)
from pitloom.messages.targets import (
    HUB_ID_NOT_FOUND_LINE,
    HUB_ID_UNCONFIRMED_LINE,
    HUB_URL_NOT_FOUND_LINE,
    INPUT_NOT_FOUND_HUB,
)

__all__ = [
    "REPOSITORY_NOT_FOUND",
    "TARGET_UNCONFIRMED",
    "hub_model_name",
    "hub_named_id",
    "is_gated",
    "is_repository_not_found",
    "model_not_found",
    "reads_as_path",
    "refuse_unconfirmed",
    "repo_page_url",
    "said_downgrade",
    "say_hub_failure",
]

#: The :attr:`~pitloom.extract.remote.errors.RemoteSourceError.code` of a
#: model the Hub knows no repository for (``input-not-found/hub``).
REPOSITORY_NOT_FOUND: Final = f"{ROUTE}.repository-not-found"

#: The same of a target spelt as an id that reads as a path, when the Hub
#: gave no usable answer (``input-not-found/hub``).
TARGET_UNCONFIRMED: Final = f"{ROUTE}.target-unconfirmed"

#: The HTTP clients ``huggingface_hub`` sends its API requests through.
_HTTP_CLIENTS: Final = ("httpx", "httpx2")

#: The API path of a repository, in a URL.
_REPOSITORY_API: Final = re.compile(r"/api/(models|datasets)/")


@contextmanager
def said_downgrade(log: logging.Logger) -> Iterator[None]:
    """Say, while one ``huggingface_hub`` API request runs, a redirect of it
    from ``https`` to ``http`` on *log*
    (:class:`~pitloom.extract._redirects.Redirects`),
    which its HTTP client follows itself: of the request about the repository
    alone, not of another the library sends then (a list it reads once a day),
    nor of another thread's in the same session."""
    # pylint: disable-next=import-outside-toplevel
    from huggingface_hub import get_session

    redirects = Redirects(log)
    thread = threading.get_ident()
    # Whether the last request seen is the repository's, or a redirect's of it.
    asked = False
    led = False

    def answered(response: Any) -> None:
        nonlocal asked, led
        if threading.get_ident() != thread:
            return
        url = str(response.request.url)
        asked = _REPOSITORY_API.search(url) is not None or (led and asked)
        led = response.has_redirect_location
        target = _joined(url, response.headers["Location"]) if led else None
        if asked and target is not None:
            redirects.followed(url, target, say_move=False)

    hooks = get_session().event_hooks["response"]
    hooks.append(answered)
    try:
        yield
    finally:
        hooks.remove(answered)


def _joined(url: str, location: str) -> str | None:
    """The URL *location*, of *url*'s redirect, names; ``None`` when it
    makes none (the client then fails)."""
    try:
        return urljoin(url, location)
    except ValueError as exc:
        reraise_internal(exc)
        return None


def repo_page_url(repo_id: str, repo_type: str = "model") -> str:
    """The page of the repository *repo_id* on the Hub the API asks
    (:func:`~pitloom.extract.remote._hub_files.hub_endpoint`), as a message
    writes it: ``<hub>/<repo>``, ``<hub>/datasets/<repo>`` for a dataset."""
    prefix = "datasets/" if repo_type == "dataset" else ""
    return shown_url(f"{hub_endpoint().rstrip('/')}/{prefix}{repo_id}")


def hub_named_id(repo_id: str, info: Mapping[str, Any]) -> str:
    """The id the Hub names the repository *repo_id* by: *info*'s ``id``
    (what ``model_info()`` answered, however *repo_id* was spelt: an id is
    case-insensitive, and a renamed or moved repository answers to its old
    id) when it is a model's repository id
    (:func:`~pitloom.core.hub_areas.is_hub_model_id`: an answer is a
    server's text, and a model id never starts with a name the Hub
    reserves); else *repo_id*, as with no answer (the request failed, or
    nothing was asked)."""
    named = info.get("id")
    return named if isinstance(named, str) and is_hub_model_id(named) else repo_id


def hub_model_name(repo_id: str, named: str) -> str:
    """The id a model asked for as *repo_id* is named by in the SBOM:
    *named* (:func:`hub_named_id`) when the two differ in letter case only
    (one id: :func:`~pitloom.core.hub_repo_id.hub_repo_key`), so one model
    has one name however its case is typed; else *repo_id* as given (an
    ``owner/name`` id: a one-part target is refused before any request). A
    model the Hub has moved to another owner or name (``org-a/llama`` is
    ``org-b/llama``) keeps the id given, never the new one. Its
    name, URL and ID registry key are then one whether or not the Hub
    answers (its document id and spdxIds follow the commit the Hub answers
    with)."""
    if hub_repo_key(named) == hub_repo_key(repo_id):
        return named
    return repo_id


def is_repository_not_found(exc: BaseException) -> bool:
    """Whether *exc*, raised by a ``huggingface_hub`` API request about one
    repository, says the Hub knows no repository by that id that the
    request could read: a ``RepositoryNotFoundError`` (a 404, or the 401 an
    anonymous request gets for a missing or a private repository alike),
    but not its subclass ``GatedRepoError`` (a gated repository is found);
    or an ``HFValidationError``, an id no repository can have (``a/b--c``),
    refused before any request. A mirror's 404 without the Hub's
    ``RepoNotFound`` code is no such answer."""
    # pylint: disable-next=import-outside-toplevel
    from huggingface_hub.errors import (
        GatedRepoError,
        HFValidationError,
        RepositoryNotFoundError,
    )

    if isinstance(exc, HFValidationError):
        return True
    return isinstance(exc, RepositoryNotFoundError) and not isinstance(
        exc, GatedRepoError
    )


def is_gated(exc: BaseException) -> bool:
    """Whether *exc*, raised by a ``huggingface_hub`` API request about one
    repository, says it is gated: the Hub holds it. A 403 alone does not: a
    proxy or a firewall can send one."""
    # pylint: disable-next=import-outside-toplevel
    from huggingface_hub.errors import GatedRepoError

    return isinstance(exc, GatedRepoError)


def model_not_found(model_id: str, *, as_id: bool) -> RemoteSourceError:
    """The error for the model *model_id* the Hub knows no repository for
    (:func:`is_repository_not_found`): :data:`REPOSITORY_NOT_FOUND`,
    ``input-not-found/hub``, naming its page on the Hub asked
    (:func:`repo_page_url`). *as_id*: the target was spelt as a model id,
    which is no local path either, and the line says so too."""
    url = repo_page_url(model_id)
    if as_id:
        return remote_error(
            REPOSITORY_NOT_FOUND,
            INPUT_NOT_FOUND_HUB,
            HUB_ID_NOT_FOUND_LINE,
            path=model_id,
            url=url,
        )
    return remote_error(
        REPOSITORY_NOT_FOUND, INPUT_NOT_FOUND_HUB, HUB_URL_NOT_FOUND_LINE, url=url
    )


def reads_as_path(model_id: str) -> bool:
    """Whether *model_id*, typed as a target, is as likely the path of a
    file that is not there: its name ends in a model file's suffix, or its
    owner is a directory here."""
    owner, _, name = model_id.partition("/")
    suffix = os.path.splitext(name)[1].lower()
    return suffix in model_file_suffixes() or os.path.isdir(owner)


def refuse_unconfirmed(model_id: str) -> None:
    """Refuse *model_id*, a target spelt as an id the Hub gave no usable
    answer about, when it reads as a path (:func:`reads_as_path`): a
    mistyped path must not become a model nobody confirmed.

    Raises:
        pitloom.extract.remote.errors.RemoteSourceError:
            :data:`TARGET_UNCONFIRMED`, ``input-not-found/hub``.
    """
    if not reads_as_path(model_id):
        return
    raise remote_error(
        TARGET_UNCONFIRMED,
        INPUT_NOT_FOUND_HUB,
        HUB_ID_UNCONFIRMED_LINE,
        path=model_id,
        url=f"{CANONICAL_PREFIX}{model_id}",
    )


def _client_errors(name: str) -> tuple[type[BaseException], ...]:
    """The exception class *name* of each HTTP client imported."""
    found: list[type[BaseException]] = []
    for client in _HTTP_CLIENTS:
        cls = getattr(sys.modules.get(client), name, None)
        if isinstance(cls, type) and issubclass(cls, BaseException):
            found.append(cls)
    return tuple(found)


def say_hub_failure(
    log: logging.Logger,
    exc: Exception,
    *,
    url: str,
    outcome: str,
    seconds: float,
) -> cm.SourceOutcome | None:
    """Say *exc*, what a Hub API request about the repository at *url*
    (:func:`repo_page_url`) raised, as one ``WARNING:`` ending in
    *outcome* (what is not recorded): ``offline-unusable`` under
    ``HF_HUB_OFFLINE``; ``download-timeout`` (*seconds*, the timeout the
    request was given) for a request that did not finish;
    ``access-denied`` for an HTTP 401 or 403;
    ``download-network-failed`` for another HTTP error status, a connection
    that failed or any other :class:`OSError`; else
    ``hub-response-invalid`` (an answer that is not JSON, or not of the
    API's shape). The text of *exc* holds the server's: it is masked, then
    written on one line.

    Returns:
        The source outcome of the request, for the element's provenance:
        ``failed``, past the time limit (``over-hub-timeout``), denied (an
        HTTP 401 or 403: ``access-denied``), an answer that is not of the
        API's shape (``source-malformed``) or any other network failure
        (``download-network-failed``); ``None`` under ``HF_HUB_OFFLINE``
        (no request was made, and no reason of the list fits yet).

    Raises:
        InternalError: *exc* is one, unchanged.
    """
    if isinstance(exc, InternalError):
        raise exc
    # pylint: disable-next=import-outside-toplevel
    from huggingface_hub.errors import HfHubHTTPError, OfflineModeIsEnabled

    level = logging.WARNING
    if isinstance(exc, OfflineModeIsEnabled):
        emit(log, OFFLINE_UNUSABLE, level, url=url, outcome=outcome)
        return None
    if isinstance(exc, (TimeoutError, *_client_errors("TimeoutException"))):
        shown = whole_seconds(seconds)
        emit(log, DOWNLOAD_TIMEOUT, level, url=url, duration=shown, outcome=outcome)
        return api_outcome(cm.REASON_OVER_HUB_TIMEOUT)
    if is_denied(exc):
        emit(log, ACCESS_DENIED, level, url=url, failure=exc, outcome=outcome)
        return api_outcome(cm.REASON_ACCESS_DENIED)
    if isinstance(
        exc,
        (
            HfHubHTTPError,
            OSError,
            *_client_errors("TransportError"),
            *_client_errors("TooManyRedirects"),
        ),
    ):
        emit(log, DOWNLOAD_FAILED, level, url=url, failure=exc, outcome=outcome)
        return api_outcome(cm.REASON_DOWNLOAD_NETWORK_FAILED)
    emit(log, HUB_RESPONSE_INVALID, level, url=url, failure=exc, outcome=outcome)
    return api_outcome(REASON_SOURCE_MALFORMED)
