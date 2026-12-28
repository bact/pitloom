# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Git URLs that lead to nothing to read: no commit to check out (an empty
repository, an answer that is no repository's, a default branch that does not
exist), a text that is no URL, and a redirect to a port that is none.

See also: tests/extract/remote/test_git_say_errors.py and
tests/extract/remote/test_git_say_redirect.py (the other errors and
redirects).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate, generate_git_sbom
from pitloom.extract.remote._git_redirect import resolve_git_url
from pitloom.extract.remote._git_run import GitRunner
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.extract.remote.git import fetch_git_project
from pitloom.messages import GIT_PREFIX, code_of, trusted_message
from pitloom.messages.git import (
    GIT_EMPTY_LINE,
    GIT_NO_COMMIT_LINE,
    GIT_NO_DEFAULT_LINE,
    GIT_URL_MALFORMED_LINE,
)
from pitloom.messages.network import (
    GIT_REDIRECT_OUTCOME,
    REDIRECT_REFUSED_WARNING_LINE,
    URL_REFUSED,
)
from tests._fake_pypi_server import Route, redirect, serving
from tests._git_http_server import git, make_repo, serve_git
from tests._git_say_repos import DEMO, SERVER_MARKS, printed
from tests.cli._pypi_cli import run


def _refused(url: str) -> RemoteSourceError:
    """What the fetch of *url* raises, its printed line trusted."""
    with pytest.raises(RemoteSourceError) as raised:
        with fetch_git_project(url):
            pytest.fail("nothing to read")
    code = code_of(raised.value)
    found = trusted_message(f"ERROR: {raised.value} [{code}]")
    assert found is not None and found.code == code
    return raised.value


class TestNoCommit:
    """Served over HTTP, as git reads it."""

    pytestmark = SERVER_MARKS

    @pytest.mark.parametrize("branches", [(), ("dev",)], ids=["empty", "no-default"])
    def test_a_repository_whose_head_names_no_commit(
        self, tmp_path: Path, branches: tuple[str, ...]
    ) -> None:
        if branches:
            tree = {name: {"pyproject.toml": DEMO} for name in branches}
            make_repo(tmp_path, "g/r", tree, default="gone")
        else:
            bare = tmp_path / "g" / "r.git"
            bare.mkdir(parents=True)
            git(bare, "init", "-q", "--bare")
        with serve_git(tmp_path) as base:
            url = f"{base}/g/r.git"
            error = _refused(url)
        line = GIT_NO_DEFAULT_LINE if branches else GIT_EMPTY_LINE
        assert str(error) == line.render({"url": url})
        assert (error.code, code_of(error)) == (
            "git.clone-failed",
            "git-repository-unusable/empty",
        )

    @pytest.mark.parametrize(
        "page", [".git/?h=main", ".git/?h=HEAD", "/tree/sub?h=HEAD", "/tree/main/sub"]
    )
    def test_a_page_of_an_empty_repository(self, tmp_path: Path, page: str) -> None:
        """Not the branch or folder of the page: the repository is what lacks."""
        bare = tmp_path / "g" / "r.git"
        bare.mkdir(parents=True)
        git(bare, "init", "-q", "--bare")
        (tmp_path / "g" / "r").symlink_to(bare, target_is_directory=True)
        with serve_git(tmp_path) as base:
            error = _refused(f"{base}/g/r{page}")
        said = GIT_EMPTY_LINE.template.partition(": ")[2]
        assert str(error).startswith(f"URL={base}/g/r") and said in str(error)

    def test_a_server_that_lists_no_branches_the_second_time(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What the clone found is said, not that the listing failed."""
        make_repo(tmp_path, "g/r", {"dev": {"pyproject.toml": DEMO}}, default="gone")
        run_git = GitRunner.run

        def listed_once(
            self: GitRunner, args: list[str], *rest: Any, **kwargs: Any
        ) -> str:
            if args[0] == "ls-remote":
                args = [arg.replace("/g/r.git", "/g/none.git") for arg in args]
            return run_git(self, args, *rest, **kwargs)

        monkeypatch.setattr(GitRunner, "run", listed_once)
        with serve_git(tmp_path) as base:
            url = f"{base}/g/r.git"
            error = _refused(url)
        assert str(error) == GIT_NO_COMMIT_LINE.render({"url": url})
        assert code_of(error) == "git-repository-unusable/empty"

    @pytest.mark.parametrize(
        "body", [b"", b"<html>Sign in</html>"], ids=["nothing", "page"]
    )
    def test_an_answer_git_reads_as_an_empty_repository(self, body: bytes) -> None:
        """HTTP 200 with an empty or a one-line body is not called an empty
        repository for a fact."""
        with serving({"/g/r/info/refs": Route(body=body)}) as fake:
            url = fake.url("/g/r")
            error = _refused(url)
        assert str(error) == GIT_EMPTY_LINE.render({"url": url})


@pytest.mark.parametrize(
    ("url", "shown"),
    [
        ("https://[::1/o/r", "https://[::1/o/r"),
        ("https://user:s3cret@[::1/o/r", None),
        ("https://h]/o/r", "https://h]/o/r"),
    ],
    ids=["bracket", "credentials", "closing"],
)
def test_a_text_that_is_no_url_is_called_that(url: str, shown: str | None) -> None:
    error = _refused(url)
    assert error.code == "git.url-invalid" and code_of(error) == "git-url-invalid"
    assert "s3cret" not in str(error) and "user" not in str(error)
    assert str(error).endswith(": not a valid URL; nothing fetched")
    if shown is not None:
        assert str(error) == GIT_URL_MALFORMED_LINE.render({"url": shown})


@pytest.mark.parametrize("call", [generate, generate_git_sbom])
def test_the_library_says_it_too(call: Callable[[str], Any]) -> None:
    with pytest.raises(RemoteSourceError, match=r"\[::1/o/r: not a valid URL; nothing"):
        call("https://[::1/o/r")


@pytest.mark.parametrize("command", ["project", "model", "generate"])
def test_the_command_line_says_it_too(
    command: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = ["-o", "x.json"]
    assert run(monkeypatch, tmp_path, command, "https://[::1/o/r", *out) == 1
    assert capsys.readouterr().err == (
        f"ERROR: loom {command}: URL=https://[::1/o/r: not a valid URL; "
        "nothing fetched [git-url-invalid]\n"
    )


@pytest.mark.loopback
@pytest.mark.parametrize("host", ["h.example:70000", "user:s3cret"])
def test_a_redirect_to_a_port_that_is_none_is_not_followed(
    host: str, caplog: pytest.LogCaptureFixture
) -> None:
    """One ``WARNING:`` of the redirect, no line of the URL given, and the
    authority left out: it may be a user name and a password."""
    with serving({"/g/r/info/refs": redirect(f"http://{host}/x/info/refs")}) as fake:
        url = fake.url("/g/r")
        with caplog.at_level(logging.INFO, logger="pitloom"):
            assert resolve_git_url(url) == url
    line = REDIRECT_REFUSED_WARNING_LINE.render(
        {
            "url": url,
            "target": "http://***/x/info/refs",
            "why": "its port is not valid",
            "outcome": GIT_REDIRECT_OUTCOME,
        }
    )
    assert printed(caplog) == [f"WARNING: {GIT_PREFIX}{line} [{URL_REFUSED.code}]"]
