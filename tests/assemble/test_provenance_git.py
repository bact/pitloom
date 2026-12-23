# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The commit a Git address resolved to, as the SBOM's values and claims
(:mod:`pitloom.assemble.spdx3.provenance_git`).

See also: tests/extract/remote/test_git_state.py (what a fetch records) and
tests/assemble/test_generate_git_state.py (whole SBOMs, a real server).
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._run_record_check import _asked_valid
from pitloom.assemble.spdx3.provenance_git import (
    add_git_state,
    asked_of_git,
    git_download_location,
    git_provenance,
    git_swhid,
)
from pitloom.core.git_state import GitState
from pitloom.core.internal_error import InternalError

_SHA1 = "0123456789abcdef0123456789abcdef01234567"
_SHA256 = "ab" * 32
_REPO = "https://gitlab.example.org/g/p"
_STATE = GitState(repository=_REPO, commit=_SHA1)


@pytest.mark.parametrize(
    ("change", "location"),
    [
        ({}, f"git+{_REPO}@{_SHA1}"),
        ({"subdir": "svc/a"}, f"git+{_REPO}@{_SHA1}#subdirectory=svc/a"),
        # A folder's name is no URL text: its "%", "#" and "&" are encoded.
        (
            {"subdir": "a%20b/c d#&é"},
            f"git+{_REPO}@{_SHA1}#subdirectory=a%2520b/c%20d%23%26%C3%A9",
        ),
        (
            {"repository": "https://h.org/a b/p%20q|r"},
            f"git+https://h.org/a%20b/p%20q%7Cr@{_SHA1}",
        ),
        ({"commit": _SHA256}, f"git+{_REPO}@{_SHA256}"),
    ],
    ids=["root", "folder", "folder-encoded", "url-encoded-once", "sha256"],
)
def test_the_download_location(change: dict[str, Any], location: str) -> None:
    assert git_download_location(dataclasses.replace(_STATE, **change)) == location


@pytest.mark.parametrize(
    ("repository", "origin"),
    [
        (_REPO, _REPO),
        # The qualifier's own two characters, "%" first.
        ("https://h.org/a%20b;c", "https://h.org/a%2520b%3Bc"),
    ],
    ids=["plain", "escaped"],
)
def test_the_swhid_names_the_commit_and_its_repository(
    repository: str, origin: str
) -> None:
    state = dataclasses.replace(_STATE, repository=repository)
    assert git_swhid(state) == f"swh:1:rev:{_SHA1};origin={origin}"


@pytest.mark.parametrize(
    ("change", "tail"),
    [
        ({"asked_ref": "refs/tags/v1.2"}, " | Location: refs/tags/v1.2"),
        ({"asked_ref": "refs/heads/a|b"}, " | Location: refs/heads/a\\u007cb"),
        ({"commit_asked": True}, ""),
    ],
    ids=["tag", "branch", "commit"],
)
def test_the_claims_say_what_was_asked_for(change: dict[str, Any], tail: str) -> None:
    state = dataclasses.replace(_STATE, **change)
    entry = (
        f"Source: {_REPO} | Kind: repository{tail} | Asserter: originator"
        " | Basis: declared"
    )
    assert git_provenance(state) == {"download_location": entry, "swhid": entry}


def test_nothing_asked_for_is_the_default_branch() -> None:
    claims = git_provenance(_STATE)
    assert list(claims) == ["download_location", "swhid"]
    assert all("Rule: default-branch" in c for c in claims.values())
    assert all("Location:" not in c for c in claims.values())


def test_a_sha256_commit_has_no_swhid_and_no_claim_of_one() -> None:
    state = dataclasses.replace(_STATE, commit=_SHA256)
    package = spdx3.software_Package()
    add_git_state(package, state)
    assert git_swhid(state) is None
    assert list(git_provenance(state)) == ["download_location"]
    assert not package.externalIdentifier
    assert package.software_downloadLocation == f"git+{_REPO}@{_SHA256}"


def test_the_identifier_joins_those_a_package_has() -> None:
    package = spdx3.software_Package()
    package.externalIdentifier.append(
        spdx3.ExternalIdentifier(
            externalIdentifierType=spdx3.ExternalIdentifierType.other, identifier="doi"
        )
    )
    add_git_state(package, _STATE)
    added = package.externalIdentifier[-1]
    assert len(package.externalIdentifier) == 2
    assert isinstance(added, spdx3.ExternalIdentifier)
    assert added.externalIdentifierType == spdx3.ExternalIdentifierType.swhid


@pytest.mark.parametrize(
    ("change", "asked"),
    [
        ({}, None),
        ({"asked_target": _REPO}, {"target": _REPO}),
        (
            {"asked_target": _REPO, "asked_revision": "XYZ"},
            {"target": _REPO, "revision": "XYZ"},
        ),
    ],
    ids=["nothing-differs", "moved", "revision"],
)
def test_what_the_run_record_keeps(
    change: dict[str, Any], asked: dict[str, str] | None
) -> None:
    found = asked_of_git(dataclasses.replace(_STATE, **change))
    assert found == asked
    assert found is None or _asked_valid(found)  # a merge adopts it


@pytest.mark.parametrize(
    "change",
    [
        {"asked_target": "x" * 2049},
        {"asked_target": _REPO, "asked_revision": "a\u200bb"},
        {"asked_target": _REPO, "asked_revision": ""},
    ],
    ids=["long", "invisible", "empty"],
)
def test_a_value_the_run_record_cannot_hold_is_a_bug(change: dict[str, Any]) -> None:
    with pytest.raises(InternalError):
        asked_of_git(dataclasses.replace(_STATE, **change))
