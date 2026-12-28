# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The branch in the query of a repository's own page
(``<repo>.git/?h=<ref>``, cgit's summary page), and the URLs whose ``h``
means something else.

See also: tests/extract/remote/test_git_url.py (every other page URL).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.extract.remote.git import fetch_git_project
from pitloom.extract.remote.git_url import GitTarget, parse_git_page, split_ref
from pitloom.messages import code_of, trusted_message
from tests._git_http_server import serve_git
from tests._git_say_repos import SERVER_MARKS, build_repos, printed


@pytest.mark.parametrize(
    ("url", "ref"),
    [
        ("https://h/r.git/?h=dev", "dev"),
        ("https://h/r.git?h=dev", "dev"),
        ("https://h/pub/scm/r.git/?h=feat%2Fx&id=1", "feat/x"),
        ("https://h/r.git/?h=&h=a&h=b", "b"),
        ("https://h/r.git/?h=a&h=", ""),
        ("https://h/tree/r.git/?h=dev", "dev"),
        ("https://h/r.git/?h=--upload-pack%3Dx", "--upload-pack=x"),
        ("https://h/r.git/?h=", ""),
        ("https://h/r.git/?id=" + "a" * 40, ""),
        ("https://h/r.git/#h=dev", ""),
        ("https://h/r.git/?a=shortlog;h=0123", ""),
        ("https://h/r.git/?a=shortlog&h=0123", ""),
        ("https://h/r.git/?p=r.git&h=0123", ""),
        ("https://dev.azure.com/o/p/_git/r.git?h=dev", ""),
        ("https://h/o/r/-/tree/x.git?h=dev", ""),
        ("https://h/o/r/src/branch/x.git?h=dev", ""),
    ],
    ids=[
        "slash",
        "no-slash",
        "ref-with-slash",
        "repeated-last",
        "repeated-last-empty",
        "group-called-tree",
        "option-like",
        "empty",
        "id-alone",
        "fragment",
        "gitweb-semicolon",
        "gitweb-action",
        "gitweb-project",
        "azure",
        "gitlab",
        "gitea",
    ],
)
def test_the_ref_of_a_repository_page(url: str, ref: str) -> None:
    """A query that names no ref is cut, and said so."""
    page = parse_git_page(url)
    assert (page.ref, page.query_style, page.cut) == (ref, bool(ref), not ref)
    assert page.repo_url == page.plain_url
    assert page.repo_url == url.partition("?")[0].partition("#")[0].rstrip("/")


@pytest.fixture(name="served", scope="module")
def _served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    root: Path = tmp_path_factory.mktemp("git")
    build_repos(root)
    with serve_git(root) as base:
        yield base


@pytest.mark.parametrize(
    ("page", "query", "ref"),
    [
        ("tree", "h=dev&id=abc", "abc"),
        ("tree", "id=abc&h=dev", "abc"),
        ("log", "h=dev&id=abc", "abc"),
        ("commit", "h=dev&id=a&id=b", "b"),
        ("plain", "h=a&h=b", "b"),
        ("diff", "h=dev&id=", "dev"),
        ("about", "h=dev&id=abc", "dev"),
        ("about", "id=abc", "abc"),
    ],
)
def test_the_ref_of_the_other_cgit_pages(page: str, query: str, ref: str) -> None:
    """The last of each key; the ``id`` before the ``h``."""
    found = parse_git_page(f"https://h/r.git/{page}/src?{query}")
    assert (found.repo_url, found.rest, found.ref) == (
        "https://h/r.git",
        ("src",),
        ref,
    )


_REFS = {
    "dev": frozenset({"branch"}),
    "v1": frozenset({"tag"}),
    "both": frozenset({"branch", "tag"}),
    "refs/heads/odd": frozenset({"branch"}),
}


@pytest.mark.parametrize(
    ("ref", "target"),
    [
        ("HEAD", GitTarget()),
        ("refs/heads/dev", GitTarget(ref="dev")),
        ("refs/tags/v1", GitTarget(ref="v1", tag=True)),
        ("refs/heads/both", GitTarget(ref="both")),
        ("refs/tags/both", GitTarget(ref="both", tag=True)),
        ("refs/heads/odd", GitTarget(ref="refs/heads/odd")),
        ("refs/heads/v1", None),
        ("refs/tags/dev", None),
        ("refs/heads/", None),
        ("refs/heads/--upload-pack=x", None),
        ("refs/heads/" + "a" * 40, None),
        ("heads/dev", None),
    ],
)
@pytest.mark.parametrize("path", ["", "/log", "/tree"])
def test_a_ref_named_in_full(path: str, ref: str, target: GitTarget | None) -> None:
    """Only a ref the server lists, of the kind named; ``None`` is an error
    that names it as given."""
    page = parse_git_page(f"https://h/r.git{path}/?h={ref}")
    if target is not None:
        assert split_ref(page, _REFS) == target
        return
    with pytest.raises(RemoteSourceError) as raised:
        split_ref(page, _REFS)
    assert code_of(raised.value) == "git-ref-not-found" and ref in str(raised.value)


@pytest.mark.parametrize("ref", ["HEAD", "refs/heads/dev"])
def test_another_hosts_version_is_no_cgit_ref(ref: str) -> None:
    """Azure DevOps' ``GB`` names a branch by its own name."""
    page = parse_git_page(f"https://dev.azure.com/o/p/_git/r?version=GB{ref}")
    with pytest.raises(RemoteSourceError):
        split_ref(page, _REFS)


class TestFetch:
    """The same from a local smart-HTTP server."""

    pytestmark = SERVER_MARKS

    def test_the_branch_named_is_read_and_said(
        self, served: str, caplog: pytest.LogCaptureFixture
    ) -> None:
        with caplog.at_level(logging.INFO, logger="pitloom"):
            with fetch_git_project(f"{served}/g/p.git/?h=feat/x") as checkout:
                assert (Path(checkout.folder) / "x.txt").is_file()
        said = printed(caplog)[0]
        assert len(printed(caplog)) == 1
        assert "branch feat/x" in said
        assert said.endswith("[target-ambiguous/git-page]")

    def test_head_is_the_default_branch(
        self, served: str, caplog: pytest.LogCaptureFixture
    ) -> None:
        with caplog.at_level(logging.INFO, logger="pitloom"):
            with fetch_git_project(f"{served}/g/p.git/?h=HEAD") as checkout:
                assert not (Path(checkout.folder) / "x.txt").exists()
        [said] = [line for line in printed(caplog) if "git-page" in line]
        assert "read as repository" in said and "HEAD" not in said.split("read as")[1]

    @pytest.mark.parametrize("ref", ["nope", "--upload-pack=x", "a\nb\x1b"])
    def test_a_ref_the_repository_lacks_is_an_error_naming_it(
        self, served: str, ref: str, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Never the default branch; never handed to git as an option."""
        url = f"{served}/g/p.git/?h={ref.encode('ascii').hex(' ').replace(' ', '%')}"
        url = url.replace("?h=", "?h=%")
        with caplog.at_level(logging.INFO, logger="pitloom"):
            with pytest.raises(RemoteSourceError) as raised:
                with fetch_git_project(url):
                    pytest.fail("a ref that does not exist was read")
        assert code_of(raised.value) == "git-ref-not-found"
        text = str(raised.value)
        assert ref.partition("\n")[0] in text and "\n" not in text
        assert trusted_message(f"ERROR: {text} [git-ref-not-found]")
        assert "clone" not in caplog.text and len(caplog.records) <= 1
