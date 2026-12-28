# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An answer a redirect to ``ftp`` leads to is not read, and the lines about
dependencies' PyPI records come by name.

See also: tests/extract/test_redirects.py (the redirects followed).
"""

from __future__ import annotations

import io
import json
import logging
import threading
import urllib.request
from collections.abc import Iterator
from email.message import Message
from typing import Any
from urllib.response import addinfourl

import pytest

from pitloom.assemble.spdx3 import deps_pypi
from pitloom.assemble.spdx3.deps_pypi import _fetch_pypi_release_info
from pitloom.extract._redirects import say_or_keep
from pitloom.extract.dataset import croissant
from pitloom.messages import code_of
from pitloom.messages.network import REDIRECT_UNREAD_WARNING_LINE
from pitloom.messages.url_moves import DOWNGRADE_LINE, URL_DOWNGRADED
from tests._fake_pypi_server import (
    FakePypi,
    Route,
    https_without_tls,
    redirect,
    serving,
)
from tests._git_say_repos import printed

_DOC = json.dumps({"name": "demo"}).encode()


@pytest.fixture(name="fake")
def _fake(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakePypi]:
    """A server that answers ``https`` requests without TLS too."""
    https_without_tls(monkeypatch)
    with serving() as fake:
        yield fake


@pytest.fixture(name="ftp")
def _ftp(monkeypatch: pytest.MonkeyPatch) -> list[io.BytesIO]:
    """The answers an ``ftp`` request got, each a document."""
    answers: list[io.BytesIO] = []

    def ftp_open(_self: object, req: urllib.request.Request) -> addinfourl:
        answers.append(io.BytesIO(_DOC))
        return addinfourl(answers[-1], Message(), req.full_url)

    monkeypatch.setattr(urllib.request.FTPHandler, "ftp_open", ftp_open)
    return answers


@pytest.mark.loopback
@pytest.mark.parametrize("scheme", ["https", "http"])
def test_a_croissant_url_led_to_ftp_is_not_read(
    fake: FakePypi, ftp: list[io.BytesIO], scheme: str
) -> None:
    fake.routes["/a"] = redirect("ftp://u:s3cret@h.example/c")
    url = f"{scheme}://{fake.host}/a"
    with pytest.raises(ValueError) as raised:
        croissant.read_croissant(url)
    assert code_of(raised.value) == "url-unsafe"
    text = str(raised.value)
    assert text.startswith(f"URL={url}: redirects to ftp://") and "s3cret" not in text
    assert [answer.closed for answer in ftp] == [True]


@pytest.mark.parametrize("final", [None, "", "/x", "file:///cache/x"])
def test_an_openers_answer_of_any_url_is_read(
    monkeypatch: pytest.MonkeyPatch, final: str | None
) -> None:
    answer = addinfourl(io.BytesIO(_DOC), Message(), final)  # type: ignore[arg-type]
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_a, **_k: answer)
    assert croissant.read_croissant("https://h.example/a").name == "demo"


def test_the_lines_of_a_fetch_that_fails_are_said(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    said: list[str] = []

    def fail(name: str, _version: str | None) -> None:
        say_or_keep(lambda: said.append(name))
        assert not said
        raise RuntimeError

    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", fail)
    # pylint: disable-next=protected-access
    found = deps_pypi._prefetch_pypi_release_infos([("b", "1"), ("a", "1")])
    assert said == ["a", "b"] and set(found.values()) == {None}


@pytest.mark.loopback
def test_the_lines_about_dependencies_come_by_name(
    fake: FakePypi,
    ftp: list[io.BytesIO],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Whichever answer comes first: here the last name's."""
    fake.routes.update(
        {
            "/a": redirect("ftp://h.example/a"),
            "/b": redirect(fake.url("/c")),
            "/c": Route(body=_DOC),
        }
    )
    done = threading.Event()
    fetch = _fetch_pypi_release_info

    def late(name: str, version: str | None) -> dict[str, Any] | None:
        if name == "a":
            assert done.wait(30)
        found = fetch(name, version)
        if name == "b":
            done.set()
        return found

    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", late)
    monkeypatch.setattr(
        deps_pypi, "pypi_json_url", lambda name, _v: f"https://{fake.host}/{name}"
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        # pylint: disable-next=protected-access
        found = deps_pypi._prefetch_pypi_release_infos([("b", "1"), ("a", "1")])
    assert found == {("a", "1"): None, ("b", "1"): {"name": "demo"}}
    unread = REDIRECT_UNREAD_WARNING_LINE.render(
        {"url": f"https://{fake.host}/a", "target": "ftp://h.example/a"}
    )
    down = DOWNGRADE_LINE.render(
        {"url": f"https://{fake.host}/b", "target": fake.url("/c")}
    )
    assert len(ftp) == 1 and printed(caplog) == [
        f"WARNING: {unread} [url-unsafe]",
        f"WARNING: {down} [{URL_DOWNGRADED.code}]",
    ]
