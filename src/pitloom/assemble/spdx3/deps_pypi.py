# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""PyPI JSON API lookups for dependency enrichment.

See also: :mod:`pitloom.assemble.spdx3.deps`, which calls into this module
for whatever installed metadata doesn't cover.
"""

from __future__ import annotations

import contextlib
import functools
import http.client
import logging
from collections.abc import Callable, Iterable, Iterator
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Final, TypeAlias
from urllib.error import HTTPError

from packaging.utils import canonicalize_name

from pitloom.assemble.spdx3.deps_originator import dependency_licence_origin
from pitloom.core.bounded_calls import CallLimits, NoAnswerError, Silence, bounded_calls
from pitloom.core.internal_error import reraise_internal
from pitloom.core.locked_hash import HashCandidate
from pitloom.core.models import is_pypi_name
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.extract._core_metadata import license_cascade
from pitloom.extract._core_metadata_license import header_licences, stated_at
from pitloom.extract._dependency_licences import DependencyLicence
from pitloom.extract._extract_utils import fetch_json
from pitloom.extract._license import warn_unless_expression
from pitloom.extract._license_entries import stated_licence_entry
from pitloom.extract._redirects import RedirectUnread, lines_kept_in, say_or_keep
from pitloom.extract.dependency_authors import dependency_originator_pairs
from pitloom.extract.lock._hash_selection import select_sha256_hash
from pitloom.extract.remote.pypi_url import API_BASE, PYPI_JSON_API, pypi_json_url
from pitloom.messages import code_of, emit, url_text
from pitloom.messages.network import (
    DOWNLOAD_FAILED,
    DOWNLOAD_TIMEOUT,
    PYPI_NO_ANSWER,
    REDIRECT_UNREAD_WARNING_LINE,
    URL_REFUSED,
)

log = logging.getLogger(__name__)

# Best-effort PyPI JSON API fetch timeout: of each socket operation, for each
# address of the host tried; see _fetch_pypi_release_info.
_PYPI_TIMEOUT_SECONDS = 5.0

#: The most seconds one lookup may take in all: the host's name, every
#: address and the whole answer. Room for two addresses that do not answer
#: before one that does.
_PYPI_TOTAL_SECONDS = 20.0

# A `license` field this long is almost certainly a project pasting its
# entire LICENSE file into PyPI's free-text `license` metadata (a known,
# common anti-pattern) rather than a short identifier/expression -- treated
# as absent rather than polluting the license/copyright fields with it.
_PYPI_LICENSE_FIELD_MAX_LEN = 200

#: Where the record states each of its licences, the classifiers last.
_PYPI_LICENCE_LOCATIONS: Final = (
    "info.license_expression",
    "info.license",
    "info.classifiers",
)

# Cap on concurrent PyPI JSON API requests, so a project with hundreds of
# dependencies doesn't open hundreds of sockets at once.
_PYPI_MAX_CONCURRENT_FETCHES = 8

#: The lookups of one run (:func:`one_pypi_run`). After 8 in a row with no
#: answer, or 40 in all, PyPI is asked no more: a host that never answers costs
#: two rounds of lookups at most, one that answers now and then five and one
#: more, whatever the number of dependencies.
PYPI_LIMITS: Final = CallLimits(
    at_once=_PYPI_MAX_CONCURRENT_FETCHES,
    seconds=_PYPI_TOTAL_SECONDS,
    stop_after=8,
    stop_after_all=40,
)

#: A lookup: the canonical name and the version, ``None`` for the latest.
_Key: TypeAlias = "tuple[str, str | None]"


@dataclass
class _PypiRun:
    """What one run asked PyPI: the *infos* of each lookup that got an answer
    (``None`` for one that gave none), the *lost* ones without, and the
    *silence* so far."""

    infos: dict[_Key, dict[str, Any] | None] = field(default_factory=dict)
    lost: set[_Key] = field(default_factory=set)
    silence: Silence = field(default_factory=Silence)

    def say(self) -> None:
        """One ``WARNING:`` when PyPI was asked no more."""
        if self.silence.stopped_after:
            emit(
                log,
                PYPI_NO_ANSWER,
                logging.WARNING,
                url=API_BASE,
                limit=self.silence.stopped_after,
                number=len(self.lost),
            )


_shared_run: ContextVar[_PypiRun | None] = ContextVar("_shared_run", default=None)


@contextlib.contextmanager
def one_pypi_run() -> Iterator[None]:
    """Make the documents built in the block, on this thread, one run for
    PyPI (a batch of wheels): no lookup is made twice, the limits are of all of
    them together, and the ``WARNING:`` is said once, at the
    end. Without it each document is a run of its own."""
    run = _PypiRun()
    token = _shared_run.set(run)
    try:
        yield
    finally:
        _shared_run.reset(token)
        run.say()


def _extract_pypi_originator(
    info: dict[str, Any], package: str
) -> list[tuple[str | None, str | None]]:
    """Return a list of ``(name, email)`` tuples for the dependency
    *package*'s originator from a PyPI JSON API ``info`` object, or an
    empty list. Same author-then-maintainer precedence and reading as
    :func:`~pitloom.assemble.spdx3.deps_originator._resolve_author_or_maintainer`
    (:func:`~pitloom.extract.dependency_authors.dependency_originator_pairs`)."""
    return dependency_originator_pairs(
        package,
        (("author", "author_email"), ("maintainer", "maintainer_email")),
        lambda key: _text(info.get(key)),
    )


def _text(value: Any) -> str | None:
    """A JSON field as text: ``None`` unless a string."""
    return value if isinstance(value, str) else None


def _extract_pypi_license(info: dict[str, Any], package: str) -> DependencyLicence:
    """What a PyPI JSON API ``info`` object of the dependency *package*
    states of its licence; the licence is ``None`` when it states none.
    Prefers PEP 639 ``license_expression`` (one that is no SPDX expression
    is text, with a ``WARNING:``), then the legacy free-text
    ``license`` field (if implausibly long -- see
    :data:`_PYPI_LICENSE_FIELD_MAX_LEN` -- only read beside it), then an
    OSI/other ``License ::`` trove classifier, whose claim's ``Location``
    says so (``info.classifiers``).

    ``UNKNOWN``/``NOASSERTION`` (any case) is a placeholder, skipped while
    looking for a better value; when nothing better exists the first one seen
    is returned, so the record's "I do not know" is not lost. ``NONE`` is a
    statement and is returned as any other value.
    """
    # As recorded: the licence element builder normalises a text's ends.
    expression = _text(info.get("license_expression")) or None
    legacy = _text(info.get("license")) or None
    whole = legacy
    if legacy and len(legacy.strip()) > _PYPI_LICENSE_FIELD_MAX_LEN:
        legacy = None
    listed = info.get("classifiers")
    classifiers = listed if isinstance(listed, list) else []
    fields = [expression, legacy]
    index, licence = license_cascade(fields, classifiers)
    if index == 0:
        warn_unless_expression(licence, "license_expression")
    origin = dependency_licence_origin(PYPI_JSON_API, package)
    stated = header_licences(
        [expression, whole], classifiers, origin, _PYPI_LICENCE_LOCATIONS
    )
    if index is None:
        return DependencyLicence(None, stated_licence_entry(origin), stated)
    picked = stated_at(origin, index, _PYPI_LICENCE_LOCATIONS)
    return DependencyLicence(licence, stated_licence_entry(picked), stated)


def _got_no_answer(exc: ValueError) -> bool:
    """Whether *exc* (:func:`~pitloom.extract._extract_utils.fetch_json`)
    says the host gave no answer: a timeout, or a connection refused, dropped
    or never made (a certificate or a proxy that fails too). An HTTP status,
    an error one too, is an answer, and so is one that does not read, as a
    body cut short of its ``Content-Length`` is."""
    code = code_of(exc)
    if code == DOWNLOAD_TIMEOUT.code:
        return True
    cause = exc.__cause__
    return (
        code == DOWNLOAD_FAILED.code
        and isinstance(cause, (OSError, http.client.HTTPException))
        and not isinstance(cause, HTTPError)
    )


def _fetch_pypi_release_info(name: str, version: str | None) -> dict[str, Any] | None:
    """Best-effort fetch of PyPI JSON API release info for *name*, optionally
    pinned to *version* (the unversioned endpoint returns the latest
    release). Returns ``None`` for an answer that gives none -- an error
    status, a malformed response -- so this is always a
    silent, non-blocking enrichment layer, never a hard requirement. Only an
    answer refused (a redirect to ``ftp``) is a ``WARNING:``.

    Delegates the actual fetch to :func:`~pitloom.extract._extract_utils.
    fetch_json` (also used for Croissant metadata) rather than a second
    urlopen/json.loads implementation, so the scheme-restriction and
    HTTP-exception handling only need to be reviewed and gotten right once.
    The URL is :func:`~pitloom.extract.remote.pypi_url.pypi_json_url`'s, as
    the PyPI URL target's is: each segment quoted whole, a ``/`` too.

    Raises:
        pitloom.core.bounded_calls.NoAnswerError: PyPI gave no answer
            (:func:`_got_no_answer`).
    """
    url = pypi_json_url(name, version or None)
    try:
        return fetch_json(
            url,
            timeout=_PYPI_TIMEOUT_SECONDS,
            use="for the PyPI release metadata",
        )
    except RedirectUnread as exc:
        warn = functools.partial(emit, log, URL_REFUSED, logging.WARNING)
        shown = {"url": url_text(url), "target": url_text(exc.target)}
        say_or_keep(functools.partial(warn, line=REDIRECT_UNREAD_WARNING_LINE, **shown))
        return None
    except ValueError as exc:
        reraise_internal(exc)
        if _got_no_answer(exc):
            raise NoAnswerError from exc
        return None


def _extract_release_hash(release_info: dict[str, Any]) -> HashCandidate | None:
    """Return the SHA-256 digest, and the keys to it, of the release's wheel
    (preferred), else sdist, else any other artifact, from a PyPI JSON API
    response -- or ``None``.

    A release commonly ships several ``bdist_wheel`` entries (one per
    platform/ABI tag); picking one deterministically among artifacts of
    the same preference tier is
    :func:`~pitloom.extract.lock._hash_selection.select_sha256_hash`'s job --
    shared with every lock-file hash extractor so a package's selected
    hash follows the same tie-break rule regardless of source. The tiering
    itself is decided here via PyPI's own authoritative ``packagetype``
    field (``bdist_wheel`` > ``sdist`` > anything else), not the shared
    helper's filename-suffix heuristic (which lock files must fall back
    to, having no ``packagetype`` of their own) -- a wheel URL entry
    missing its ``filename`` would otherwise go undetected as a wheel.
    """
    wheel_candidates: list[HashCandidate] = []
    sdist_candidates: list[HashCandidate] = []
    other_candidates: list[HashCandidate] = []
    for place, url_entry in enumerate(release_info.get("urls") or []):
        if not isinstance(url_entry, dict):
            continue
        digests = url_entry.get("digests")
        if not isinstance(digests, dict):
            continue
        digest = digests.get("sha256")
        if not isinstance(digest, str):
            continue
        filename = url_entry.get("filename")
        candidate = HashCandidate(
            filename if isinstance(filename, str) else None,
            digest,
            ("urls", place, "digests", "sha256"),
        )
        packagetype = url_entry.get("packagetype")
        if packagetype == "bdist_wheel":
            wheel_candidates.append(candidate)
        elif packagetype == "sdist":
            sdist_candidates.append(candidate)
        else:
            other_candidates.append(candidate)
    return (
        select_sha256_hash(wheel_candidates)
        or select_sha256_hash(sdist_candidates)
        or select_sha256_hash(other_candidates)
    )


def _prefetch_pypi_release_infos(
    name_versions: Iterable[tuple[str, str]], *, limits: CallLimits | None = None
) -> dict[_Key, dict[str, Any] | None]:
    """Concurrently fetch PyPI JSON API release info for each distinct
    ``(canonicalize_name(name), version)`` pair, so N dependencies cost roughly
    one network round-trip's worth of wall time instead of N sequential ones (each
    with its own TCP+TLS handshake), within *limits*
    (default :data:`PYPI_LIMITS`;
    :func:`~pitloom.core.bounded_calls.bounded_calls`): once PyPI has given
    several lookups in a row, or many in all, no answer, it is asked no more,
    with one ``WARNING:`` a run (:func:`one_pypi_run`). A pair with no answer,
    or not asked for, has ``None``.

    ``version == "unknown"`` is normalised to ``None`` here, matching
    :func:`_fetch_pypi_release_info`'s own "no pin -> latest release"
    semantics -- so two dependencies that both have an unresolved version
    share a single fetch instead of one per occurrence. A name no PyPI
    project can have (a declaration that does not read) is not asked for. The
    lines about them are said in the order of name and version.
    """
    pairs: set[_Key] = {
        (str(canonicalize_name(name)), version if version != UNKNOWN_VERSION else None)
        for name, version in name_versions
        if is_pypi_name(name)
    }
    keys = sorted(pairs, key=lambda key: (key[0], key[1] or ""))
    shared = _shared_run.get()
    run = _PypiRun() if shared is None else shared
    new = [key for key in keys if key not in run.infos and key not in run.lost]
    _look_up(new, run, limits or PYPI_LIMITS)
    if shared is None:
        run.say()
    return {key: run.infos.get(key) for key in keys}


def _look_up(keys: list[_Key], run: _PypiRun, limits: CallLimits) -> None:
    """Ask PyPI about *keys*, noting in *run* what came of it."""
    kept: dict[_Key, list[Callable[[], object]]] = {key: [] for key in keys}

    def fetch(key: _Key) -> dict[str, Any] | None:
        with lines_kept_in(kept[key]):
            return _fetch_pypi_release_info(*key)

    found = bounded_calls(keys, fetch, limits, run.silence)
    for key in keys:
        error = found.errors.get(key)
        if error is not None:
            reraise_internal(error)
            if not isinstance(error, Exception):
                raise error
        # A copy: a lookup past its limit may still add one.
        for say in tuple(kept[key]):
            say()
        if key in found.answers or error is not None:
            run.infos[key] = found.answers.get(key)
        else:
            run.lost.add(key)
