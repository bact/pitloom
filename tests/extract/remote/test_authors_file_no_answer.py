# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A host of authors files that gives no answer: one fetch has its seconds in
all, and after a few the host is asked for no other file in the run.

See also: test_authors_file.py (what each answer gives),
tests/core/test_bounded_calls.py (the limits).
"""

from __future__ import annotations

import logging
import threading
import urllib.error
from collections.abc import Callable, Iterator
from contextlib import nullcontext
from typing import Any

import pytest

from pitloom.assemble.spdx3 import _deps_authors_file as deps_authors
from pitloom.assemble.spdx3 import document
from pitloom.assemble.spdx3._deps_authors_file import (
    AuthorsFile,
    authors_file_in_run,
    in_one_authors_run,
    one_authors_run,
    resolve_remote_authors_file,
)
from pitloom.core import claim as cm
from pitloom.core.invocation import caller_file
from pitloom.extract._redirects import say_or_keep
from pitloom.extract.remote import authors_file
from pitloom.extract.remote._http_errors import got_no_answer, timeout_error
from pitloom.extract.remote._http_watch import Watch
from pitloom.extract.remote.authors_file import AuthorsText, fetch_authors_text
from tests._fake_opener import answer, fake_opener, http_error

pytestmark = pytest.mark.platform

_FAILED = cm.REASON_DOWNLOAD_NETWORK_FAILED
_TEXT = b"Jane Doe\n"


@pytest.fixture(autouse=True)
def _fresh_cache() -> Iterator[None]:
    resolve_remote_authors_file.cache_clear()
    yield
    resolve_remote_authors_file.cache_clear()


def _refused(_url: str) -> Any:
    raise urllib.error.URLError(ConnectionRefusedError("refused"))


def _ask(number: int, host: str = "github.com") -> AuthorsFile:
    return authors_file_in_run(f"https://{host}/o/r{number}", "AUTHORS", False, "auto")


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]


def test_a_look_up_that_never_ends_is_left_at_the_deadline(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The opener blocks before any socket is there for the deadline to shut."""
    monkeypatch.setattr(authors_file, "DEADLINE_SECONDS", 0.2)
    release = threading.Event()

    def blocks(_url: str) -> Any:
        release.wait(60)
        return _refused(_url)

    fake_opener(monkeypatch, blocks)
    try:
        found = fetch_authors_text("github.com", "o/r", "AUTHORS", 100)
    finally:
        release.set()
    assert found == AuthorsText(None, failure=cm.REASON_DOWNLOAD_TIMEOUT)
    (line,) = _said(caplog)
    assert line.startswith("URL=https://raw.githubusercontent.com/o/r/HEAD/AUTHORS: ")
    assert line.endswith("; no attribution text read from it")


def test_a_timeout_after_a_redirect_names_the_url_that_was_slow(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(authors_file, "DEADLINE_SECONDS", 0.3)
    base = "https://raw.githubusercontent.com"
    release = threading.Event()

    def serve(url: str) -> Any:
        if "/o/r/" in url:
            raise http_error(301, Location=f"{base}/new/r/HEAD/AUTHORS")
        release.wait(60)
        return _refused(url)

    fake_opener(monkeypatch, serve)
    try:
        fetch_authors_text("github.com", "o/r", "AUTHORS", 100)
    finally:
        release.set()
    moved, warning = (r.getMessage() for r in caplog.records)
    assert "redirects to" in moved
    assert warning.startswith(f"URL={base}/new/r/HEAD/AUTHORS: ")


def test_a_timeout_is_said_alike_whichever_deadline_passed_first(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The fetch's own deadline, told for one operation of 3 seconds."""

    def slow(url: str, *_args: object, **_kwargs: object) -> Any:
        raise timeout_error(f"{url}?other", Watch(3), "authors-file")

    monkeypatch.setattr(authors_file, "fetch_start", slow)
    found = fetch_authors_text("github.com", "o/r", "AUTHORS", 100)
    assert found.failure == cm.REASON_DOWNLOAD_TIMEOUT
    (line,) = _said(caplog)
    assert line.startswith("URL=https://raw.githubusercontent.com/o/r/HEAD/AUTHORS: ")
    assert "within 10 seconds" in line


def test_a_fetch_left_behind_says_nothing_later(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(authors_file, "DEADLINE_SECONDS", 0.2)
    release, done = threading.Event(), threading.Event()

    def late(url: str, *_args: object, **_kwargs: object) -> Any:
        release.wait(60)
        say_or_keep(lambda: logging.getLogger("pitloom").warning("late"))
        done.set()
        return _refused(url)

    monkeypatch.setattr(authors_file, "fetch_start", late)
    try:
        fetch_authors_text("github.com", "o/r", "AUTHORS", 100)
    finally:
        release.set()
    assert done.wait(60)
    assert len(_said(caplog)) == 1


def test_a_file_not_asked_for_takes_no_place_in_the_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Else many of them push out a file that was read."""
    fake_opener(monkeypatch, _refused)
    with one_authors_run():
        for number in range(8):
            _ask(number)
    # pylint: disable-next=no-value-for-parameter
    assert resolve_remote_authors_file.cache_info().currsize == 3


def test_a_host_is_asked_no_more_after_three_without_an_answer(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The other host is still asked; a file asked about twice counts once;
    the next run asks again."""
    opener = fake_opener(monkeypatch, _refused)
    with one_authors_run():
        found = [_ask(number) for number in (1, 2, 3, 4, 5, 5)]
        assert len(opener.urls) == 3
        _ask(1, "gitlab.com")
        assert len(opener.urls) == 4
    assert [one.failure for one in found] == [_FAILED] * 6
    assert found[4].locator == "https://github.com/o/r5/blob/HEAD/AUTHORS"
    lines = _said(caplog)
    assert len(lines) == 5
    assert lines[-1] == (
        "URL=https://raw.githubusercontent.com: no answer to 3 requests; stopped "
        "asking, authors files not read: 2"
    )
    with one_authors_run():
        _ask(5)
    assert len(opener.urls) == 5


def _status(code: int) -> Callable[[str], Any]:
    def fail(_url: str) -> Any:
        raise http_error(code)

    return fail


@pytest.mark.parametrize(
    "between",
    [_status(404), _status(403), _status(500), lambda _url: answer(_TEXT)],
    ids=["404", "403", "500", "text"],
)
def test_an_answer_starts_the_count_again_until_ten_in_all(
    between: Callable[[str], Any],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Two fetches of three get no answer: 10 of 14 when it stops."""

    def serve(url: str) -> Any:
        return between(url) if len(opener.urls) % 3 == 0 else _refused(url)

    opener = fake_opener(monkeypatch, serve)
    with one_authors_run():
        for number in range(20):
            _ask(number)
    assert len(opener.urls) == 14
    assert (
        "no answer to 10 requests; stopped asking, authors files not read: 6"
        in _said(caplog)[-1]
    )


@pytest.mark.parametrize("inside", [one_authors_run, nullcontext])
def test_runs_within_one_are_one(
    inside: Callable[[], Any],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The wheels of a batch: the count goes on, the line is said at the end."""
    opener = fake_opener(monkeypatch, _refused)
    with one_authors_run():
        for number in range(4):
            with inside():
                _ask(number)
        assert len(_said(caplog)) == 3
    assert len(opener.urls) == 3
    assert "3 requests; stopped asking, authors files not read: 1" in _said(caplog)[-1]


def test_with_no_run_no_fetch_counts_another(monkeypatch: pytest.MonkeyPatch) -> None:
    opener = fake_opener(monkeypatch, _refused)
    for number in range(5):
        _ask(number)
    assert len(opener.urls) == 5


def test_a_run_that_fails_says_what_it_left(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    fake_opener(monkeypatch, _refused)
    with pytest.raises(KeyError), one_authors_run():
        for number in range(4):
            _ask(number)
        raise KeyError
    assert "authors files not read: 1" in _said(caplog)[-1]


@pytest.mark.parametrize("build", [document.build, document.build_deployed])
def test_a_document_is_a_run(build: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Each builder enters the run before anything else."""
    entered: list[object] = []

    class Stop(Exception):
        """Ends the build at its start."""

    def look(*_args: object, **_kwargs: object) -> Any:
        entered.append(deps_authors._run.get())  # pylint: disable=protected-access
        raise Stop

    first = "_prepared" if build is document.build else "with_claims"
    monkeypatch.setitem(build.__wrapped__.__globals__, first, look)
    with pytest.raises(Stop):
        build(None, [], run_settings=None)
    assert entered == [{}]


def test_an_error_of_our_own_is_raised_in_the_caller(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(*_args: object, **_kwargs: object) -> Any:
        raise ZeroDivisionError

    monkeypatch.setattr(authors_file, "fetch_start", broken)
    with pytest.raises(ZeroDivisionError):
        fetch_authors_text("github.com", "o/r", "AUTHORS", 100)


def test_an_error_with_no_code_is_an_answer() -> None:
    assert not got_no_answer(ValueError("x"))


def test_a_function_in_a_run_still_sees_who_called_pitloom() -> None:
    """The run's own frame is not the caller: a fact of a script is the
    script's, not ``contextlib``'s."""
    assert in_one_authors_run(caller_file)() == __file__
