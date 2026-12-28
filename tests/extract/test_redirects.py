# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A followed redirect from ``https`` to ``http`` is one ``WARNING:``
(``url-moved/downgrade``) for each fetch, on every route that follows one: a
JSON document's URL (Croissant, a dependency's PyPI record), a Git URL and
``huggingface_hub``'s API. The other routes refuse such a redirect.

The ``https`` side is this machine's own plain HTTP server (:func:`_https`
sends the ``https`` requests without TLS), so nothing leaves it.

See also: tests/extract/remote/test_git_say_redirect.py (the Git walk's other
lines), tests/extract/remote/test_pypi_http_fetch.py (the refusals).
"""

from __future__ import annotations

import http.client
import json
import logging
import sys
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import huggingface_hub
import pytest

from pitloom.assemble.spdx3 import deps_pypi
from pitloom.assemble.spdx3.deps_pypi import _fetch_pypi_release_info
from pitloom.extract._redirects import Redirects, _say_downgrade, open_url
from pitloom.extract.dataset import croissant
from pitloom.extract.remote._git_redirect import resolve_git_url
from pitloom.extract.remote._http_fetch import Policy, fetch_json
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.extract.remote.git import fetch_git_project
from pitloom.extract.remote.huggingface_dataset import _load_dataset_info
from pitloom.extract.remote.huggingface_fetch import _load_model_info
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import GIT_FRAME, GIT_PREFIX, trusted_message
from pitloom.messages.url_moves import (
    DOWNGRADE_LINE,
    REDIRECT_LINE,
    URL_DOWNGRADED,
    URL_MOVED,
)
from tests._fake_pypi_server import FakePypi, Route, redirect, serving
from tests._git_http_server import make_repo, serve_git
from tests._git_say_repos import DEMO, SERVER_MARKS, printed

_DOC = json.dumps({"name": "demo"}).encode()


@pytest.fixture(name="fake")
def _fake(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakePypi]:
    """A server that answers ``https`` requests without TLS too."""
    _https(monkeypatch)
    with serving() as fake:
        yield fake


def _https(monkeypatch: pytest.MonkeyPatch) -> None:
    """Send :mod:`urllib.request`'s ``https`` requests without TLS."""
    monkeypatch.setattr(
        urllib.request.HTTPSHandler,
        "https_open",
        lambda self, req: self.do_open(http.client.HTTPConnection, req),
    )


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The lines of the ``url-moved`` family, as printed."""
    return [line for line in printed(caplog) if "[url-moved" in line]


def _warning(url: str, target: str, frame: str = "") -> str:
    text = DOWNGRADE_LINE.render({"url": url, "target": target})
    return f"WARNING: {frame}{text} [{URL_DOWNGRADED.code}]"


@pytest.mark.parametrize(
    ("hops", "codes"),
    [
        (["https://h/a", "https://h/b"], ["url-moved"]),
        (["http://h/a", "http://h/b"], ["url-moved"]),
        (["http://h/a", "https://h/b"], ["url-moved"]),
        (["https://h/a", "http://h/b"], ["url-moved/downgrade"]),
        (["HTTPS://h/a", "HTTP://h/b"], ["url-moved/downgrade"]),
        (
            ["https://h/a", "http://h/b", "https://h/c", "http://h/d"],
            ["url-moved/downgrade", "url-moved", "url-moved"],
        ),
        (["https://h/a", "https://h/b", "http://h/c"], None),
    ],
    ids=["https", "http", "up", "down", "letter-case", "down-up-down", "late"],
)
@pytest.mark.parametrize("say_move", [True, False], ids=["moves", "downgrade-only"])
def test_each_hop_is_said_once_and_the_first_downgrade_warns(
    hops: list[str],
    codes: list[str] | None,
    say_move: bool,
    caplog: pytest.LogCaptureFixture,
) -> None:
    codes = codes or ["url-moved", "url-moved/downgrade"]
    redirects = Redirects(logging.getLogger("pitloom.t"), frame=GIT_FRAME)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for url, target in zip(hops, hops[1:], strict=False):
            redirects.followed(url, target, say_move=say_move)
    expected = [c for c in codes if say_move or c == URL_DOWNGRADED.code]
    assert [getattr(r, CODE_ATTR) for r in caplog.records] == expected
    for record in caplog.records:
        warns = getattr(record, CODE_ATTR) == URL_DOWNGRADED.code
        assert record.levelname == ("WARNING" if warns else "INFO")
    assert all(trusted_message(line) for line in printed(caplog))


def test_a_hostile_target_is_masked_and_stays_on_one_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    target = "http://u:s3cret@h/x\nERROR: forged [over-cap]"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        Redirects(logging.getLogger("pitloom.t")).followed("https://u:p@h/a", target)
    line = printed(caplog)[0]
    assert "s3cret" not in line and "u:p" not in line and "\n" not in line
    assert trusted_message(line) is URL_DOWNGRADED


@pytest.mark.loopback
@pytest.mark.parametrize("last", ["http", "https"], ids=["down", "down-and-up"])
def test_a_croissant_url_led_to_http_is_said_once(
    fake: FakePypi, last: str, caplog: pytest.LogCaptureFixture
) -> None:
    routes = {
        "/a": redirect(f"http://{fake.host}/b"),
        "/b": redirect(f"{last}://{fake.host}/c"),
        "/c": Route(body=_DOC),
    }
    fake.routes.update(routes)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = croissant.read_croissant(f"https://{fake.host}/a")
    assert found.name == "demo" and fake.seen == ["/a", "/b", "/c"]
    assert _said(caplog) == [
        _warning(f"https://{fake.host}/a", f"http://{fake.host}/b")
    ]


@pytest.mark.loopback
def test_a_croissant_url_led_elsewhere_over_https_says_nothing(
    fake: FakePypi, caplog: pytest.LogCaptureFixture
) -> None:
    fake.routes.update({"/a": redirect("/c"), "/c": Route(body=_DOC)})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        croissant.read_croissant(f"https://{fake.host}/a")
    assert fake.seen == ["/a", "/c"] and _said(caplog) == []


@pytest.mark.loopback
def test_a_dependencys_pypi_record_led_to_http_is_said(
    fake: FakePypi, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    fake.routes.update({"/a": redirect(fake.url("/c")), "/c": Route(body=_DOC)})
    url = f"https://{fake.host}/a"
    monkeypatch.setattr(deps_pypi, "pypi_json_url", lambda *_a: url)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert _fetch_pypi_release_info("demo", "1") == {"name": "demo"}
    assert _said(caplog) == [_warning(url, fake.url("/c"))]


@pytest.mark.loopback
def test_a_redirect_urllib_does_not_follow_is_not_said(
    fake: FakePypi, caplog: pytest.LogCaptureFixture
) -> None:
    fake.routes["/a"] = redirect("gopher://127.0.0.1/x")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        with pytest.raises(ValueError):
            croissant.read_croissant(f"https://{fake.host}/a")
    assert _said(caplog) == []


@pytest.mark.loopback
def test_an_installed_opener_and_the_timeout_are_used(
    fake: FakePypi, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A library user's ``install_opener()`` (headers, a certificate, a proxy)
    answers, and its redirects are said."""
    fake.routes.update({"/a": redirect(fake.url("/c")), "/c": Route(body=_DOC)})
    opener = urllib.request.build_opener()
    opener.addheaders = [("X-Mine", "1")]
    monkeypatch.setattr(urllib.request, "_opener", None)
    urllib.request.install_opener(opener)
    timeouts: list[object] = []
    inner = opener.open

    def spied(url: Any, data: Any = None, timeout: Any = None) -> Any:
        timeouts.append(timeout)
        return inner(url, data, timeout)

    monkeypatch.setattr(opener, "open", spied)
    url = f"https://{fake.host}/a"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        with open_url(url, 7.5) as answer:
            assert answer.read() == _DOC
    assert [h["x-mine"] for h in fake.headers] == ["1", "1"]
    assert timeouts and set(timeouts) == {7.5}
    assert _said(caplog) == [_warning(url, fake.url("/c"))]


@pytest.mark.loopback
@pytest.mark.parametrize("kept", [True, False], ids=["kept", "not-kept"])
def test_the_urls_led_to_are_read_from_the_request(
    fake: FakePypi, kept: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """``redirect_dict`` is not documented: each URL led to, in order. A
    redirect handler that does not keep it is not an error, and says none."""
    fake.routes.update(
        {
            "/a": redirect("/b"),
            "/b": redirect(fake.url("/c")),
            "/c": redirect("/d"),
            "/d": Route(status=503),
        }
    )
    url = f"https://{fake.host}/a"
    request = urllib.request.Request(url)
    with pytest.raises(urllib.error.HTTPError) as raised:
        with urllib.request.urlopen(request, timeout=5):  # nosec B310
            pytest.fail("the last URL answers 503")
    raised.value.close()
    led = [f"https://{fake.host}/b", fake.url("/c"), fake.url("/d")]
    assert list(request.redirect_dict) == led  # type: ignore[attr-defined]
    if not kept:
        del request.redirect_dict  # type: ignore[attr-defined]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _say_downgrade(url, request)
    assert _said(caplog) == ([_warning(led[0], led[1])] if kept else [])


@pytest.mark.loopback
def test_a_redirect_whose_target_fails_is_said(
    fake: FakePypi, caplog: pytest.LogCaptureFixture
) -> None:
    fake.routes.update({"/a": redirect(fake.url("/c")), "/c": Route(status=503)})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        with pytest.raises(ValueError):
            croissant.read_croissant(f"https://{fake.host}/a")
    assert len(_said(caplog)) == 1


class TestGit:
    """A Git URL, over a local smart-HTTP server."""

    pytestmark = SERVER_MARKS

    @pytest.mark.parametrize(
        ("to", "second"),
        [("http://{host}/g/p.git", None), ("http://{host}/g/q", "https")],
        ids=["down", "down-and-up"],
    )
    def test_a_redirect_to_http_is_followed_with_one_warning(
        self,
        tmp_path: Path,
        to: str,
        second: str | None,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        make_repo(tmp_path, "g/p", {"main": {"pyproject.toml": DEMO}})
        _https(monkeypatch)
        moved = {"/g/x": to, "/g/q": "https://{host}/g/p.git"}
        with serve_git(tmp_path, moved=moved) as base:
            host = base.removeprefix("http://")
            url = f"https://{host}/g/x"
            with caplog.at_level(logging.INFO, logger="pitloom"):
                if second is None:
                    with fetch_git_project(url) as checkout:
                        assert checkout.repo_url == f"{base}/g/p.git"
                else:  # git itself has no server that speaks TLS here
                    assert resolve_git_url(url) == f"https://{host}/g/p.git"
        first = to.replace("{host}", host)
        said = _said(caplog)
        assert said[0] == _warning(url, first, GIT_PREFIX)
        up = {"url": first, "target": f"https://{host}/g/p.git"}
        text = f"INFO: {GIT_PREFIX}{REDIRECT_LINE.render(up)} [{URL_MOVED.code}]"
        assert said[1:] == ([text] if second else [])

    def test_two_urls_of_one_fetch_warn_once(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """``/g/h/tree/r``: a folder ``r`` of ``/g/h``, no repository, then a
        repository of a group called ``tree``."""
        make_repo(tmp_path, "g/p", {"main": {"pyproject.toml": DEMO}})
        _https(monkeypatch)
        moved = {"/g/h": "http://{host}/none", "/g/h/tree/r": "http://{host}/g/p.git"}
        with serve_git(tmp_path, moved=moved) as base:
            url = f"https://{base.removeprefix('http://')}/g/h/tree/r"
            with caplog.at_level(logging.INFO, logger="pitloom"):
                with fetch_git_project(url) as checkout:
                    assert checkout.repo_url == f"{base}/g/p.git"
        levels = [line.partition(":")[0] for line in _said(caplog)]
        assert levels == ["WARNING", "INFO"]


@pytest.fixture(name="hub_routes")
def _hub_routes() -> Iterator[dict[str, tuple[int, str]]]:
    """What ``huggingface_hub``'s client is answered, by URL: the status, and
    the ``Location`` or the body."""
    routes: dict[str, tuple[int, str]] = {}
    client = type(huggingface_hub.get_session())
    httpx: Any = sys.modules[client.__module__.partition(".")[0]]

    def answer(request: Any) -> Any:
        status, text = routes[str(request.url).partition("?")[0]]
        if status in (301, 302):
            return httpx.Response(status, headers={"Location": text})
        return httpx.Response(status, text=text)

    def make() -> Any:
        transport = httpx.MockTransport(answer)
        return httpx.Client(transport=transport, follow_redirects=True)

    # pylint: disable-next=import-outside-toplevel
    from huggingface_hub.utils._http import default_client_factory

    huggingface_hub.set_client_factory(make)
    yield routes
    huggingface_hub.set_client_factory(default_client_factory)


@pytest.mark.parametrize("kind", ["models", "datasets"])
def test_a_hub_api_request_led_to_http_is_said_once(
    kind: str,
    hub_routes: dict[str, tuple[int, str]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    load = _load_model_info if kind == "models" else _load_dataset_info
    url = f"{huggingface_hub.constants.ENDPOINT}/api/{kind}/o/m"
    body = json.dumps({"id": "o/m", "sha": "0" * 40, "author": "o"})
    hub_routes.update(
        {url: (302, "http://h.example/x"), "http://h.example/x": (200, body)}
    )
    hooks = list(huggingface_hub.get_session().event_hooks["response"])
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = load("o/m")
    assert found and found["author"] == "o"
    [said] = _said(caplog)
    assert said.startswith(f"WARNING: URL={url}") and "http://h.example/x;" in said
    assert huggingface_hub.get_session().event_hooks["response"] == hooks

    caplog.clear()
    hub_routes[url] = (302, "https://[::1/x")  # no URL: the client refuses it
    with caplog.at_level(logging.INFO, logger="pitloom"):
        load("o/m")
    assert _said(caplog) == [] and len(caplog.records) == 1

    caplog.clear()
    hub_routes[url] = (302, "http://[::1/x")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        load("o/m")
    assert _said(caplog) == [] and len(caplog.records) == 1


def test_only_the_repositorys_own_request_is_said(
    hub_routes: dict[str, tuple[int, str]],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``huggingface_hub`` may ask for another list first, and another thread
    for another repository, through the one session."""
    base = f"{huggingface_hub.constants.ENDPOINT}/api"
    body = json.dumps({"id": "o/m", "sha": "0" * 40})
    hub_routes.update(
        {
            f"{base}/other": (302, "http://h.example/other"),
            "http://h.example/other": (200, "{}"),
            f"{base}/models/o/x": (302, "http://h.example/x"),
            f"{base}/models/o/m": (302, f"{base}/models/o/n"),
            f"{base}/models/o/n": (302, "http://h.example/x"),
            "http://h.example/x": (200, body),
        }
    )
    model_info = huggingface_hub.model_info
    get = huggingface_hub.get_session().get

    def asked(model_id: str, **kwargs: Any) -> Any:
        get(f"{base}/other")
        thread = threading.Thread(target=get, args=(f"{base}/models/o/x",))
        thread.start()
        thread.join()
        return model_info(model_id, **kwargs)

    monkeypatch.setattr(huggingface_hub, "model_info", asked)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _load_model_info("o/m")
    [said] = _said(caplog)
    assert said.startswith(f"WARNING: URL={base}/models/o/n: ")


@pytest.mark.parametrize("route", ["pypi", "huggingface", "authors-file"])
def test_the_file_routes_refuse_a_redirect_to_http(
    route: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(
        "pitloom.extract.remote._http_fetch._request_once",
        lambda *_a: "http://h.example/x",
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        with pytest.raises(RemoteSourceError) as raised:
            fetch_json(
                "https://h.example/a", Policy(frozenset({"h.example"}), route=route)
            )
    assert raised.value.code == f"{route}.url-refused"
    assert "only https is followed" in str(raised.value) and _said(caplog) == []
