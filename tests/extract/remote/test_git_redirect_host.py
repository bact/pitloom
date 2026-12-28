# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The host of a Git server's redirect is held to the rules of the first URL's.

See also: ``test_git_redirect.py`` (the redirects followed) and
``test_git_url_raw.py`` (the first URL).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.extract.remote import _git_run
from pitloom.extract.remote._git_read_url import read_git_url
from pitloom.extract.remote._git_redirect import _probe_url, resolve_git_url
from pitloom.extract.remote._git_run import GitRunner
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.extract.remote.git import fetch_git_project
from pitloom.messages import GIT_PREFIX, url_text
from pitloom.messages.network import (
    GIT_REDIRECT_OUTCOME,
    REDIRECT_REFUSED_WARNING_LINE,
    URL_REFUSED,
)
from tests._fake_pypi_server import redirect, serving
from tests._git_say_repos import printed
from tests.cli._pypi_cli import run

pytestmark = [pytest.mark.loopback, pytest.mark.platform]

_NO_HOST = "it names no host"
_NOT_PLAIN = "its host is not a plain host name"
_BAD = [
    ("https:///127.0.0.1/x", _NO_HOST),
    ("https://:443/x", _NO_HOST),
    ("http://u@/x", _NO_HOST),
    ("https:////h.example/x", _NO_HOST),
    ("http://127%2E0.0.1/x", _NOT_PLAIN),
    ("http://127.0.0.1%20/x", _NOT_PLAIN),
    ("http://a=b/x", _NOT_PLAIN),
    ("http://-x/x", _NOT_PLAIN),
    ("http://[v1.x]/x", _NOT_PLAIN),
    ("https://PyPI.org/x", "a PyPI host is never cloned"),
]
_IDS = (
    "no-host port-only user-only slashes encoded space equals dash future pypi"
).split()


def _warning(url: str, target: str, why: str) -> str:
    """The one line of the redirect of *url* to *target*, not followed."""
    line = REDIRECT_REFUSED_WARNING_LINE.render(
        {
            "url": url,
            "target": target,
            "why": why,
            "outcome": GIT_REDIRECT_OUTCOME,
        }
    )
    return f"WARNING: {GIT_PREFIX}{line} [{URL_REFUSED.code}]"


@pytest.mark.parametrize(("target", "why"), _BAD, ids=_IDS)
def test_a_target_the_first_url_could_not_be_is_not_followed(
    target: str, why: str, caplog: pytest.LogCaptureFixture
) -> None:
    """One ``WARNING:``; the caller's check is not asked about it. The same
    address given first is refused too."""
    asked: list[str] = []
    with serving({"/r/info/refs": redirect(f"{target}/info/refs")}) as fake:
        url = fake.url("/r")
        with caplog.at_level(logging.INFO, logger="pitloom"):
            assert resolve_git_url(url, asked.append) == url
    assert not asked
    shown = f"{target}/info/refs".replace("u@", "***:***@")
    assert printed(caplog) == [_warning(url, shown, why)]
    with pytest.raises(RemoteSourceError):
        # A PyPI URL is refused before this.
        read_git_url("" if "PyPI" in target else target, url_text(target))


@pytest.mark.parametrize("host", ["127.0.0.1", "LOCALHOST"])
def test_a_plain_host_is_followed_after_the_check(host: str) -> None:
    asked: list[str] = []
    with serving({}) as fake:
        target = fake.url("/x").replace("127.0.0.1", host)
        fake.routes["/r/info/refs"] = redirect(f"{target}/info/refs")
        assert resolve_git_url(fake.url("/r"), asked.append) == target
    assert asked == [target]


def test_a_later_hop_is_held_to_it_too(caplog: pytest.LogCaptureFixture) -> None:
    routes = {
        "/a/info/refs": redirect("/b/info/refs"),
        "/b/info/refs": redirect("https:///127.0.0.1/x/info/refs"),
    }
    with serving(routes) as fake:
        with caplog.at_level(logging.WARNING, logger="pitloom"):
            assert resolve_git_url(fake.url("/a")) == fake.url("/b")
        said = _warning(fake.url("/b"), "https:///127.0.0.1/x/info/refs", _NO_HOST)
    assert printed(caplog) == [said]


def test_no_host_on_the_same_scheme_is_the_same_server() -> None:
    """RFC 3986, 5.2.2 as :func:`urllib.parse.urljoin` reads it: the caller's
    check is asked of the host requested."""
    asked: list[str] = []
    with serving({"/r/info/refs": redirect("http:///other.example/x/info/refs")}) as f:
        here = f.url("/other.example/x")
        assert resolve_git_url(f.url("/r"), asked.append) == here
    assert asked == [here]


@pytest.mark.parametrize("host", ["127%2E0.0.1", "%6Cocalhost"], ids=["dot", "letter"])
@pytest.mark.parametrize("surface", ["library", "cli"])
def test_git_is_never_run_on_such_a_target(
    surface: str,
    host: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The server led to gets no request, of Pitloom or of git."""
    with serving({}) as other, serving({}) as fake:
        target = other.url("/x/info/refs").replace("127.0.0.1", host)
        fake.routes["/r/info/refs"] = redirect(target)
        if surface == "library":
            with pytest.raises(RemoteSourceError):
                with fetch_git_project(fake.url("/r")):
                    pytest.fail("nothing to check out")
        else:
            code = run(monkeypatch, tmp_path, "project", fake.url("/r"), "-o", "x.json")
            assert code == 1
            assert capsys.readouterr().err.count(f"; not followed ({_NOT_PLAIN})") == 1
        assert fake.seen and not other.seen


@pytest.mark.parametrize("path", ["/g/r", "/a=b/r"], ids=["plain", "equals"])
def test_git_follows_none_whatever_the_users_settings(
    path: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A setting for one URL is preferred by git to the general one."""
    with serving({}) as other, serving({}) as fake:
        fake.routes[f"{path}/info/refs"] = redirect(other.url("/x/info/refs"))
        url = fake.url(path)
        config = tmp_path / "gitconfig"
        text = f'[http "{url}"]\n\tfollowRedirects = true\n'
        config.write_text(text, encoding="utf-8")
        monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
        with pytest.raises(RemoteSourceError):
            GitRunner().run(["ls-remote", "--", url], "ls-remote", echo=False)
        assert fake.seen and not other.seen


def test_a_later_call_keeps_the_url(monkeypatch: pytest.MonkeyPatch) -> None:
    """A ``checkout`` fetches from the URL of the ``clone``, unnamed."""
    ran: list[str | None] = []

    def capture(*args: Any) -> tuple[int, str, str]:
        ran.append(args[-1])
        return 0, "", ""

    monkeypatch.setattr(_git_run, "_capture", capture)
    runner = GitRunner()
    for args in (["version"], ["clone", "--", "https://u:t@h.example/r"], ["checkout"]):
        runner.run(args, args[0], echo=False)
    assert ran == [None, "https://h.example/r", "https://h.example/r"]


def test_port_0_is_the_port_probed() -> None:
    """Not the scheme's default, as git is given the URL."""
    assert _probe_url("http://h.example:0/r").startswith("http://h.example:0/r/")
