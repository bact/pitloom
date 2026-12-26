# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fetch of a dependency's authors file: only the file itself is taken.

A 404 and an empty body are silent; a redirect that leaves the file's path
is refused before it is followed; an HTML page is never the text; any
failure is one coded ``WARNING:`` (ruled 2026-12-23). The host is a local
server (``loopback``), standing in for GitLab or GitHub's raw host.

See also: tests/assemble/test_deps_attribution_text.py (what the document
says of each case), test_pypi_http_fetch.py (the client).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator

import pytest

from pitloom.assemble.spdx3._deps_authors_file import (
    AUTHORS_FILE_CAP,
    AuthorsFile,
    attribution,
    resolve_remote_authors_file,
)
from pitloom.core import claim as cm
from pitloom.extract.remote import _http_fetch, authors_file
from pitloom.extract.remote._http_fetch import MAX_REDIRECTS
from pitloom.extract.remote.authors_file import (
    AuthorsText,
    fetch_authors_text,
    raw_file_url,
)
from tests._fake_opener import answer, fake_opener, http_error
from tests._fake_pypi_server import FakePypi, Route, redirect, serving

pytestmark = [pytest.mark.loopback, pytest.mark.platform]

_PATH = "/o/r/-/raw/HEAD/AUTHORS"
_NEW_PATH = "/new/group/r/-/raw/HEAD/AUTHORS"
_TEXT = b"Jane Doe\n"
_FAILED = "download-network-failed"
_UNSAFE = "url-unsafe"


@pytest.fixture(autouse=True)
def _fresh_cache() -> Iterator[None]:
    """The fetch is memoised per process: clear it around each test."""
    resolve_remote_authors_file.cache_clear()
    yield
    resolve_remote_authors_file.cache_clear()


@pytest.fixture(name="host")
def _host(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakePypi]:
    """A local server in place of ``gitlab.com`` and GitHub's raw host."""
    monkeypatch.setattr(_http_fetch, "ALLOWED_SCHEMES", frozenset({"http", "https"}))
    with serving() as fake:
        for known in authors_file.RAW_BASES:
            monkeypatch.setitem(authors_file.RAW_BASES, known, fake.base)
        yield fake


def _fetch(limit: int = 100) -> AuthorsText:
    return fetch_authors_text("gitlab.com", "o/r", "AUTHORS", limit)


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    """The code and line of each ``WARNING`` or worse."""
    return [
        (getattr(r, "pitloom_code", ""), r.getMessage())
        for r in caplog.records
        if r.levelno >= logging.WARNING
    ]


@pytest.mark.parametrize(
    ("host", "url"),
    [
        ("github.com", "https://raw.githubusercontent.com/o/r/HEAD/AUTHORS"),
        ("gitlab.com", "https://gitlab.com/o/r/-/raw/HEAD/AUTHORS"),
    ],
)
def test_the_url_of_each_host(host: str, url: str) -> None:
    assert raw_file_url(host, "/o/r/", "AUTHORS") == url


@pytest.mark.parametrize(
    ("body", "limit", "found"),
    [
        (_TEXT, 100, AuthorsText(_TEXT)),
        (_TEXT, len(_TEXT), AuthorsText(_TEXT)),
        (_TEXT, len(_TEXT) - 1, AuthorsText(_TEXT[:-1], cut=True)),
        (b"", 100, AuthorsText(b"")),
        # HTML that is not the page: a mention, another tag.
        (b"See <html> below", 100, AuthorsText(b"See <html> below")),
        (b"<htmlish@example.org>", 100, AuthorsText(b"<htmlish@example.org>")),
        (b"<html-list@w3.org>", 100, AuthorsText(b"<html-list@w3.org>")),
        (b"<!-- people -->\nJane", 100, AuthorsText(b"<!-- people -->\nJane")),
        (b"<!-- never closed", 100, AuthorsText(b"<!-- never closed")),
    ],
    ids=[
        "short",
        "at-limit",
        "cut",
        "empty",
        "mention",
        "address",
        "list",
        "comment",
        "open",
    ],
)
def test_the_file_is_read_silently(
    host: FakePypi,
    body: bytes,
    limit: int,
    found: AuthorsText,
    caplog: pytest.LogCaptureFixture,
) -> None:
    host.routes[_PATH] = Route(body=body)
    assert _fetch(limit) == found
    assert not _said(caplog)


@pytest.mark.parametrize("status", [404, 410])
def test_an_absent_file_is_silent_whatever_its_page(
    host: FakePypi, status: int, caplog: pytest.LogCaptureFixture
) -> None:
    """GitLab answers a missing file with an HTML page and a 404."""
    host.routes[_PATH] = Route(
        status=status, body=b"<html>", headers=(("Content-Type", "text/html"),)
    )
    assert _fetch() == AuthorsText(None)
    assert not _said(caplog)


def test_a_redirect_that_leaves_the_file_is_refused_unasked(
    host: FakePypi, caplog: pytest.LogCaptureFixture
) -> None:
    """A private GitLab project: its sign-in page is never requested."""
    host.routes[_PATH] = redirect("/users/sign_in")
    host.routes["/users/sign_in"] = Route(body=_TEXT)
    assert _fetch() == AuthorsText(None, failure=cm.REASON_ADDRESS_REFUSED)
    assert host.seen == [_PATH]
    ((code, line),) = _said(caplog)
    assert code == _UNSAFE
    assert line == (
        f"URL={host.base}{_PATH}: redirects to {host.base}/users/sign_in; not "
        "followed (it is not the file asked for); no attribution text read from it"
    )


def test_a_redirect_to_another_host_is_refused(
    host: FakePypi, caplog: pytest.LogCaptureFixture
) -> None:
    """The same path elsewhere is not the host's file; a password in the
    redirect's URL is not printed."""
    host.routes[_PATH] = redirect(f"https://u:s3cret@evil.example{_PATH}")
    assert _fetch() == AuthorsText(None, failure=cm.REASON_ADDRESS_REFUSED)
    ((code, line),) = _said(caplog)
    assert code == _UNSAFE
    assert "s3cret" not in line


@pytest.mark.parametrize("target", ["//[x", "http://[", "http://127.0.0.1]/a"])
def test_a_redirect_to_no_url_is_refused(
    host: FakePypi, target: str, caplog: pytest.LogCaptureFixture
) -> None:
    host.routes[_PATH] = redirect(target)
    assert _fetch() == AuthorsText(None, failure=cm.REASON_ADDRESS_REFUSED)
    ((code, line),) = _said(caplog)
    assert code == _UNSAFE
    assert "not followed (it is not a valid URL)" in line


@pytest.mark.parametrize("spelt", [_NEW_PATH, _NEW_PATH.replace("AUTH", "%41UTH")])
def test_a_renamed_projects_redirect_is_followed(
    host: FakePypi, spelt: str, caplog: pytest.LogCaptureFixture
) -> None:
    host.routes[_PATH] = redirect(spelt, 301)
    host.routes[spelt] = Route(body=_TEXT)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert _fetch() == AuthorsText(_TEXT)
    assert host.seen == [_PATH, spelt]
    assert [getattr(r, "pitloom_code", "") for r in caplog.records] == ["url-moved"]


def test_a_redirect_loop_ends(host: FakePypi, caplog: pytest.LogCaptureFixture) -> None:
    host.routes[_PATH] = redirect(_PATH)
    assert _fetch() == AuthorsText(None, failure=cm.REASON_DOWNLOAD_NETWORK_FAILED)
    assert len(host.seen) == MAX_REDIRECTS + 1
    assert [code for code, _ in _said(caplog)] == [_UNSAFE]


_PAGE = b"<html><body>Sign in</body></html>"


@pytest.mark.parametrize(
    ("content_type", "body"),
    [
        ("text/html", b"Jane Doe"),
        ("Text/HTML; charset=utf-8", b"Jane Doe"),
        ("application/xhtml+xml", b"Jane Doe"),
        ("text/plain", _PAGE),
        ("text/plain", b"\n <!DOCTYPE  html>"),
        ("text/plain", b"<head><title>Sign in</title>"),
        ("text/plain", b"\xef\xbb\xbf<!doctype html>"),
        ("text/plain", b"<?xml version='1.0'?>\n<!-- a\n<b> --><HTML lang='en'>"),
    ],
    ids=[
        "type",
        "type-parameter",
        "xhtml",
        "tag",
        "doctype",
        "head",
        "bom",
        "after-comment",
    ],
)
def test_an_html_page_is_never_the_text(
    host: FakePypi, content_type: str, body: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    host.routes[_PATH] = Route(body=body, headers=(("Content-Type", content_type),))
    assert _fetch() == AuthorsText(None, failure=cm.REASON_DOWNLOAD_NETWORK_FAILED)
    ((code, line),) = _said(caplog)
    assert code == _FAILED
    assert "the answer is an HTML page, not the file" in line
    assert line.endswith("; no attribution text read from it")


@pytest.mark.parametrize(
    ("route", "reason"),
    [
        (Route(status=401), cm.REASON_ACCESS_DENIED),
        (Route(status=403), cm.REASON_ACCESS_DENIED),
        (Route(status=500), cm.REASON_DOWNLOAD_NETWORK_FAILED),
        (Route(status=429, reason="a\x1b[31m"), cm.REASON_DOWNLOAD_NETWORK_FAILED),
        (Route(body=_TEXT, length=1000), cm.REASON_DOWNLOAD_NETWORK_FAILED),
    ],
    ids=["http-401", "http-403", "http-500", "hostile-reason", "body-cut-short"],
)
def test_a_failed_fetch_is_one_coded_warning(
    host: FakePypi, route: Route, reason: str, caplog: pytest.LogCaptureFixture
) -> None:
    host.routes[_PATH] = route
    assert _fetch() == AuthorsText(None, failure=reason)
    ((code, line),) = _said(caplog)
    denied = reason == cm.REASON_ACCESS_DENIED
    assert code == ("access-denied" if denied else _FAILED)
    assert "\n" not in line and "\x1b" not in line


@pytest.mark.parametrize("digits", [21, 4300])
def test_a_length_past_any_file_is_not_a_declared_length(
    host: FakePypi, digits: int, caplog: pytest.LogCaptureFixture
) -> None:
    nines = (("Content-Length", "9" * digits),)
    host.routes[_PATH] = Route(body=_TEXT, headers=nines, length=-1)
    assert _fetch() == AuthorsText(_TEXT)
    assert not _said(caplog)


def test_a_length_python_refuses_to_read_is_no_crash(
    host: FakePypi, caplog: pytest.LogCaptureFixture
) -> None:
    """Python refuses to read a text of 4,301 digits as a number. Its HTTP
    client ignores such a length or, from some 3.14 release, fails on it:
    the text is read, or the failure is said once."""
    nines = (("Content-Length", "9" * 5000),)
    host.routes[_PATH] = Route(body=_TEXT, headers=nines, length=-1)
    found, codes = _fetch(), [code for code, _ in _said(caplog)]
    failed = AuthorsText(None, failure=cm.REASON_DOWNLOAD_NETWORK_FAILED)
    assert (found, codes) in [(AuthorsText(_TEXT), []), (failed, [_FAILED])]


def test_a_declared_length_never_sets_what_is_read(host: FakePypi) -> None:
    """Past the limit the file is cut, whatever length was declared."""
    host.routes[_PATH] = Route(body=b"a" * 101, length=200)
    assert _fetch() == AuthorsText(b"a" * 100, cut=True)


def test_a_slow_answer_ends_at_the_deadline(
    host: FakePypi, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(authors_file, "DEADLINE_SECONDS", 0.3)
    host.routes[_PATH] = Route(body=b"a" * 100, drip=0.1)
    assert _fetch() == AuthorsText(None, failure=cm.REASON_DOWNLOAD_TIMEOUT)
    assert [code for code, _ in _said(caplog)] == ["download-timeout"]


def test_a_dependency_asks_and_warns_once(
    host: FakePypi, caplog: pytest.LogCaptureFixture
) -> None:
    """The whole route: a refused redirect composes the sentence, records a
    ``refused`` outcome and guesses the content type by extension; a second
    dependency of the same repository asks and says nothing more."""
    host.routes["/o/r/-/raw/HEAD/AUTHORS.txt"] = redirect("/users/sign_in")
    repo = "http://gitlab.com/o/r.git"
    found = [
        resolve_remote_authors_file(repo, "AUTHORS.txt", False, "auto")
        for _ in range(2)
    ][-1]
    page = "http://gitlab.com/o/r/-/blob/HEAD/AUTHORS.txt"
    refused = cm.REASON_ADDRESS_REFUSED
    assert found == AuthorsFile(page, "text/plain", None, False, refused)
    assert len(host.seen) == len(_said(caplog)) == 1
    outcome = attribution(repo, "AUTHORS.txt", found).outcome
    assert outcome is not None and not cm.outcome_problems(outcome)
    assert (outcome.outcome, outcome.reason) == (cm.OUTCOME_REFUSED, refused)


@pytest.mark.parametrize(
    ("repo", "url"),
    [
        ("https://github.com/o/r/tree/main", "https://raw.githubusercontent.com/o/r"),
        ("http://gitlab.com/g/sub/r", "https://gitlab.com/g/sub/r/-/raw"),
        ("https://gitlab.com/g/r?tab=x", "https://gitlab.com/g/r/-/raw"),
    ],
    ids=["github", "http-gitlab", "query"],
)
def test_the_request_is_https_and_names_the_project(
    repo: str, url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    opener = fake_opener(monkeypatch, lambda _url: answer(_TEXT))
    found = resolve_remote_authors_file(repo, "AUTHORS", False, "auto")
    assert opener.urls == [f"{url}/HEAD/AUTHORS"]
    assert found.text == _TEXT.decode()


def test_the_fakes_status_is_the_clients(monkeypatch: pytest.MonkeyPatch) -> None:
    """The replaced opener raises a status as the real one does, a redirect
    with no ``Location`` included."""

    def moved(_url: str) -> object:
        raise http_error(302)

    fake_opener(monkeypatch, moved)  # type: ignore[arg-type]
    assert _fetch(AUTHORS_FILE_CAP).failure == cm.REASON_DOWNLOAD_NETWORK_FAILED


@pytest.mark.parametrize(
    "repo, page",
    [
        ("git://github.com/o/r.git", "https://github.com/o/r/blob/HEAD/AUTHORS"),
        ("ssh://github.com/o/r", "https://github.com/o/r/blob/HEAD/AUTHORS"),
        ("SSH://gitlab.com/g/s/r", "https://gitlab.com/g/s/r/-/blob/HEAD/AUTHORS"),
        ("http://github.com/o/r", "http://github.com/o/r/blob/HEAD/AUTHORS"),
        ("ssh://git@github.com/o/r.git", "https://github.com/o/r/blob/HEAD/AUTHORS"),
        ("ssh://git@GitLab.com:22/g/r", "https://gitlab.com/g/r/-/blob/HEAD/AUTHORS"),
        ("ssh://h.example/o/r", "ssh://h.example/o/r"),
        ("ssh://github.com@h.example/o/r", "ssh://github.com@h.example/o/r"),
        ("ssh:///o/r", "ssh:///o/r"),
        ("ssh://git@github.com:o/s/r", "ssh://git@github.com:o/s/r"),
    ],
)
def test_the_locator_is_a_web_page_of_a_known_host(repo: str, page: str) -> None:
    found = resolve_remote_authors_file(repo, "AUTHORS", True, "auto")
    assert (found.locator, found.text) == (page, None)


@pytest.mark.parametrize(
    "repo",
    [
        "ssh://git@github.com/o/r",
        "ssh://github.com:22/o/r",
        "ssh://gitlab.com/g/r",
        "HTTPS://gitlab.com/g/r",
    ],
)
def test_a_repository_of_another_spelling_is_not_fetched(
    repo: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_args: object) -> None:
        raise AssertionError("fetched")

    name = resolve_remote_authors_file.__module__ + ".fetch_authors_text"
    monkeypatch.setattr(name, refuse)
    found = resolve_remote_authors_file(repo, "AUTHORS", False, "auto")
    assert found.locator.lower().startswith("https://")
    assert found.text is None
