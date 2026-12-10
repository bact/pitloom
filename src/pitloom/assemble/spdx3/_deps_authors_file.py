# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The authors file a dependency's contributor group points to ("and
others, see AUTHORS"): where it is, and its text when it was fetched in
this run.

The text is fetched from the repository host (``github.com``,
``gitlab.com``) at ``HEAD`` unless the run is offline, the content type is
guessed by extension, or the URL is not ``http(s)``. What happened is
recorded, never assumed: a text fetched gets a ``read`` claim
(:func:`authors_file_claim`); a fetch that failed gets a ``failed``
outcome (``access-denied`` for HTTP 401 or 403, ``download-timeout``,
else ``download-network-failed``); a file the host does not have (HTTP
404) is absent data, ``unavailable``, and gets no record; a text Pitloom
composes in its place gets no entry (the composed sentence is Pitloom's,
with no source).

See also: :mod:`pitloom.assemble.spdx3.deps_originator`, the one caller.
"""

from __future__ import annotations

import codecs
import functools
import http.client
import logging
import urllib.request
from typing import Final, NamedTuple
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse

from pitloom.core import claim as cm
from pitloom.core.http_status import DENIED_STATUSES, NOT_FOUND
from pitloom.core.internal_error import reraise_internal
from pitloom.core.untrusted_text import (
    escape_display_controls,
    escape_lone_surrogates,
)
from pitloom.core.url_masking import sanitize_url
from pitloom.extract._extract_utils import close_http_error
from pitloom.extract._file_headers import guess_content_type
from pitloom.messages.files import Cap, warn_over_cap

__all__ = [
    "AUTHORS_FILE_CAP",
    "Attribution",
    "AuthorsFile",
    "attribution",
    "authors_file_claim",
    "authors_file_outcome",
    "resolve_remote_authors_file",
]

#: The most bytes of an authors file kept; a longer file is cut.
AUTHORS_FILE_CAP: Final = 64 * 1024
#: :data:`AUTHORS_FILE_CAP` as the ``over-cap`` line names it.
_AUTHORS_CAP: Final = Cap(AUTHORS_FILE_CAP, "byte", "authors-file")
log = logging.getLogger(__name__)
_FIELD: Final = "attribution_text"
_BRANCH: Final = "HEAD"
#: A line break or TAB in the sentence, written as ``\\uXXXX`` as the
#: display controls are. The sentence is attribution text, not a value of
#: a provenance string: a ``|`` and a backslash stay as they are there, so
#: :func:`pitloom.core.provenance.sanitize_provenance_text` (which escapes
#: both) does not serve it, and no shared helper escapes a TAB.
_SENTENCE_ESCAPES: Final = str.maketrans(
    {"\n": "\\u000a", "\r": "\\u000d", "\t": "\\u0009"}
)


class AuthorsFile(NamedTuple):
    """An authors file of a repository: its *locator* (a page of the
    host, else the repository URL), its *content_type* (``None``: not
    known), its *text* when fetched in this run (``None``: not fetched),
    whether that text was *cut* at :data:`AUTHORS_FILE_CAP`, and the
    *failure* reason of a fetch that was tried and failed."""

    locator: str
    content_type: str | None
    text: str | None
    cut: bool = False
    failure: str | None = None


class Attribution(NamedTuple):
    """A dependency's attribution *text*, with the *claim* of a text read
    from a file (``None``: composed by Pitloom, no entry) and the *outcome*
    of a fetch that failed (``None``: none failed)."""

    text: str
    claim: cm.Claim | None = None
    outcome: cm.SourceOutcome | None = None


def _source(filename: str, repo_url: str) -> cm.SourceRef:
    return cm.SourceRef(label=filename, kind=cm.KIND_REPOSITORY, container=repo_url)


def authors_file_claim(filename: str, repo_url: str, cut: bool) -> cm.Claim:
    """The claim that the file *filename* of the repository *repo_url*,
    read at its default branch, states the attribution text: the
    originator's, ``declared``, read; ``Change: cut`` when only its start
    is kept."""
    return cm.Claim(
        field=_FIELD,
        source=_source(filename, repo_url),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        change=cm.ChangeSteps(kinds=(cm.CHANGE_CUT,)) if cut else None,
        rule=cm.RULE_DEFAULT_BRANCH,
    )


def authors_file_outcome(filename: str, repo_url: str, reason: str) -> cm.SourceOutcome:
    """The outcome of a fetch of *filename* from *repo_url* that failed
    for *reason*."""
    return cm.SourceOutcome(
        source=_source(filename, repo_url),
        outcome=cm.OUTCOME_FAILED,
        reason=reason,
    )


def _failure_reason(exc: BaseException) -> str | None:
    """Why a fetch failed: ``None`` for an HTTP 404 (the file is absent,
    not a failure), ``access-denied`` for a 401 or 403, ``download-timeout``
    for a fetch past its time, else ``download-network-failed``."""
    if isinstance(exc, HTTPError):
        if exc.code == NOT_FOUND:
            return None
        if exc.code in DENIED_STATUSES:
            return cm.REASON_ACCESS_DENIED
    cause = exc.reason if isinstance(exc, URLError) else exc
    if isinstance(cause, TimeoutError):
        return cm.REASON_DOWNLOAD_TIMEOUT
    return cm.REASON_DOWNLOAD_NETWORK_FAILED


def _host_urls(base_url: str, filename: str) -> tuple[str, str] | None:
    """The page and the raw URL of *filename* on a known host, else
    ``None``."""
    parsed = urlparse(base_url)
    host = parsed.netloc.lower()
    path_parts = [p for p in parsed.path.split("/") if p]
    if len(path_parts) < 2:
        return None
    if host == "github.com":
        return (
            f"{base_url}/blob/{_BRANCH}/{filename}",
            f"https://raw.githubusercontent.com/{path_parts[0]}/"
            f"{path_parts[1]}/{_BRANCH}/{filename}",
        )
    if host == "gitlab.com":
        return (
            f"{base_url}/-/blob/{_BRANCH}/{filename}",
            f"{base_url}/-/raw/{_BRANCH}/{filename}",
        )
    return None


@functools.lru_cache(maxsize=256)
def resolve_remote_authors_file(
    repo_url: str,
    filename: str,
    offline: bool,
    content_type_detector: str,
) -> AuthorsFile:
    """The authors file *filename* of the repository *repo_url*, fetched
    unless *offline*, *content_type_detector* is ``extension`` or the
    host's URL is not ``http(s)``."""
    base_url = repo_url[:-4] if repo_url.endswith(".git") else repo_url
    base_url = base_url.rstrip("/")
    urls = _host_urls(base_url, filename)
    if urls is None:
        return AuthorsFile(base_url, None, None)
    locator, raw_url = urls
    by_extension, _ = guess_content_type(b"", filename, method="extension")

    # A host of another scheme (an ssh:// GitLab URL) is not fetched.
    fetchable = raw_url.startswith(("http://", "https://"))
    if offline or content_type_detector == "extension" or not fetchable:
        return AuthorsFile(locator, by_extension, None)

    content, failure = _fetch(raw_url)
    if content is None:
        return AuthorsFile(locator, by_extension, None, failure=failure)
    cut = len(content) > AUTHORS_FILE_CAP
    content = content[:AUTHORS_FILE_CAP]
    ctype, _ = guess_content_type(content, filename, method=content_type_detector)
    return AuthorsFile(locator, ctype, _decoded(content, cut), cut)


def _fetch(raw_url: str) -> tuple[bytes | None, str | None]:
    """The bytes of *raw_url*, up to one past the cap, else ``None`` and
    why (:func:`_failure_reason`; ``download-network-failed`` for an
    answer cut short, :func:`_cut_short`)."""
    try:
        req = urllib.request.Request(raw_url, headers={"User-Agent": "pitloom"})
        with urllib.request.urlopen(req, timeout=5) as res:  # nosec B310
            content = res.read(AUTHORS_FILE_CAP + 1)
            short = _cut_short(content, getattr(res, "length", None))
    except (URLError, http.client.HTTPException, OSError, ValueError) as exc:
        reraise_internal(exc)
        close_http_error(exc)
        return None, _failure_reason(exc)
    if short:
        return None, cm.REASON_DOWNLOAD_NETWORK_FAILED
    return content, None


def _cut_short(content: bytes, left: object) -> bool:
    """Whether the answer ended before the length it declared: *left*, the
    bytes ``http.client`` still expects after the read (``None``: no length
    declared), is over 0 while *content* is within the cap. A read with a
    size raises nothing for a body cut short (``http.client.HTTPResponse.read``),
    so this is the one sign of it. The declared length only detects this:
    it never sets the size read."""
    return isinstance(left, int) and left > 0 and len(content) <= AUTHORS_FILE_CAP


def _decoded(content: bytes, cut: bool) -> str:
    """*content* as UTF-8, a byte that is not written as U+FFFD; of a
    *cut* text, a character the cut split is dropped whole, not replaced."""
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    return decoder.decode(content, final=not cut)


def attribution(
    repo_url: str, filename: str, found: AuthorsFile, package: str | None = None
) -> Attribution:
    """The attribution text of a contributor group whose authors are in
    *filename* of *repo_url*, *found* as given: the fetched text with its
    claim; else the sentence Pitloom composes, with the outcome of a fetch
    that failed; a text cut at :data:`AUTHORS_FILE_CAP` says so once, by
    the dependency *package* and *filename* (``over-cap``). *repo_url* is
    written with its credentials masked and its
    display controls escaped, in the sentence, the claim and the outcome
    alike, and a line break, TAB or lone surrogate in the sentence as
    ``\\uXXXX``: the text is Pitloom's, not the source's."""
    shown = escape_display_controls(sanitize_url(repo_url))
    in_sentence = escape_lone_surrogates(shown).translate(_SENTENCE_ESCAPES)
    if found.cut:
        kept = f"the first {AUTHORS_FILE_CAP} bytes kept"
        warn_over_cap(log, _AUTHORS_CAP, filename, kept, once=True, package=package)
    if found.text:
        claim = authors_file_claim(filename, shown, found.cut)
        return Attribution(found.text, claim=claim)
    outcome = None
    if found.failure is not None:
        outcome = authors_file_outcome(filename, shown, found.failure)
    return Attribution(
        "Attribution: This package includes contributions from additional "
        f"authors detailed in the {filename} file at {in_sentence}.",
        outcome=outcome,
    )
