# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The authors file a dependency's contributor group points to ("and
others, see AUTHORS"): where it is, and its text when it was fetched in
this run.

The text is fetched from the repository host (``github.com``,
``gitlab.com``) at ``HEAD`` unless the run is offline, the content type is
guessed by extension, or it is a GitLab URL that is not ``http(s)`` or a
GitHub one with a user or a port. What happened is
recorded, never assumed: a text fetched gets a ``read`` claim
(:func:`authors_file_claim`); a fetch that failed gets a ``failed``
outcome (``access-denied`` for HTTP 401 or 403, ``download-timeout``,
else ``download-network-failed``, an HTML page included), a redirect that
leaves the file a ``refused`` one (``address-refused``), each said as a
``WARNING:`` by the fetch; a file not asked for, its host having given no
answer (:func:`one_authors_run`), is a failed fetch too, one ``WARNING:`` for
all; a file the host does not have (HTTP 404 or 410)
is absent data, ``unavailable``, and an empty one states nothing: neither
gets a record; a text Pitloom composes in its place gets no entry (the
composed sentence is Pitloom's, with no source).

See also: :mod:`pitloom.assemble.spdx3.deps_originator`, the one caller,
and :mod:`pitloom.extract.remote.authors_file`, the fetch.
"""

from __future__ import annotations

import codecs
import contextlib
import functools
import logging
from collections.abc import Iterator
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Final, NamedTuple
from urllib.parse import urlparse

from pitloom.core import claim as cm
from pitloom.core.bounded_calls import Silence
from pitloom.core.content_type_failures import ContentTypeFailures
from pitloom.core.internal_error import reraise_internal
from pitloom.core.untrusted_text import (
    escape_display_controls,
    escape_lone_surrogates,
)
from pitloom.core.url_masking import sanitize_url
from pitloom.extract._file_headers import guess_content_type, require_magika_available
from pitloom.extract.remote.authors_file import RAW_BASES, fetch_authors_text
from pitloom.messages import emit
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.network import AUTHORS_NO_ANSWER_LINE, DOWNLOAD_FAILED

__all__ = [
    "AUTHORS_FILE_CAP",
    "Attribution",
    "AuthorsFile",
    "attribution",
    "authors_file_in_run",
    "authors_file_claim",
    "authors_file_outcome",
    "one_authors_run",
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
    *failure* reason of a fetch that was tried and failed, or refused."""

    locator: str
    content_type: str | None
    text: str | None
    cut: bool = False
    failure: str | None = None


class Attribution(NamedTuple):
    """A dependency's attribution *text*, with the *claim* of a text read
    from a file (``None``: composed by Pitloom, no entry) and the *outcome*
    of a fetch that failed or was refused (``None``: none was)."""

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
    for *reason*, or was refused (``address-refused``)."""
    refused = reason == cm.REASON_ADDRESS_REFUSED
    return cm.SourceOutcome(
        source=_source(filename, repo_url),
        outcome=cm.OUTCOME_REFUSED if refused else cm.OUTCOME_FAILED,
        reason=reason,
    )


class _Hosted(NamedTuple):
    """Where a file of a repository of a known host is: the *page* that
    shows it, the *host* and the *project_path* it is fetched by, and
    whether it is fetched (*fetchable*)."""

    page: str
    host: str
    project_path: str
    fetchable: bool


def _hosted(base_url: str, filename: str) -> _Hosted | None:
    """Where *filename* of the repository *base_url* is on a known host,
    else ``None`` (a text that is no URL too). The page is a web page: of a
    ``git`` or ``ssh`` URL, the ``https`` one, without its user and port."""
    try:
        parsed = urlparse(base_url)
        web = parsed.scheme.lower() in ("http", "https")
        host = parsed.netloc.lower()
        fetchable = host == "github.com" or base_url.startswith(("http://", "https://"))
        # Of ``ssh://git@host:group/repo`` the port is no number: no page.
        if not web and (parsed.port is None or parsed.port):
            host = parsed.hostname or ""
    except ValueError as exc:
        reraise_internal(exc)
        return None
    path_parts = [p for p in parsed.path.split("/") if p]
    if len(path_parts) < 2:
        return None
    if not web:
        base_url = f"https://{host}/{'/'.join(path_parts)}"
    if host == "github.com":
        page = f"{base_url}/blob/{_BRANCH}/{filename}"
        return _Hosted(page, host, "/".join(path_parts[:2]), fetchable)
    if host == "gitlab.com":
        page = f"{base_url}/-/blob/{_BRANCH}/{filename}"
        return _Hosted(page, host, "/".join(path_parts), fetchable)
    return None


@dataclass
class _HostRun:
    """What one run asked one host: the *silence* so far, and the pages
    of the files *left* unasked once it was stopped."""

    silence: Silence = field(default_factory=Silence)
    left: set[str] = field(default_factory=set)


@dataclass
class _Run:
    """The hosts one run asked, and the files ``magika`` failed on."""

    hosts: dict[str, _HostRun] = field(default_factory=dict)
    failures: ContentTypeFailures = field(default_factory=ContentTypeFailures)


#: The run on this thread (``None``: no run, so no fetch counts another).
_run: ContextVar[_Run | None] = ContextVar("_run", default=None)


@contextlib.contextmanager
def one_authors_run() -> Iterator[None]:
    """Make the documents built in the block, on this thread, one run for the
    hosts of authors files: one that gives no answer to a few fetches is asked
    for no other file, said once at the end, as a ``WARNING:``. A block
    inside another is part of that one's run."""
    if _run.get() is not None:
        yield
        return
    run = _Run()
    token = _run.set(run)
    try:
        yield
    finally:
        _run.reset(token)
        run.failures.say()
        for host, asked in sorted(run.hosts.items()):
            if asked.left:
                emit(
                    log,
                    DOWNLOAD_FAILED,
                    logging.WARNING,
                    line=AUTHORS_NO_ANSWER_LINE,
                    url=RAW_BASES[host],
                    limit=asked.silence.stopped_after,
                    number=len(asked.left),
                )


class _NotAskedError(Exception):
    """The host is asked for no other file in this run. Raised, not returned:
    a later run may ask, so the cache of
    :func:`resolve_remote_authors_file` must not keep it."""


def authors_file_in_run(
    repo_url: str, filename: str, offline: bool, content_type_detector: str
) -> AuthorsFile:
    """:func:`resolve_remote_authors_file`, or a failed fetch for a file not
    asked for (:func:`one_authors_run`)."""
    try:
        return resolve_remote_authors_file(
            repo_url, filename, offline, content_type_detector
        )
    except _NotAskedError:
        # Not through the cache: it would push out a file that was read.
        unread: AuthorsFile = resolve_remote_authors_file.__wrapped__(
            repo_url, filename, True, content_type_detector
        )
        return unread._replace(failure=cm.REASON_DOWNLOAD_NETWORK_FAILED)


@functools.lru_cache(maxsize=256)
def resolve_remote_authors_file(
    repo_url: str,
    filename: str,
    offline: bool,
    content_type_detector: str,
) -> AuthorsFile:
    """The authors file *filename* of the repository *repo_url*, fetched
    unless *offline*, *content_type_detector* is ``extension`` or it is a
    GitLab URL that is not ``http(s)``, or a GitHub one with a user or port.

    Raises:
        _NotAskedError: The host is asked no more in this run.
        pitloom.messages.CodedImportError: *content_type_detector* is
            ``magika``, which is missing or cannot start.
    """
    base_url = repo_url[:-4] if repo_url.endswith(".git") else repo_url
    base_url = base_url.rstrip("/")
    hosted = _hosted(base_url, filename)
    if hosted is None:
        return AuthorsFile(base_url, None, None)
    by_extension, _ = guess_content_type(b"", filename, method="extension")

    if offline or content_type_detector == "extension" or not hosted.fetchable:
        return AuthorsFile(hosted.page, by_extension, None)
    if content_type_detector == "magika":
        require_magika_available()

    run = _run.get()
    asked = _HostRun() if run is None else run.hosts.setdefault(hosted.host, _HostRun())
    if asked.silence.stopped_after:
        asked.left.add(hosted.page)
        raise _NotAskedError
    content, cut, failure = fetch_authors_text(
        hosted.host, hosted.project_path, filename, AUTHORS_FILE_CAP, asked.silence
    )
    if content is None:
        return AuthorsFile(hosted.page, by_extension, None, failure=failure)
    ctype, _ = guess_content_type(
        content,
        filename,
        method=content_type_detector,
        failures=None if run is None else run.failures,
        named=hosted.page,
    )
    return AuthorsFile(hosted.page, ctype, _decoded(content, cut), cut)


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
