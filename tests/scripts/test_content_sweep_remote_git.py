# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The classes of the remote-route sweep (``scripts/content_sweep
--remote``) for a Git address and a Hub URL naming a revision: each on a
seeded difference it explains, and beside it a near miss it must leave
unexplained.

See also: ``test_content_sweep_remote_classify.py`` (the other classes).
"""

import json
from types import ModuleType

import pytest

from tests._remote_sweep_seed import Records, classes

pytestmark = pytest.mark.platform

SERVER = "http://127.0.0.1:<git-port>/g/"
REPO = SERVER + "demo.git"
SHA = "a" * 40
PACKAGE = "software_Package sweep-git-demo"
SUB = "software_Package sweep-git-sub"
OWN = "https://example.org/sweep-git-demo"
RUN = "git-project/annotation-full"
URL_CLAIM = {
    "asserter": "originator",
    "basis": "declared",
    "kind": "manifest",
    "location": "project.urls.Source",
    "source": "pyproject.toml",
}
CLAIM = {
    "asserter": "originator",
    "basis": "declared",
    "kind": "repository",
    "source": REPO,
}
ASKED_HUB = {"target": "https://huggingface.co/sweep/full", "revision": "v1.0"}


def _properties(
    element: str = PACKAGE,
    location: str = f"git+{REPO}@{SHA}",
    commit: str = SHA,
) -> Records:
    swhid = {
        "externalIdentifierType": "swhid",
        "identifier": f"swh:1:rev:{commit};origin={REPO}",
        "type": "ExternalIdentifier",
    }
    return {
        (element, "prop", "software_downloadLocation"): location,
        (element, "prop", "externalIdentifier"): json.dumps([swhid]),
    }


def _claims(element: str = PACKAGE, **claim: str) -> Records:
    said = json.dumps({**CLAIM, **claim})
    return {
        (element, "statement.field", key): said
        for key in ("download_location", "swhid")
    }


def _base() -> Records:
    return {
        (PACKAGE, "prop", "software_downloadLocation"): OWN,
        (PACKAGE, "statement.field", "project_url.Source"): json.dumps(URL_CLAIM),
    }


def _names(
    remote_sweep: dict[str, ModuleType], base: Records, head: Records, run: str = RUN
) -> set[str]:
    return {cls for cls, _ in classes(remote_sweep, base, head, run)}


def test_the_commit_the_location_and_the_claim_replaced(
    remote_sweep: dict[str, ModuleType],
) -> None:
    head = {**_properties(), **_claims(rule="default-branch")}
    assert sorted(classes(remote_sweep, _base(), head, RUN)) == [
        ("git-commit", "externalIdentifier"),
        ("git-commit", "swhid"),
        ("git-download-location", "download_location"),
        ("git-download-location", "software_downloadLocation"),
        ("git-url-claim-replaced", "project_url.Source"),
    ]


def test_a_tag_and_a_folder(remote_sweep: dict[str, ModuleType]) -> None:
    location = f"git+{REPO}@{SHA}#subdirectory=sub"
    head = {**_properties(SUB, location), **_claims(SUB, location="refs/tags/v1.2.0")}
    base = {
        (SUB, "prop", "software_downloadLocation"): (
            "https://example.org/sweep-git-sub"
        )
    }
    run = "git-tag-folder/annotation-full"
    assert _names(remote_sweep, base, head, run) == {
        "git-commit",
        "git-download-location",
    }
    # The branch of that name is another ref.
    head.update(_claims(SUB, location="refs/heads/v1.2.0"))
    assert ("UNEXPLAINED", "swhid") in classes(remote_sweep, base, head, run)


@pytest.mark.parametrize(
    "head",
    [
        _properties(commit="b" * 40),
        _properties(location=f"git+{REPO}@{SHA}#subdirectory=sub"),
        _properties(location=f"git+{SERVER}other.git@{SHA}"),
        _properties(location=f"git+{REPO}@{SHA[:12]}"),
        _properties(element="software_Package another"),
    ],
    ids=["two-commits", "a-folder", "another-repository", "short", "element"],
)
def test_a_value_the_case_does_not_give(
    remote_sweep: dict[str, ModuleType], head: Records
) -> None:
    assert _names(remote_sweep, {}, head) == {"UNEXPLAINED"}


def test_a_location_that_replaces_another_url(
    remote_sweep: dict[str, ModuleType],
) -> None:
    base = {(PACKAGE, "prop", "software_downloadLocation"): OWN + "-else"}
    found = classes(remote_sweep, base, _properties(), RUN)
    assert ("UNEXPLAINED", "software_downloadLocation") in found


@pytest.mark.parametrize(
    ("run", "claim"),
    [
        (RUN, {"rule": "default-branch", "method": "parsed"}),
        (RUN, {"location": "refs/heads/main"}),
        ("git-project/annotation-minimal", {"rule": "default-branch"}),
    ],
    ids=["a-facet", "a-ref-not-asked", "where-left-out"],
)
def test_a_claim_the_case_does_not_give(
    remote_sweep: dict[str, ModuleType], run: str, claim: dict[str, str]
) -> None:
    found = classes(remote_sweep, {}, {**_properties(), **_claims(**claim)}, run)
    assert ("UNEXPLAINED", "swhid") in found
    assert ("UNEXPLAINED", "download_location") in found


def test_the_url_claim_lost_alone_or_of_another_url(
    remote_sweep: dict[str, ModuleType],
) -> None:
    lost = ("UNEXPLAINED", "project_url.Source")
    # The location was not replaced.
    assert lost in classes(remote_sweep, _base(), {}, RUN)
    other = {
        (PACKAGE, "statement.field", "project_url.Source"): json.dumps(
            {**URL_CLAIM, "location": "project.urls.Repository"}
        )
    }
    assert lost in classes(remote_sweep, other, _properties(), RUN)


@pytest.mark.parametrize(
    ("run", "asked", "expected"),
    [
        ("git-moved/comment-full", {"target": SERVER + "old-demo"}, "address-asked"),
        ("hub-url-revision/comment-full", ASKED_HUB, "address-asked"),
        ("git-moved/comment-full", {"target": SERVER + "demo"}, "UNEXPLAINED"),
        ("git-project/comment-full", {"target": SERVER + "demo"}, "UNEXPLAINED"),
        (
            "hub-url-revision/comment-full",
            {**ASKED_HUB, "revision": "main"},
            "UNEXPLAINED",
        ),
        (
            "hub-url-revision/comment-full",
            {"target": ASKED_HUB["target"]},
            "UNEXPLAINED",
        ),
    ],
    ids=["moved", "hub", "not-moved-from", "not-moved", "revision", "half"],
)
def test_the_address_asked_for(
    remote_sweep: dict[str, ModuleType],
    run: str,
    asked: dict[str, str],
    expected: str,
) -> None:
    head = {("run", "run.asked", name): text for name, text in asked.items()}
    assert _names(remote_sweep, {}, head, run) == {expected}
