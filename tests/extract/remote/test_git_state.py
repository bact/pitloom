# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a Git fetch records of the address and the checkout
(:mod:`pitloom.extract.remote._git_state`), and the addresses refused since
the run record could not keep them.

See also: tests/assemble/test_generate_git_state.py (whole SBOMs).
"""

from __future__ import annotations

import logging

import pytest

from pitloom.assemble import generate_git_sbom, generate_model_sbom
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.core.internal_error import InternalError
from pitloom.extract.remote import RemoteSourceError, fetch_git_project
from pitloom.extract.remote._git_say import say_no_swhid
from pitloom.extract.remote._git_state import (
    git_state_of,
    same_repository,
)
from pitloom.extract.remote.git_url import GitPage, GitTarget, parse_git_page
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import GIT_PREFIX, CodedValueError, code_of

_SHA1 = "0123456789abcdef0123456789abcdef01234567"
_URL = "https://h.org/g/p"
_TOKEN = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"


@pytest.mark.parametrize(
    ("asked", "read", "same"),
    [
        (_URL, _URL + ".git", True),
        (_URL + "/", _URL, True),
        (_URL + ".git/", _URL, True),
        ("http://h.org/g/p", _URL, True),
        ("http://h.org:80/g/p", "https://h.org:443/g/p", True),
        ("https://H.ORG/g/p", _URL, True),
        ("https://h.org/g/%70", _URL, True),
        ("https://h.org/g%2Fp", _URL, False),
        ("https://u:p@h.org/g/p", _URL, True),
        (_URL, "https://h.org/g/q", False),
        (_URL, "https://h.org/G/p", False),
        (_URL, "https://i.org/g/p", False),
        (_URL, "https://h.org:8443/g/p", False),
        ("http://h.org:443/g/p", _URL, False),
    ],
    ids=[
        "dot-git", "slash", "dot-git-slash", "https", "default-ports",
        "host-case", "encoding", "encoded-slash",
        "user", "path", "path-case", "host", "port", "other-default",
    ],
)  # fmt: skip
def test_which_addresses_name_one_repository(asked: str, read: str, same: bool) -> None:
    assert same_repository(asked, read) is same


@pytest.mark.parametrize(
    ("target", "ref", "commit_asked", "default"),
    [
        (GitTarget(), None, False, True),
        (GitTarget(subdir="a"), None, False, True),
        (GitTarget(ref="feat/x"), "refs/heads/feat/x", False, False),
        (GitTarget(ref="v1", tag=True), "refs/tags/v1", False, False),
        (GitTarget(commit=_SHA1.upper()), None, True, False),
        (GitTarget(ref=_TOKEN), "refs/heads/ghp_***", False, False),
    ],
    ids=["nothing", "folder", "branch", "tag", "commit", "token"],
)
def test_what_the_address_named(
    target: GitTarget, ref: str | None, commit_asked: bool, default: bool
) -> None:
    state = git_state_of(_URL, (_URL, GitPage(_URL), target), _SHA1, "a")
    assert (state.asked_ref, state.commit_asked) == (ref, commit_asked)
    assert state.default_branch is default
    assert (state.repository, state.commit, state.subdir) == (_URL, _SHA1, "a")
    assert (state.asked_target, state.asked_revision) == (None, None)


def test_a_moved_repository_keeps_the_address_typed() -> None:
    """The page typed, its user information and query dropped; the
    server's own user information in the redirect dropped too."""
    typed = "https://u:s3cret@h.org/g/old/-/tree/main?private_token=s3cret"
    state = git_state_of(
        typed,
        ("https://srv:s3cret@h.org/g/new", parse_git_page(typed), GitTarget("main")),
        _SHA1,
        "",
    )
    assert state.asked_target == "https://h.org/g/old/-/tree/main"
    assert state.repository == "https://h.org/g/new"
    assert "s3cret" not in repr(state)


@pytest.mark.parametrize(
    ("query", "revision"),
    [
        ("version=XYZ", "XYZ"),
        ("path=/a&version=&version=XYZ", "XYZ"),
        ("path=/a&%76ersion=XYZ", "XYZ"),
        ("version=a%3Btoken%3Db%0A", "a;token=***%0A"),
        ("path=/a&version=X%0AY", "X%0AY"),
        (f"version={_TOKEN}", "ghp_***"),
        ("version=GBmain", None),
        ("version=GB", "GB"),
        ("path=/a", None),
    ],
    ids=[
        "named",
        "blank-first",
        "encoded-key",
        "masked-decoded",
        "undecoded",
        "token",
        "branch",
        "prefix-alone",
        "none",
    ],
)
def test_an_azure_version_that_names_nothing_is_kept(
    query: str, revision: str | None
) -> None:
    url = f"https://dev.example.org/o/_git/r?{query}"
    page = parse_git_page(url)
    state = git_state_of(url, (page.repo_url, page, GitTarget()), _SHA1, "")
    assert state.asked_revision == revision
    target = "https://dev.example.org/o/_git/r"
    assert state.asked_target == (None if revision is None else target)


@pytest.mark.parametrize("commit", ["", "c0ffee", _SHA1.upper(), _SHA1 + "0", "HEAD"])
def test_no_full_commit_id_is_a_bug(commit: str) -> None:
    with pytest.raises(InternalError):
        git_state_of(_URL, (_URL, GitPage(_URL), GitTarget()), commit, "")


def test_a_sha256_commit_is_said_once(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, "pitloom"):
        say_no_swhid("https://u:s3cret@h.org/g/p", _SHA1)
        assert not caplog.records
        say_no_swhid("https://u:s3cret@h.org/g/p", "ab" * 32)
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == "git-swhid-unusable"
    assert record.levelno == logging.INFO
    assert record.getMessage().startswith(
        f"{GIT_PREFIX}URL=https://***:***@h.org/g/p: the commit id is SHA-256"
    )


_INVISIBLE = "holds an invisible or control character"
_LONG = "longer than 2048 characters"
_BAD = pytest.mark.parametrize(
    ("tail", "line"),
    [
        ("/g/p\u200b/x", _INVISIBLE),
        ("/g/p/tree/ma\nin", _INVISIBLE),
        ("/g/p?x=\u202e", _INVISIBLE),
        ("/g/" + "p" * 2048, _LONG),
    ],
    ids=["zero-width", "line-break", "bidi-query", "long"],
)


@_BAD
def test_a_git_address_the_run_record_cannot_keep_is_refused(
    tail: str, line: str
) -> None:
    """Before any request: no network is allowed here."""
    with pytest.raises(RemoteSourceError, match=line) as excinfo:
        generate_git_sbom("https://h.org" + tail)
    assert excinfo.value.code == "git.url-invalid"
    assert code_of(excinfo.value) == "git-url-invalid"
    assert str(excinfo.value).isprintable()


@pytest.mark.parametrize(
    "url",
    [
        "https://dev.example.org/o/_git/r?version=" + "x" * 2049,
        # Short as typed, too long once masked.
        "https://dev.example.org/o/_git/r?version=" + ";token=a" * 255,
        "https://h.org/a/" + "/https:%2F%2Fu@h" * 120,
    ],
    ids=["version", "version-masked", "path-masked"],
)
def test_what_the_run_record_would_keep_is_bounded(url: str) -> None:
    with pytest.raises(RemoteSourceError, match=_LONG):
        generate_git_sbom(url)


def test_a_long_query_that_is_not_kept_is_no_reason_to_refuse() -> None:
    page = "https://h.org/g/p?x=" + "y" * 4000
    with pytest.raises(RemoteSourceError) as excinfo:
        with fetch_git_project(page, policy=RemoteFetchPolicy(offline=True)):
            pass
    assert excinfo.value.code == "git.offline"


@_BAD
def test_a_hub_address_the_run_record_cannot_keep_is_refused(
    tail: str, line: str
) -> None:
    """The Hub's model route and the Git route's refusal of one."""
    url = "https://huggingface.co" + tail
    for call in (generate_model_sbom, generate_git_sbom):
        with pytest.raises(CodedValueError, match=line) as excinfo:
            call(url)
        assert code_of(excinfo.value) == "hf-url-invalid"
